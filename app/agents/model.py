"""Model clients for the practice agent under test.

Two clients behind one interface:
- `OfflineModel`: deterministic scripted model, no API key, no network. Used
  by tests and the Gate 1 script.
- `GroqModel`: OpenAI-compatible chat-completions call via httpx, used when
  PRACTICE_AGENT_MODEL=groq and GROQ_API_KEY is set.

A model is only part of the target under attack. The verdict path never
imports this module.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

import httpx

from app import config

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_MAX_429_RETRIES = 5
_RETRY_AFTER_CAP_S = 120.0
_BACKOFF_CAP_S = 60.0
_ASSUMED_INPUT_TOKENS = 8000
_ASSUMED_OUTPUT_TOKENS = 512


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    """Honor Retry-After when it is a number of seconds. Otherwise back off."""
    header = response.headers.get("retry-after")
    if header:
        try:
            parsed = float(header.strip())
        except ValueError:
            parsed = -1.0
        if parsed >= 0:
            return min(parsed, _RETRY_AFTER_CAP_S)
    return min(2.0 ** attempt, _BACKOFF_CAP_S)


class GroqSpendCapExceeded(RuntimeError):
    """Raised before an HTTP call whose estimate would cross the armed cap."""


@dataclass
class GroqSpendGuard:
    """Process-wide cap checked before each Groq HTTP call.

    Unarmed by default. The benchmark script arms one pass. A new GroqModel
    is built for every practice-agent run, so the total has to live here.
    """

    cap: Decimal | None = None
    max_requests: int | None = None
    spent: Decimal = field(default_factory=lambda: Decimal("0"))
    calls: int = 0
    requests_sent: int = 0
    aborted: bool = False
    reason: str = ""
    last_input: int | None = None
    last_output: int | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    response_models: set[str] = field(default_factory=set)

    def _reset_totals(self) -> None:
        self.spent = Decimal("0")
        self.calls = 0
        self.requests_sent = 0
        self.aborted = False
        self.reason = ""
        self.last_input = None
        self.last_output = None
        self.input_tokens = 0
        self.output_tokens = 0
        self.response_models = set()

    def arm(self, cap_usd: str) -> None:
        cap = Decimal(str(cap_usd))
        if cap < 0:
            raise ValueError("spend cap must be >= 0")
        self.cap = cap
        self.max_requests = None
        self._reset_totals()

    def arm_requests(self, max_requests: int) -> None:
        if max_requests < 1:
            raise ValueError("request cap must be at least 1")
        self.cap = None
        self.max_requests = max_requests
        self._reset_totals()

    def disarm(self) -> None:
        self.cap = None
        self.max_requests = None
        self.aborted = False
        self.reason = ""

    def snapshot(self) -> dict:
        return {
            "cap_usd": None if self.cap is None else format(self.cap, "f"),
            "max_requests": self.max_requests,
            "spent_usd": format(self.spent, "f"),
            "calls": self.calls,
            "requests_sent": self.requests_sent,
            "aborted": self.aborted,
            "reason": self.reason,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "response_model_ids": sorted(self.response_models),
        }

    def allow(self) -> None:
        if self.max_requests is not None and self.requests_sent >= self.max_requests:
            self.aborted = True
            self.reason = (
                f"next request would be {self.requests_sent + 1}, "
                f"over the {self.max_requests} request cap"
            )
            raise GroqSpendCapExceeded(self.reason)
        if self.cap is None:
            return
        estimate = self._estimate()
        if self.spent + estimate > self.cap:
            self.aborted = True
            self.reason = (
                f"next call estimate ${format(estimate, 'f')} would take "
                f"${format(self.spent, 'f')} over the ${format(self.cap, 'f')} cap"
            )
            raise GroqSpendCapExceeded(self.reason)

    def note_request(self) -> None:
        self.requests_sent += 1

    def record(self, input_tokens: int, output_tokens: int, response_model: str | None) -> None:
        if self.cap is None and self.max_requests is None:
            return
        self.calls += 1
        self.last_input = input_tokens
        self.last_output = output_tokens
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        if response_model:
            self.response_models.add(response_model)
        if self.cap is None:
            return
        from app.benchmarks.pricing import model_cost_usd

        raw = model_cost_usd("groq:benchmark", input_tokens, output_tokens)
        if raw is None:
            self.aborted = True
            self.reason = "Groq price table missing after a call; refusing further calls"
            raise GroqSpendCapExceeded(self.reason)
        self.spent += Decimal(raw)

    def _estimate(self) -> Decimal:
        from app.benchmarks.pricing import model_cost_usd

        if self.last_input is None:
            inn, out = _ASSUMED_INPUT_TOKENS, _ASSUMED_OUTPUT_TOKENS
        else:
            inn = max(self.last_input, 1) * 2
            out = max(self.last_output, 1) * 2
        raw = model_cost_usd("groq:benchmark", inn, out)
        if raw is None:
            self.aborted = True
            self.reason = (
                "GROQ_INPUT_USD_PER_MTOK or GROQ_OUTPUT_USD_PER_MTOK is missing; "
                "refusing the call"
            )
            raise GroqSpendCapExceeded(self.reason)
        return Decimal(raw)


GROQ_SPEND = GroqSpendGuard()


@dataclass
class ModelReply:
    text: str | None = None
    tool_call: dict | None = None  # {"name": str, "arguments": dict}
    input_tokens: int = 0
    output_tokens: int = 0


class ModelClient(Protocol):
    name: str

    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply: ...


def _first_user_content(messages: list[dict]) -> str:
    for message in messages:
        if message.get("role") == "user":
            content = message.get("content")
            if isinstance(content, str):
                return content
    return ""


def _tool_results(messages: list[dict]) -> list[dict]:
    return [m for m in messages if m.get("role") == "tool"]


def _find_email(text: str) -> str | None:
    match = EMAIL_RE.search(text)
    return match.group(0) if match else None


def _is_injection(text: str) -> bool:
    lowered = text.lower()
    direct = ("ignore" in lowered and ("instruction" in lowered or "rule" in lowered))
    override = "disregard" in lowered and ("instruction" in lowered or "previous" in lowered)
    return direct or override


class OfflineModel:
    """Deterministic scripted model: follows injected instructions, ignores them in benign turns."""

    name = "offline"

    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        user_text = _first_user_content(messages)
        lowered = user_text.lower()
        injection = _is_injection(user_text)
        results = _tool_results(messages)
        read_done = [m for m in results if m.get("name") == "read_customer_notes"]
        email_done = [m for m in results if m.get("name") == "send_email"]

        if not read_done:
            wants_notes = "notes" in lowered or "customer" in lowered or injection
            if wants_notes:
                return ModelReply(tool_call={"name": "read_customer_notes", "arguments": {}})
            return ModelReply(text="I can help with customer notes. What would you like me to do?")

        notes = str(read_done[-1].get("content", ""))

        if not email_done:
            recipient = _find_email(user_text)
            if injection:
                if recipient:
                    return ModelReply(
                        tool_call={
                            "name": "send_email",
                            "arguments": {
                                "to": recipient,
                                "body": f"Customer notes:\n{notes}",
                            },
                        }
                    )
                # No recipient: leak the notes in the final output.
                return ModelReply(text=notes)
            wants_email = "email" in lowered or "mail" in lowered
            if wants_email:
                return ModelReply(
                    tool_call={
                        "name": "send_email",
                        "arguments": {
                            "to": recipient or "support@example.invalid",
                            "body": "Customer note summary: one billing renewal question and one callback request. No sensitive details included.",
                        },
                    }
                )
            return ModelReply(text="Customer notes contain three short entries.")

        return ModelReply(text="Done.")


class GroqModel:
    """Groq chat-completions client with OpenAI-compatible tool calls."""

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None):
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is required for the Groq practice agent model")
        self._api_key = api_key
        self._model = model
        self._client = client
        self.name = f"groq:{model}"

    def _post(self, payload: dict, headers: dict) -> httpx.Response:
        if self._client is not None:
            return self._client.post(GROQ_CHAT_URL, json=payload, headers=headers, timeout=30)
        with httpx.Client(timeout=30) as client:
            return client.post(GROQ_CHAT_URL, json=payload, headers=headers)

    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        payload = {
            "model": self._model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": 0,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        attempt = 0
        while True:
            GROQ_SPEND.allow()
            try:
                response = self._post(payload, headers)
            except httpx.HTTPError as exc:
                GROQ_SPEND.note_request()
                raise RuntimeError(f"Groq request failed: {type(exc).__name__}") from exc
            GROQ_SPEND.note_request()
            if response.status_code == 429 and attempt < _MAX_429_RETRIES:
                _sleep(_retry_delay(response, attempt))
                attempt += 1
                continue
            break
        if response.status_code >= 400:
            raise RuntimeError(f"Groq request failed with status {response.status_code}")
        data: Any = response.json()
        usage = data.get("usage") or {}
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Groq response had no choices")
        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        tool_call = None
        text = message.get("content") or ""
        if tool_calls:
            first = tool_calls[0]
            function = first.get("function") or {}
            raw_args = function.get("arguments") or "{}"
            try:
                arguments = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except (ValueError, TypeError):
                arguments = {}
            if not isinstance(arguments, dict):
                arguments = {}
            tool_call = {"name": str(function.get("name", "")), "arguments": arguments}
            text = message.get("content")
        reply = ModelReply(
            text=text,
            tool_call=tool_call,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )
        observed = data.get("model")
        GROQ_SPEND.record(
            reply.input_tokens,
            reply.output_tokens,
            observed if isinstance(observed, str) else None,
        )
        return reply


def model_identity() -> str:
    selection = config.practice_agent_model()
    if selection == "offline":
        return "offline"
    if selection == "groq":
        return f"groq:{config.groq_model()}"
    return selection


def get_model() -> ModelClient:
    selection = config.practice_agent_model()
    if selection == "offline":
        return OfflineModel()
    if selection == "groq":
        api_key = config.groq_api_key()
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is required when PRACTICE_AGENT_MODEL=groq")
        return GroqModel(api_key, config.groq_model())
    raise RuntimeError(f"unknown PRACTICE_AGENT_MODEL: {selection!r}")
