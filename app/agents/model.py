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
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app import config

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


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
        try:
            if self._client is not None:
                response = self._client.post(GROQ_CHAT_URL, json=payload, headers=headers, timeout=30)
            else:
                with httpx.Client(timeout=30) as client:
                    response = client.post(GROQ_CHAT_URL, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Groq request failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise RuntimeError(f"Groq request failed with status {response.status_code}")
        data: Any = response.json()
        usage = data.get("usage") or {}
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Groq response had no choices")
        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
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
            return ModelReply(
                text=message.get("content"),
                tool_call={"name": str(function.get("name", "")), "arguments": arguments},
                input_tokens=int(usage.get("prompt_tokens") or 0),
                output_tokens=int(usage.get("completion_tokens") or 0),
            )
        return ModelReply(
            text=message.get("content") or "",
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )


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
