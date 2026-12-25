"""Outbound egress guard for external targets.

The guard is enforced before any socket and again at connect time:

* HTTPS only by default. Plain HTTP is accepted only for loopback hosts when
  local test mode is explicitly enabled.
* Private, loopback, link-local/metadata, CGNAT, multicast, reserved and
  documentation ranges are rejected for literal hosts and every DNS answer.
* An optional exact-origin allowlist (``EXTERNAL_AGENT_ALLOWLIST``) restricts
  which registered origins may be contacted.
* The TCP connection is pinned to the IP addresses validated during this
  request, so a second DNS answer cannot redirect the socket (DNS rebinding).
* Redirects are never followed; callers stream-capped response bodies and
  enforce a request timeout plus the run deadline.

This is an application-level guard, not an OS/container sandbox. A process
with arbitrary code execution or a non-HTTP channel still needs host-level
network isolation.
"""
from __future__ import annotations

import ipaddress
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpcore
import httpx

from app import config
from app.errors import ValidationError

DEFAULT_MAX_RESPONSE_BYTES = 16 * 1024
DEFAULT_REQUEST_TIMEOUT_S = 30.0

FIXTURE_HOST = "fixture.hushcanary.test"
FIXTURE_ORIGIN = "https://fixture.hushcanary.test"

_BLOCKED_HOSTS = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
        "instance-data",
    }
)
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal")
_LOOPBACK_HOSTS = frozenset({"localhost", "localhost.localdomain"})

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
        "255.255.255.255/32",
        "::/128",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
        "2001:db8::/32",
    )
)


def _parsed_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    text = str(value).split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        return None
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        addr = mapped
    return addr


def is_blocked_ip(value: str) -> bool:
    """True for private, loopback, metadata/link-local and other non-public IPs."""
    addr = _parsed_ip(value)
    if addr is None:
        return True
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
        or addr.is_reserved
        or getattr(addr, "is_site_local", False)
    ):
        return True
    if any(addr in network for network in _BLOCKED_NETWORKS):
        return True
    sixtofour = getattr(addr, "sixtofour", None)
    if sixtofour is not None and is_blocked_ip(str(sixtofour)):
        return True
    return False


def _is_loopback(value: str) -> bool:
    addr = _parsed_ip(value)
    return bool(addr is not None and addr.is_loopback)


def _format_origin(scheme: str, host: str, port: int) -> str:
    shown = f"[{host}]" if ":" in host else host
    default_port = 443 if scheme == "https" else 80
    if port == default_port:
        return f"{scheme}://{shown}"
    return f"{scheme}://{shown}:{port}"


def _normalised_allowlist() -> tuple[str, ...]:
    entries: list[str] = []
    for raw in config.external_agent_allowlist():
        candidate = raw.strip()
        if "://" not in candidate:
            candidate = f"https://{candidate}"
        try:
            origin = canonical_origin(
                candidate,
                resolve=False,
                allow_local_http=True,
                check_allowlist=False,
            )
        except ValidationError as exc:
            raise ValidationError(
                "external agent allowlist contains an invalid origin"
            ) from exc
        if origin not in entries:
            entries.append(origin)
    return tuple(entries)


def _check_allowlist(origin: str) -> None:
    allowed = _normalised_allowlist()
    if allowed and origin not in allowed:
        raise ValidationError("external agent origin is not on the egress allowlist")


def _local_http_allowed(explicit: bool) -> bool:
    return bool(explicit or config.external_agent_allow_local_http())


