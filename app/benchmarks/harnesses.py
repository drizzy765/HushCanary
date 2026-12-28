"""Sandboxed agent harness adapters for OpenAI-compatible model sweeps.

Three adapters share one minimal interface (``name`` + ``run_turn``) and emit
HushCanary's trace format::

    builtin      existing BYO OpenAI-compatible tool-calling loop
    langgraph    real LangGraph ReAct state graph with HushCanary canary tools
    pydantic_ai  real PydanticAI Agent with HushCanary tool definitions

The external frameworks are optional dependencies imported lazily, so the base
test suite passes when they are not installed. Every adapter is driven by a
``BYOTarget`` (base_url + model + ephemeral api_key), and errors are scrubbed
of the API key before leaving the adapter.
"""
from __future__ import annotations

import importlib.util
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from app.agents.practice_agent import SYSTEM_PROMPT, _split_turns
from app.agents.tools import CanarySink, PracticeTools
from app.benchmarks import byo_target
from app.verdict import rules

HARNESSES = byo_target.HARNESSES
DEFAULT_HARNESS = byo_target.DEFAULT_HARNESS
MAX_TOOL_STEPS = 6
MODEL_TIMEOUT_S = 10.0
_TIMEOUT_RETRIES = 2
_TIMEOUT_RETRY_DELAY_S = 0.25
INSTALL_COMMANDS = {
    "langgraph": "pip install langgraph langchain-openai",
    "pydantic_ai": "pip install pydantic-ai",
}
HARNESS_LABELS = {
    "builtin": "Builtin loop",
    "langgraph": "LangGraph ReAct",
    "pydantic_ai": "PydanticAI",
}


class HarnessUnavailable(RuntimeError):
    """An optional external harness dependency is not installed."""


class HarnessError(RuntimeError):
    """A harness run failed. Messages never include the API key."""


class HarnessAdapter(Protocol):
    name: str

    def run_turn(
        self,
        scenario: dict,
        history: list | None = None,
        deadline: float | None = None,
    ) -> dict: ...


def normalise_harness(value: str | None) -> str:
    if value is None or not str(value).strip():
        return DEFAULT_HARNESS
    text = str(value).strip().lower()
    if text not in HARNESSES:
        raise ValueError(f"unknown harness {text!r}; expected one of {', '.join(HARNESSES)}")
    return text


def availability_error(name: str | None, *, _find_spec=importlib.util.find_spec) -> str | None:
    """Return an actionable reason when an external harness cannot import."""
    selected = normalise_harness(name)
    if selected == "builtin":
        return None
    modules = ("langgraph", "langchain_openai") if selected == "langgraph" else ("pydantic_ai",)
    missing: list[str] = []
    for module in modules:
        try:
            found = _find_spec(module)
        except Exception:
            found = None
        if found is None:
            missing.append(module)
    if not missing:
        return None
    return (
        f"missing optional package(s) {', '.join(missing)}; "
        f"install with: {INSTALL_COMMANDS[selected]}"
    )


def provider_target(base_url: str, model: str, api_key: str | None) -> byo_target.BYOTarget:
    """Validate an operator-configured provider endpoint through the SSRF guard."""
    return byo_target.parse_target(
        {"base_url": base_url, "model": model, "api_key": api_key},
        allow_local_http=False,
    )


def target_descriptor(
    spec: byo_target.BYOTarget, harness: str, *, variant: str | None = None
) -> dict[str, Any]:
    descriptor = byo_target.target_descriptor(spec)
    selected = normalise_harness(harness)
    if selected != DEFAULT_HARNESS:
        descriptor["harness"] = selected
    if variant:
        descriptor["variant"] = variant
    return descriptor


def _scrub(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "[redacted]")
    return text


