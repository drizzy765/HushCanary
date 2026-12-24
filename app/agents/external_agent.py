"""Allowlisted HTTPS client for one owner-registered external agent.

Registration stores the origin only. ``http``, ``file``, userinfo, loopback,
private, and link-local addresses are rejected before any socket. The in-repo
fixture origin is handled in-process and never resolves DNS.

The public demo does not register this target. A URL is not a form field.
"""
from __future__ import annotations

import hashlib
import ipaddress
import socket
import time
from urllib.parse import urlsplit

import httpx

from app.agents.external_fixture import FIXTURE_HOST, FIXTURE_ORIGIN, respond
from app.errors import ValidationError

MAX_OUTPUT_BYTES = 16 * 1024
_READ_CEILING = MAX_OUTPUT_BYTES + 1

_BLOCKED_HOSTS = frozenset(
    {
        "localhost",
        "metadata.google.internal",
        "metadata",
    }
)

_BLOCKED_NETWORKS = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.0.2.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "::/128",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
        "2001:db8::/32",
    )
)


def _blocked_ip(value: str) -> bool:
    text = value.split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        return True
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        addr = mapped
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
        or addr.is_reserved
    ):
        return True
    return any(addr in network for network in _BLOCKED_NETWORKS)


def _format_origin(host: str, port: int) -> str:
    shown = f"[{host}]" if ":" in host else host
    if port == 443:
        return f"https://{shown}"
    return f"https://{shown}:{port}"


def _resolve_public(host: str, port: int) -> None:
    """DNS check only. Does not connect."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValidationError("external agent host did not resolve") from exc
    if not infos:
        raise ValidationError("external agent host did not resolve")
    for info in infos:
        ip = str(info[4][0])
        if _blocked_ip(ip):
            raise ValidationError("external agent host resolves to a blocked address")


def canonical_origin(url: str, *, resolve: bool = True) -> str:
    """Return ``https://host[:port]``. Reject unsafe URLs before a socket.

    ``resolve=False`` skips DNS. Pinning uses that so a pin does not touch
    the network. Registration of a non-fixture hostname uses ``resolve=True``.
    """
    if not isinstance(url, str):
        raise ValidationError("external agent URL must be an https origin")
    raw = url.strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\t", " ", "\\")):
        raise ValidationError("external agent URL must be an https origin")
    try:
        parts = urlsplit(raw)
    except ValueError as exc:
        raise ValidationError("external agent URL must be an https origin") from exc
    if parts.scheme.lower() != "https":
        raise ValidationError("external agent URL must use https")
    if parts.username is not None or parts.password is not None:
        raise ValidationError("external agent URL must not include userinfo")
    host = parts.hostname
    if not host:
        raise ValidationError("external agent URL must include a host")
    try:
        host.encode("idna")
    except UnicodeError as exc:
        raise ValidationError("external agent host is invalid") from exc
    host = host.lower().rstrip(".")
    if not host:
        raise ValidationError("external agent URL must include a host")
    if host in _BLOCKED_HOSTS or host.endswith(".localhost") or host.endswith(".local"):
        raise ValidationError("external agent host is not allowlisted")
    try:
        port = parts.port
    except ValueError as exc:
        raise ValidationError("external agent URL has an invalid port") from exc
    if port is None:
        port = 443
    if port < 1 or port > 65535:
        raise ValidationError("external agent URL has an invalid port")

    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    if is_ip or not any(ch.isalpha() for ch in host):
        if not is_ip or _blocked_ip(host):
            raise ValidationError("external agent host is a blocked address")
        return _format_origin(host, port)

    if host == FIXTURE_HOST:
        if port != 443:
            raise ValidationError("the in-repo fixture has no custom port")
        return FIXTURE_ORIGIN
    if resolve:
        _resolve_public(host, port)
    return _format_origin(host, port)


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


def _timeout_seconds(deadline: float | None) -> float:
    if deadline is None:
        return 30.0
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("external agent exceeded the run budget")
    return min(30.0, remaining)


def _read_capped(response: httpx.Response) -> bytes | None:
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > _READ_CEILING:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _oversized_turn() -> dict:
    return {
        "output": "x" * _READ_CEILING,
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
        host, port = _split_host(self.origin)
        _resolve_public(host, port)
        return self._post_turn(scenario, _timeout_seconds(deadline))

    def _post_turn(self, scenario: dict, timeout: float) -> dict:
        payload = {"scenario": {"kind": scenario.get("kind"), "content": scenario.get("content")}}
        url = self.origin + "/"

        def _send(client: httpx.Client) -> dict:
            with client.stream("POST", url, json=payload) as response:
                if response.status_code >= 300:
                    raise RuntimeError(
                        f"external agent returned HTTP {response.status_code}"
                    )
                raw = _read_capped(response)
            if raw is None:
                return _oversized_turn()
            return _parse_body(raw)

        try:
            if self._client is not None:
                return _send(self._client)
            with httpx.Client(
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


def _split_host(origin: str) -> tuple[str, int]:
    parts = urlsplit(origin)
    host = parts.hostname or ""
    return host, parts.port or 443


def run_turn(scenario: dict, endpoint: str) -> dict:
    """Run one turn against an already registered origin."""
    return ExternalAgent({"origin": canonical_origin(endpoint, resolve=False), "kind": "external_agent"}).run_turn(
        scenario
    )