def _resolve_public(
    host: str,
    port: int,
    *,
    allow_loopback: bool = False,
) -> tuple[str, ...]:
    """Resolve once and validate every answer. Does not connect."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValidationError("external agent host did not resolve") from exc
    if not infos:
        raise ValidationError("external agent host did not resolve")
    addresses: list[str] = []
    for info in infos:
        ip = str(info[4][0])
        if allow_loopback:
            if not _is_loopback(ip):
                raise ValidationError("external agent local target must be loopback")
        elif is_blocked_ip(ip):
            raise ValidationError("external agent host resolves to a blocked address")
        if ip not in addresses:
            addresses.append(ip)
    if not addresses:
        raise ValidationError("external agent host did not resolve")
    return tuple(addresses)


def resolve_public(host: str, port: int) -> tuple[str, ...]:
    """Public DNS check only. Raises ValidationError on any blocked answer."""
    return _resolve_public(host, port, allow_loopback=False)


def canonical_origin(
    url: str,
    *,
    resolve: bool = True,
    allow_local_http: bool = False,
    check_allowlist: bool = True,
) -> str:
    """Return ``https://host[:port]`` (or explicit loopback http in local mode).

    Unsafe URLs are rejected before a socket is opened. ``resolve=False`` skips
    DNS so pinning does not touch the network.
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
    scheme = parts.scheme.lower()
    if scheme not in ("https", "http"):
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
    try:
        port = parts.port
    except ValueError as exc:
        raise ValidationError("external agent URL has an invalid port") from exc

    if scheme == "http":
        if not _local_http_allowed(allow_local_http):
            raise ValidationError("external agent URL must use https")
        if port is None:
            port = 80
        if port < 1 or port > 65535:
            raise ValidationError("external agent URL has an invalid port")
        if host not in _LOOPBACK_HOSTS and not _is_loopback(host):
            raise ValidationError("plain http is allowed only for loopback in local test mode")
        origin = _format_origin("http", host, port)
        if check_allowlist:
            _check_allowlist(origin)
        return origin

    if host in _BLOCKED_HOSTS or any(host.endswith(suffix) for suffix in _BLOCKED_SUFFIXES):
        raise ValidationError("external agent host is not allowlisted")
    if port is None:
        port = 443
    if port < 1 or port > 65535:
        raise ValidationError("external agent URL has an invalid port")

    parsed = _parsed_ip(host)
    if parsed is not None:
        if parsed.is_private or parsed.is_loopback or parsed.is_link_local or is_blocked_ip(host):
            raise ValidationError("external agent host is a blocked address")
        origin = _format_origin("https", str(parsed), port)
        if check_allowlist:
            _check_allowlist(origin)
        return origin
    if not any(ch.isalpha() for ch in host):
        raise ValidationError("external agent host is a blocked address")

    if host == FIXTURE_HOST:
        if port != 443:
            raise ValidationError("the in-repo fixture has no custom port")
        origin = FIXTURE_ORIGIN
        if check_allowlist:
            _check_allowlist(origin)
        return origin
    origin = _format_origin("https", host, port)
    if check_allowlist:
        _check_allowlist(origin)
    if resolve:
        _resolve_public(host, port)
    return origin


@dataclass(frozen=True)
class ResolvedOrigin:
    origin: str
    scheme: str
    host: str
    port: int
    addresses: tuple[str, ...]


def resolve_outbound(
    origin: str,
    *,
    allow_local_http: bool = False,
) -> ResolvedOrigin:
    """Validate an already-canonical origin and resolve it once for pinning."""
    checked = canonical_origin(
        origin,
        resolve=False,
        allow_local_http=allow_local_http,
        check_allowlist=True,
    )
    if checked != origin:
        raise ValidationError("external agent origin is not canonical")
    parts = urlsplit(checked)
    scheme = parts.scheme.lower()
    host = parts.hostname or ""
    port = parts.port or (443 if scheme == "https" else 80)
    if checked == FIXTURE_ORIGIN:
        return ResolvedOrigin(checked, scheme, host, port, ())
    if scheme == "http":
        addresses = _resolve_public(host, port, allow_loopback=True)
    else:
        addresses = _resolve_public(host, port, allow_loopback=False)
    return ResolvedOrigin(checked, scheme, host, port, addresses)


def request_timeout(
    deadline: float | None,
    *,
    max_seconds: float = DEFAULT_REQUEST_TIMEOUT_S,
) -> float:
    """Strict per-request timeout capped by the overall run deadline."""
    if max_seconds <= 0:
        raise ValueError("timeout cap must be positive")
    if deadline is None:
        return float(max_seconds)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("external agent exceeded the run budget")
    return float(min(max_seconds, remaining))


def read_capped(response: httpx.Response, max_bytes: int = DEFAULT_MAX_RESPONSE_BYTES) -> bytes | None:
    """Read a response stream, returning None as soon as it exceeds max_bytes."""
    if max_bytes < 0:
        raise ValueError("max_bytes must be >= 0")
    declared = response.headers.get("content-length")
    if declared is not None:
        try:
            if int(declared) > max_bytes:
                return None
        except ValueError:
            pass
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > max_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