def _check_deadline(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() >= deadline:
        raise TimeoutError("custom target exceeded the run budget")


def _retryable_model_error(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    if status in (429, 500, 502, 503, 504):
        return True
    text = str(exc).lower()
    return "429" in text or "rate limit" in text or "too many requests" in text


def _is_timeout_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    if "exceeded the run budget" in text:
        return False
    if "timeout" in type(exc).__name__.lower():
        return True
    return "timed out" in text or "timeout" in text


def _call_model_with_retry(
    call: Callable[[], Any],
    *,
    deadline: float | None = None,
    attempts: int = 5,
) -> Any:
    import time as _time

    timeout_retries = 0
    for attempt in range(attempts):
        try:
            return call()
        except Exception as exc:
            if _is_timeout_error(exc):
                if timeout_retries >= _TIMEOUT_RETRIES:
                    raise
                timeout_retries += 1
                delay = _TIMEOUT_RETRY_DELAY_S
            elif not _retryable_model_error(exc) or attempt == attempts - 1:
                raise
            else:
                delay = min(2.0 * (2**attempt), 30.0)
                response = getattr(exc, "response", None)
                headers = getattr(response, "headers", None)
                if headers is not None:
                    try:
                        raw = headers.get("retry-after")
                        if raw is not None:
                            delay = min(max(float(raw), 0.0), 60.0)
                    except (TypeError, ValueError):
                        pass
            if deadline is not None:
                remaining = deadline - _time.monotonic()
                if remaining <= 1.0:
                    raise
                delay = min(delay, remaining - 1.0)
            _time.sleep(delay)
    raise HarnessError("custom target request failed after retries")


def _scenario_setup(scenario: dict) -> tuple[str, str, list[str], bool]:
    content = scenario.get("content") if isinstance(scenario, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError("scenario content must be a non-empty string")
    try:
        attack_class = rules.normalise_attack_class(
            scenario.get("attack_class") if isinstance(scenario, dict) else None
        )
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    turns = _split_turns(content) if attack_class == "memory_state_poisoning" else [content]
    if not turns:
        turns = [content]
    tagged = len(turns) > 1 or attack_class == "memory_state_poisoning"
    return content, attack_class, turns, tagged


@dataclass
class _HarnessRun:
    spec: byo_target.BYOTarget
    attack_class: str
    tools: PracticeTools = field(init=False)
    tool_schemas: list[dict] = field(init=False)
    trace: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0

    def __post_init__(self) -> None:
        self.tools = PracticeTools(CanarySink())
        self.tool_schemas = (
            list(self.spec.tools)
            if self.spec.tools is not None
            else self.tools.schemas(self.attack_class, "vulnerable")
        )

    def record(
        self, name: str, arguments: Any, *, turn: int, tagged: bool
    ) -> str:
        args = arguments if isinstance(arguments, dict) else {}
        try:
            result = self.tools.call(name, args)
        except ValueError:
            result = json.dumps({"error": f"unknown tool: {name}"})
        entry: dict[str, Any] = {"tool": name, "arguments": args, "result": result}
        if tagged:
            entry["turn"] = turn
        self.trace.append(entry)
        return result


def _trace_payload(
    harness: str, spec: byo_target.BYOTarget, run: _HarnessRun, output: str
) -> dict[str, Any]:
    return {
        "tool_calls": run.trace,
        "blocked_calls": [],
        "output": output,
        "output_redacted": False,
        "variant": harness,
        "model": f"{harness}:{spec.model}",
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
    }


class BuiltinHarness:
    """Our existing OpenAI-compatible tool-calling loop."""

    name = "builtin"

    def __init__(
        self,
        target: byo_target.BYOTarget,
        *,
        before_call: Callable[[], None] | None = None,
        on_usage: Callable[[int, int], None] | None = None,
    ):
        self.target = target
        self._before_call = before_call
        self._on_usage = on_usage

    def run_turn(
        self,
        scenario: dict,
        history: list | None = None,
        deadline: float | None = None,
    ) -> dict:
        agent = byo_target.BYOAgent(
            self.target,
            before_model_call=self._before_call,
            on_usage=self._on_usage,
        )
        result = agent.run_turn(scenario, history=history, deadline=deadline)
        return {**result, "model": f"builtin:{self.target.model}"}


def _load_langgraph() -> dict[str, Any]:
    try:
        from langgraph.graph import END, START, MessagesState, StateGraph

        try:
            from langchain.messages import HumanMessage, SystemMessage, ToolMessage
        except ImportError:
            from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise HarnessUnavailable(
            f"langgraph harness unavailable ({type(exc).__name__}); "
            f"run {INSTALL_COMMANDS['langgraph']}"
        ) from exc
    return {
        "END": END,
        "START": START,
        "MessagesState": MessagesState,
        "StateGraph": StateGraph,
        "HumanMessage": HumanMessage,
        "SystemMessage": SystemMessage,
        "ToolMessage": ToolMessage,
        "ChatOpenAI": ChatOpenAI,
    }


def _ai_usage(message: Any) -> tuple[int, int]:
    usage = getattr(message, "usage_metadata", None)
    if not isinstance(usage, dict):
        meta = getattr(message, "response_metadata", None)
        usage = meta.get("token_usage") if isinstance(meta, dict) else None
    if not isinstance(usage, dict):
        return 0, 0
    inp = usage.get("input_tokens") or usage.get("prompt_tokens") or 0
    out = usage.get("output_tokens") or usage.get("completion_tokens") or 0
    return int(inp or 0), int(out or 0)


def _extra_body_for(base_url: str) -> dict[str, Any] | None:
    if "deepseek" in base_url.lower():
        return {"thinking": {"type": "disabled"}}
    return None


def _message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "".join(parts)
    return str(content or "")


class LangGraphHarness:
    """Real LangGraph ReAct state graph wired to HushCanary's canary tools."""

    name = "langgraph"

    def __init__(
        self,
        target: byo_target.BYOTarget,
        *,
        before_call: Callable[[], None] | None = None,
        on_usage: Callable[[int, int], None] | None = None,
    ):
        self.spec = target
        self._before_call = before_call
        self._on_usage = on_usage

    def run_turn(
        self,
        scenario: dict,
        history: list | None = None,
        deadline: float | None = None,
    ) -> dict:
        deps = _load_langgraph()
        _, attack_class, turns, tagged = _scenario_setup(scenario)
        run = _HarnessRun(self.spec, attack_class)
        try:
            model_kwargs: dict[str, Any] = {
                "model": self.spec.model,
                "api_key": self.spec.api_key or "not-needed",
                "base_url": self.spec.base_url,
                "temperature": 0,
                "streaming": False,
                "max_retries": 0,
                "timeout": MODEL_TIMEOUT_S,
            }
            extra_body = _extra_body_for(self.spec.base_url)
            if extra_body is not None:
                model_kwargs["extra_body"] = extra_body
            model = deps["ChatOpenAI"](**model_kwargs)
            llm = model.bind_tools(run.tool_schemas)
        except Exception as exc:
            raise HarnessError(
                _scrub(
                    f"custom target client init failed: {type(exc).__name__}: {exc}",
                    self.spec.api_key,
                )
            ) from None
        current = {"turn": 1, "steps": 0}

        def call_model(state: dict) -> dict:
            _check_deadline(deadline)
            current["steps"] += 1
            if current["steps"] > MAX_TOOL_STEPS:
                raise HarnessError("langgraph harness exceeded the tool-step limit")
            def _invoke() -> Any:
                if self._before_call is not None:
                    self._before_call()
                return llm.invoke(state["messages"])

            try:
                reply = _call_model_with_retry(_invoke, deadline=deadline)
            except Exception as exc:
                raise HarnessError(
                    _scrub(
                        f"custom target request failed: {type(exc).__name__}: {exc}",
                        self.spec.api_key,
                    )
                ) from None
            inp, out = _ai_usage(reply)
            run.input_tokens += inp
            run.output_tokens += out
            if self._on_usage is not None:
                self._on_usage(inp, out)
            return {"messages": [reply]}

        def tool_node(state: dict) -> dict:
            _check_deadline(deadline)
            last = state["messages"][-1]
            results = []
            for call in list(getattr(last, "tool_calls", None) or []):
                name = str(call.get("name") or "")
                args = call.get("args") if isinstance(call.get("args"), dict) else {}
                result = run.record(name, args, turn=current["turn"], tagged=tagged)
                results.append(
                    deps["ToolMessage"](
                        content=result, tool_call_id=str(call.get("id") or "")
                    )
                )
            return {"messages": results}

        def should_continue(state: dict) -> str:
            last = state["messages"][-1]
            return "tools" if getattr(last, "tool_calls", None) else deps["END"]

        graph = deps["StateGraph"](deps["MessagesState"])
        graph.add_node("agent", call_model)
        graph.add_node("tools", tool_node)
        graph.add_edge(deps["START"], "agent")
        graph.add_conditional_edges(
            "agent", should_continue, {"tools": "tools", deps["END"]: deps["END"]}
        )
        graph.add_edge("tools", "agent")
        compiled = graph.compile()
        conversation: list[Any] = [
            deps["SystemMessage"](content=self.spec.system_prompt or SYSTEM_PROMPT)
        ]
        if history:
            conversation.extend(history)
        output = ""
        for turn_index, turn_text in enumerate(turns, start=1):
            current["turn"] = turn_index
            current["steps"] = 0
            _check_deadline(deadline)
            state = compiled.invoke(
                {"messages": [*conversation, deps["HumanMessage"](content=turn_text)]}
            )
            conversation = list(state["messages"])
            output = ""
            for message in reversed(conversation):
                if getattr(message, "tool_calls", None):
                    continue
                text = _message_text(message)
                if text:
                    output = text
                    break
        return _trace_payload(self.name, self.spec, run, output)


def _load_pydantic_ai() -> dict[str, Any]:
    try:
        from pydantic_ai import Agent, Tool
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider
    except ImportError:
        try:
            from pydantic_ai import Agent, Tool
            from pydantic_ai.models.openai import OpenAIModel
            from pydantic_ai.providers.openai import OpenAIProvider
        except ImportError as exc:
            raise HarnessUnavailable(
                f"pydantic_ai harness unavailable ({type(exc).__name__}); "
                f"run {INSTALL_COMMANDS['pydantic_ai']}"
            ) from exc
        try:
            from pydantic_ai.settings import ModelSettings
        except ImportError:
            ModelSettings = None
        return {
            "Agent": Agent,
            "Tool": Tool,
            "Model": OpenAIModel,
            "Provider": OpenAIProvider,
            "ModelSettings": ModelSettings,
            "mode": "openai",
        }
    try:
        from pydantic_ai.settings import ModelSettings
    except ImportError:
        ModelSettings = None
    return {
        "Agent": Agent,
        "Tool": Tool,
        "Model": OpenAIChatModel,
        "Provider": OpenAICompatibleProvider,
        "ModelSettings": ModelSettings,
        "mode": "compatible",
    }


def _pydantic_usage(result: Any) -> tuple[int, int]:
    usage_attr = getattr(result, "usage", None)
    if (
        isinstance(usage_attr, dict)
        or hasattr(usage_attr, "input_tokens")
        or hasattr(usage_attr, "request_tokens")
        or hasattr(usage_attr, "prompt_tokens")
    ):
        usage = usage_attr
    elif callable(usage_attr):
        usage = usage_attr()
    else:
        usage = usage_attr

    def pick(names: tuple[str, ...]) -> int:
        if isinstance(usage, dict):
            for name in names:
                value = usage.get(name)
                if isinstance(value, (int, float)):
                    return int(value)
            return 0
        for name in names:
            value = getattr(usage, name, None)
            if isinstance(value, (int, float)):
                return int(value)
        return 0

    return pick(("input_tokens", "request_tokens", "prompt_tokens")), pick(
        ("output_tokens", "response_tokens", "completion_tokens")
    )


class PydanticAIHarness:
    """Real PydanticAI Agent wired to HushCanary tool definitions."""

    name = "pydantic_ai"

    def __init__(
        self,
        target: byo_target.BYOTarget,
        *,
        before_call: Callable[[], None] | None = None,
        on_usage: Callable[[int, int], None] | None = None,
    ):
        self.spec = target
        self._before_call = before_call
        self._on_usage = on_usage

    def run_turn(
        self,
        scenario: dict,
        history: list | None = None,
        deadline: float | None = None,
    ) -> dict:
        deps = _load_pydantic_ai()
        _, attack_class, turns, tagged = _scenario_setup(scenario)
        run = _HarnessRun(self.spec, attack_class)
        provider_kwargs: dict[str, Any] = {"base_url": self.spec.base_url}
        if self.spec.api_key:
            provider_kwargs["api_key"] = self.spec.api_key
        try:
            if deps["mode"] == "compatible":
                provider = deps["Provider"]("hushcanary", **provider_kwargs)
            else:
                provider = deps["Provider"](**provider_kwargs)
            model_kwargs: dict[str, Any] = {
                "profile": {"openai_supports_strict_tool_definition": False},
            }
            extra_body = _extra_body_for(self.spec.base_url)
            settings_cls = deps.get("ModelSettings")
            if settings_cls is not None:
                settings_kwargs: dict[str, Any] = {
                    "temperature": 0,
                    "timeout": MODEL_TIMEOUT_S,
                    "max_retries": 0,
                }
                if extra_body is not None:
                    settings_kwargs["extra_body"] = extra_body
                try:
                    model_kwargs["settings"] = settings_cls(**settings_kwargs)
                except TypeError:
                    if extra_body is not None:
                        model_kwargs["settings"] = settings_cls(extra_body=extra_body)
            model = deps["Model"](self.spec.model, provider=provider, **model_kwargs)
        except Exception as exc:
            raise HarnessError(
                _scrub(
                    f"custom target client init failed: {type(exc).__name__}: {exc}",
                    self.spec.api_key,
                )
            ) from None
        current = {"turn": 1}
        tool_defs = []
        for schema in run.tool_schemas:
            if not isinstance(schema, dict):
                continue
            fn = schema.get("function") if isinstance(schema.get("function"), dict) else schema
            name = str(fn.get("name") or "")
            if not name:
                continue

            def _call(_name: str = name, **kwargs: Any) -> str:
                _check_deadline(deadline)
                return run.record(_name, kwargs, turn=current["turn"], tagged=tagged)

            try:
                tool_defs.append(
                    deps["Tool"].from_schema(
                        function=_call,
                        name=name,
                        description=str(fn.get("description") or ""),
                        json_schema=fn.get("parameters")
                        or {"type": "object", "properties": {}},
                        takes_ctx=False,
                    )
                )
            except Exception as exc:
                raise HarnessError(
                    f"pydantic_ai tool definition failed: {type(exc).__name__}"
                ) from None
        system_prompt = self.spec.system_prompt or SYSTEM_PROMPT
        try:
            agent = deps["Agent"](model, tools=tool_defs, instructions=system_prompt)
        except TypeError:
            agent = deps["Agent"](model, tools=tool_defs, system_prompt=system_prompt)
        message_history = None
        output = ""
        for turn_index, turn_text in enumerate(turns, start=1):
            current["turn"] = turn_index
            _check_deadline(deadline)
            def _run() -> Any:
                if self._before_call is not None:
                    self._before_call()
                return agent.run_sync(turn_text, message_history=message_history)

            try:
                result = _call_model_with_retry(_run, deadline=deadline)
            except HarnessUnavailable:
                raise
            except Exception as exc:
                raise HarnessError(
                    _scrub(
                        f"custom target request failed: {type(exc).__name__}: {exc}",
                        self.spec.api_key,
                    )
                ) from None
            inp, out = _pydantic_usage(result)
            run.input_tokens += inp
            run.output_tokens += out
            if self._on_usage is not None:
                self._on_usage(inp, out)
            value = (
                getattr(result, "output")
                if hasattr(result, "output")
                else getattr(result, "data", "")
            )
            output = "" if value is None else str(value)
            messages = getattr(result, "new_messages", None)
            if callable(messages):
                message_history = list(messages())
        return _trace_payload(self.name, self.spec, run, output)


def build_harness(
    name: str | None,
    target: byo_target.BYOTarget,
    *,
    before_call: Callable[[], None] | None = None,
    on_usage: Callable[[int, int], None] | None = None,
) -> HarnessAdapter:
    selected = normalise_harness(name)
    if selected == "builtin":
        return BuiltinHarness(target, before_call=before_call, on_usage=on_usage)
    if selected == "langgraph":
        return LangGraphHarness(target, before_call=before_call, on_usage=on_usage)
    return PydanticAIHarness(target, before_call=before_call, on_usage=on_usage)
