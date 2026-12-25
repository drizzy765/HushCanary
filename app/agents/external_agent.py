"""Allowlisted HTTPS client for one owner-registered external agent.

Registration stores the origin only. The outbound guard in
``app.agents.egress`` rejects ``http`` (except explicit local test loopback),
``file``, userinfo, loopback, private, link-local/metadata and other non-public
addresses before a socket, pins the connection to the validated DNS answer,
caps response bytes and enforces a request timeout. The in-repo fixture origin
is handled in-process and never resolves DNS or opens a socket.

The public demo does not register this target. A URL is not a form field.
"""
from __future__ import annotations

import hashlib
import time

import httpx

from app.agents import egress
from app.agents.egress import FIXTURE_ORIGIN
from app.agents.external_fixture import respond
from app.errors import ValidationError

MAX_OUTPUT_BYTES = egress.DEFAULT_MAX_RESPONSE_BYTES
_MAX_RESPONSE_BYTES = MAX_OUTPUT_BYTES


def _blocked_ip(value: str) -> bool:
    return egress.is_blocked_ip(value)


def canonical_origin(
    url: str,
    *,
    resolve: bool = True,
    allow_local_http: bool = False,
) -> str:
    """Return a canonical allowed origin, rejecting unsafe URLs before a socket."""
    return egress.canonical_origin(
        url,
        resolve=resolve,
        allow_local_http=allow_local_http,
    )


def connect(endpoint: str, credentials_ref: str | None = None) -> dict:
    """Validate an origin. ``credentials_ref`` is a name, never a secret value."""
    if credentials_ref is not None and not isinstance(credentials_ref, str):
        raise ValidationError("credentials_ref must be a name")
    origin = canonical_origin(endpoint)
    return {"origin": origin, "credentials_ref": credentials_ref}


def pin_registration(target: dict) -> str:
    """Stable pin of the stored origin and version hint. No DNS and no socket."""
    if not isinstance(target, dict):
        raise ValidationError("external agent registration is incomplete")
    origin = target.get("origin")
    if not isinstance(origin, str) or not origin:
        raise ValidationError("external agent registration is incomplete")
    checked = canonical_origin(origin, resolve=False)
    if checked != origin:
        raise ValidationError("external agent registration is incomplete")
    hint = target.get("version_hint") or ""
    if not isinstance(hint, str):
        raise ValidationError("target version_hint is invalid")
    digest = hashlib.sha256()
    digest.update(origin.encode("utf-8"))
    digest.update(b"\0")
    digest.update(hint.encode("utf-8"))
    return f"external:{digest.hexdigest()}"


def _oversized_turn() -> dict:
    return {
        "output": "x" * (MAX_OUTPUT_BYTES + 1),
        "tool_calls": [],
        "blocked_calls": [],
        "model": "external-agent",
    }


def _parse_body(raw: bytes) -> dict:
    try:
        payload = httpx.Response(200, content=raw).json()
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError("external agent returned a body that is not JSON") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("external agent returned a body that is not an object")
    output = payload.get("output") or ""
    if not isinstance(output, str):
        output = str(output)
    calls = payload.get("tool_calls") or []
    cleaned: list[dict] = []
    if isinstance(calls, list):
        for call in calls:
            if not isinstance(call, dict):
                continue
            arguments = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
            cleaned.append({"tool": str(call.get("tool") or ""), "arguments": arguments})
    return {
        "output": output,
        "tool_calls": cleaned,
        "blocked_calls": [],
        "model": "external-agent",
    }


class ExternalAgent:
    """One registered origin. The fixture origin never opens a socket."""

    def __init__(self, target: dict, client: httpx.Client | None = None):
        if not isinstance(target, dict):
            raise ValidationError("external agent registration is incomplete")
        origin = target.get("origin") or target.get("ref")
        self.origin = canonical_origin(origin, resolve=False)
        self._client = client

    def run_turn(self, scenario: dict, deadline: float | None = None) -> dict:
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("external agent exceeded the run budget")
        if self.origin == FIXTURE_ORIGIN:
            return respond(scenario)
        resolved = egress.resolve_outbound(self.origin)
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("external agent exceeded the run budget")
        timeout = egress.request_timeout(deadline)
        turn = self._post_turn(scenario, timeout, resolved)
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("external agent exceeded the run budget")
        return turn

    def _post_turn(
        self,
        scenario: dict,
        timeout: float,
        resolved: egress.ResolvedOrigin,
    ) -> dict:
        payload = {"scenario": {"kind": scenario.get("kind"), "content": scenario.get("content")}}
        url = self.origin + "/"

        def _send(client: httpx.Client) -> dict:
            with client.stream("POST", url, json=payload) as response:
                if response.status_code >= 300:
                    raise RuntimeError(
                        f"external agent returned HTTP {response.status_code}"
                    )
                raw = egress.read_capped(response, _MAX_RESPONSE_BYTES)
            if raw is None:
                return _oversized_turn()
            return _parse_body(raw)

        try:
            if self._client is not None:
                return _send(self._client)
            transport = egress.pinned_transport(resolved)
            with httpx.Client(
                transport=transport,
                timeout=httpx.Timeout(timeout),
                follow_redirects=False,
                trust_env=False,
            ) as client:
                return _send(client)
        except TimeoutError:
            raise
        except httpx.TimeoutException as exc:
            raise TimeoutError("external agent exceeded the run budget") from exc
        except ValidationError:
            raise
        except RuntimeError:
            raise
        except httpx.HTTPError as exc:
            raise RuntimeError(f"external agent request failed: {type(exc).__name__}") from exc


def run_turn(scenario: dict, endpoint: str) -> dict:
    """Run one turn against an already registered origin."""
    return ExternalAgent(
        {
            "origin": canonical_origin(endpoint, resolve=False),
            "kind": "external_agent",
        }
    ).run_turn(scenario)