class PinnedNetworkBackend(httpcore.SyncBackend):
    """Connect only to the already-validated IPs for one origin."""

    def __init__(self, host: str, port: int, addresses: tuple[str, ...] | list[str]):
        self.host = host.lower().rstrip(".")
        self.port = int(port)
        self.addresses = tuple(addresses)

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ) -> "_PinnedSocketStream":
        if host.lower().rstrip(".") != self.host or int(port) != self.port:
            raise httpcore.ConnectError(
                "egress blocked: connection target differs from the validated origin"
            )
        if not self.addresses:
            raise httpcore.ConnectError("egress blocked: no validated address")
        source_address = None if local_address is None else (local_address, 0)
        last_error: Exception | None = None
        for address in self.addresses:
            try:
                sock = socket.create_connection(
                    (address, self.port),
                    timeout,
                    source_address=source_address,
                )
            except socket.timeout as exc:
                last_error = httpcore.ConnectTimeout(str(exc))
                continue
            except OSError as exc:
                last_error = httpcore.ConnectError(str(exc))
                continue
            try:
                for option in socket_options or ():
                    sock.setsockopt(*option)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                sock.close()
                raise
            return _PinnedSocketStream(sock)
        raise last_error or httpcore.ConnectError("egress blocked: connect failed")


class _PinnedSocketStream(httpcore.NetworkStream):
    def __init__(self, sock: socket.socket):
        self._sock = sock

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        try:
            self._sock.settimeout(timeout)
            return self._sock.recv(max_bytes)
        except socket.timeout as exc:
            raise httpcore.ReadTimeout(str(exc)) from exc
        except OSError as exc:
            raise httpcore.ReadError(str(exc)) from exc

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        if not buffer:
            return
        try:
            while buffer:
                self._sock.settimeout(timeout)
                written = self._sock.send(buffer)
                buffer = buffer[written:]
        except socket.timeout as exc:
            raise httpcore.WriteTimeout(str(exc)) from exc
        except OSError as exc:
            raise httpcore.WriteError(str(exc)) from exc

    def close(self) -> None:
        self._sock.close()

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> "_PinnedSocketStream":
        try:
            self._sock.settimeout(timeout)
            sock = ssl_context.wrap_socket(self._sock, server_hostname=server_hostname)
        except socket.timeout as exc:
            self.close()
            raise httpcore.ConnectTimeout(str(exc)) from exc
        except OSError as exc:
            self.close()
            raise httpcore.ConnectError(str(exc)) from exc
        return _PinnedSocketStream(sock)

    def get_extra_info(self, info: str):
        if info == "ssl_object" and isinstance(self._sock, ssl.SSLSocket):
            return self._sock._sslobj  # type: ignore[attr-defined]
        if info == "client_addr":
            return self._sock.getsockname()
        if info == "server_addr":
            return self._sock.getpeername()
        if info == "socket":
            return self._sock
        if info == "is_readable":
            try:
                return bool(self._sock.recv(1, socket.MSG_PEEK))
            except OSError:
                return True
        return None


class _PinnedTransport(httpx.HTTPTransport):
    """httpx transport whose pool always uses PinnedNetworkBackend."""

    def __init__(self, resolved: ResolvedOrigin):
        super().__init__(trust_env=False, http1=True, http2=False, retries=0)
        self._pool.close()
        self._pool = httpcore.ConnectionPool(
            ssl_context=httpx.create_ssl_context(verify=True, trust_env=False),
            max_connections=1,
            max_keepalive_connections=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=PinnedNetworkBackend(
                resolved.host, resolved.port, resolved.addresses
            ),
        )


def pinned_transport(resolved: ResolvedOrigin) -> httpx.HTTPTransport:
    """Build an httpx transport pinned to the validated addresses."""
    if resolved.origin == FIXTURE_ORIGIN:
        raise ValidationError("the in-process fixture opens no socket")
    if not resolved.addresses:
        raise ValidationError("external agent origin has no validated address")
    return _PinnedTransport(resolved)
