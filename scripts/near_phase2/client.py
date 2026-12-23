"""Thin Python client for the NEAR Intents Agent API (Phase 2 spike).

Reads NEAR_INTENTS_AGENT_API_KEY / NEAR_INTENTS_AGENT_API_URL from the
environment. Never logs API keys or grant tokens; callers may register extra
secrets for redaction before printing errors or state.

Docs: https://docs.near-intents.org/integration/agent-api/
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import time
import uuid
from typing import Any, Callable

import httpx

DEFAULT_BASE_URL = "https://api.agentsonintents.com"
USER_AGENT = "hushcanary-phase2/0.1"

AMOUNT_RE = re.compile(r"^[1-9][0-9]{0,77}$")
IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
NEAR_ACCOUNT_RE = re.compile(r"^(?:[a-z\d]+[-_])*[a-z\d]+(?:\.(?:[a-z\d]+[-_])*[a-z\d]+)*$")

PENDING_STATUSES = frozenset({"QUEUED", "PROCESSING", "UNCERTAIN"})
FINAL_STATUSES = frozenset({"SUCCESS", "FAILED", "REFUNDED", "NEEDS_REVIEW"})
HUMAN_STATUSES = frozenset({"PENDING_SIGNATURE", "PENDING_DEPOSIT", "PENDING_APPROVAL"})


class AgentApiError(Exception):
    """API or transport error. Never carries request headers or credentials."""

    def __init__(
        self,
        status_code: int | None,
        code: str,
        title: str = "",
        *,
        detail: str | None = None,
        layer: str | None = None,
        retryable: bool | None = None,
        request_id: str | None = None,
    ):
        self.status_code = status_code
        self.code = code
        self.title = title
        self.detail = detail
        self.layer = layer
        self.retryable = retryable
        self.request_id = request_id
        parts = []
        if status_code is not None:
            parts.append(f"HTTP {status_code}")
        parts.append(code)
        if title:
            parts.append(f"({title})")
        super().__init__("Agent API error: " + " ".join(parts))


def generate_idempotency_key(prefix: str = "hc") -> str:
    key = f"{prefix}-{uuid.uuid4().hex}"
    if not IDEMPOTENCY_RE.match(key):
        raise ValueError("generated idempotency key does not match API pattern")
    return key


def generate_grant_credential() -> dict:
    """Create a grant token locally plus its SHA-256 commitment (only the commitment is sent)."""
    token = "ngt_" + base64.urlsafe_b64encode(os.urandom(32)).decode("ascii").rstrip("=")
    commitment = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return {"token": token, "commitment": commitment}


def validate_amount_atomic(amount: str) -> str:
    if not isinstance(amount, str) or not AMOUNT_RE.match(amount):
        raise ValueError("amount must be a positive integer string in atomic units")
    return amount


def validate_idempotency_key(key: str) -> str:
    if not isinstance(key, str) or not IDEMPOTENCY_RE.match(key):
        raise ValueError("idempotency key must match ^[A-Za-z0-9._:-]{8,128}$")
    return key


class AgentApiClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 65.0,
    ):
        key = api_key if api_key is not None else os.environ.get("NEAR_INTENTS_AGENT_API_KEY", "")
        if not key:
            raise ValueError("NEAR_INTENTS_AGENT_API_KEY is required")
        self._api_key = key
        base = base_url or os.environ.get("NEAR_INTENTS_AGENT_API_URL") or DEFAULT_BASE_URL
        self._base_url = base.rstrip("/")
        self._transport = transport
        self._timeout = timeout
        self._secrets: set[str] = {key}

    def register_secret(self, secret: str | None) -> None:
        if secret:
            self._secrets.add(secret)

    def redact(self, text: Any) -> str:
        result = str(text)
        for secret in self._secrets:
            if secret:
                result = result.replace(secret, "[REDACTED]")
        return result

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict | None = None,
        params: dict | None = None,
        grant_token: str | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        headers = {
            "X-API-Key": self._api_key,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if grant_token:
            self.register_secret(grant_token)
            headers["X-Grant-Token"] = grant_token
        if idempotency_key:
            validate_idempotency_key(idempotency_key)
            headers["Idempotency-Key"] = idempotency_key
        if json_body is not None:
            headers["Content-Type"] = "application/json"

        url = f"{self._base_url}{path}"
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport, follow_redirects=False
            ) as client:
                response = client.request(
                    method, url, json=json_body, params=params, headers=headers
                )
        except httpx.HTTPError as exc:
            raise AgentApiError(None, "network_error", type(exc).__name__) from None

        if response.status_code >= 400:
            raise self._error_from_response(response)
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            raise AgentApiError(response.status_code, "invalid_json_response") from None

    def _error_from_response(self, response: httpx.Response) -> AgentApiError:
        code = f"http_{response.status_code}"
        title = ""
        detail = None
        layer = None
        retryable = None
        request_id = None
        try:
            data = response.json()
        except ValueError:
            data = None
        if isinstance(data, dict):
            meta = data.get("meta")
            if isinstance(meta, dict) and isinstance(meta.get("request_id"), str):
                request_id = meta["request_id"]
            errors = data.get("errors")
            if isinstance(errors, list) and errors and isinstance(errors[0], dict):
                first = errors[0]
                if isinstance(first.get("code"), str):
                    code = first["code"]
                if isinstance(first.get("title"), str):
                    title = first["title"]
                if isinstance(first.get("detail"), str):
                    detail = first["detail"]
                if isinstance(first.get("layer"), str):
                    layer = first["layer"]
                first_meta = first.get("meta")
                if isinstance(first_meta, dict) and isinstance(first_meta.get("retryable"), bool):
                    retryable = first_meta["retryable"]
        return AgentApiError(
            response.status_code,
            code,
            title,
            detail=detail,
            layer=layer,
            retryable=retryable,
            request_id=request_id,
        )

    # --- public reads -----------------------------------------------------
    def whoami(self) -> dict:
        return self._request("GET", "/v1/whoami")

    def network(self) -> dict:
        return self._request("GET", "/v1/network")

    def tokens(self) -> Any:
        return self._request("GET", "/v1/tokens")

    def get_agent(self, agent_id: str) -> dict:
        return self._request("GET", f"/v1/agents/{agent_id}")

    def get_policy(self, agent_id: str) -> dict:
        return self._request("GET", f"/v1/agents/{agent_id}/policy")

    def list_grants(self, agent_id: str) -> Any:
        return self._request("GET", f"/v1/agents/{agent_id}/grants")

    def get_balances(self, agent_id: str, *, source: str | None = None) -> dict:
        params = {"source": source} if source else None
        return self._request("GET", f"/v1/agents/{agent_id}/balances", params=params)

    def get_history(self, agent_id: str, *, params: dict | None = None) -> Any:
        return self._request("GET", f"/v1/agents/{agent_id}/history", params=params)

    def lookup_operation(self, agent_id: str, idempotency_key: str) -> Any:
        return self._request(
            "GET",
            f"/v1/agents/{agent_id}/operations",
            params={"idempotency_key": idempotency_key},
        )

    # --- owner intents ----------------------------------------------------
    def generate_intent(self, body: dict, *, idempotency_key: str | None = None) -> dict:
        return self._request(
            "POST",
            "/v1/generate-intent",
            json_body=body,
            idempotency_key=idempotency_key,
        )

    def submit_intent(self, intent_type: str, correlation_id: str, signed_data: dict) -> dict:
        return self._request(
            "POST",
            "/v1/submit-intent",
            json_body={
                "type": intent_type,
                "correlation_id": correlation_id,
                "signed_data": signed_data,
            },
        )

    def get_status(self, correlation_id: str, *, wait_ms: int = 30000) -> dict:
        return self._request(
            "GET",
            "/v1/status",
            params={"correlation_id": correlation_id, "wait_ms": wait_ms},
        )

    def wait_for_status(
        self,
        correlation_id: str,
        *,
        timeout_s: float = 120.0,
        wait_ms: int = 30000,
        poll_interval_s: float = 1.0,
        pending_statuses: frozenset[str] = PENDING_STATUSES,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> dict:
        """Poll until a non-pending status. Keeps polling UNCERTAIN on the same correlation id."""
        deadline = clock() + timeout_s
        while True:
            status = self.get_status(correlation_id, wait_ms=wait_ms)
            state = status.get("status") if isinstance(status, dict) else None
            if state not in pending_statuses:
                return status
            if clock() >= deadline:
                raise AgentApiError(None, "poll_timeout", f"last status {state}")
            sleep(poll_interval_s)

    # --- agent actions ----------------------------------------------------
    def create_deposit(
        self,
        agent_id: str,
        origin_asset: str,
        *,
        amount: str | None = None,
        destination_asset: str | None = None,
        note: str | None = None,
        idempotency_key: str,
    ) -> dict:
        if not isinstance(origin_asset, str) or not origin_asset:
            raise ValueError("origin_asset is required")
        body: dict[str, Any] = {"origin_asset": origin_asset, "confidential": True}
        if amount is not None:
            body["amount"] = validate_amount_atomic(amount)
        if destination_asset is not None:
            body["destination_asset"] = destination_asset
        if note is not None:
            body["note"] = note
        return self._request(
            "POST",
            f"/v1/agents/{agent_id}/deposit",
            json_body=body,
            idempotency_key=idempotency_key,
        )

    def transfer(
        self,
        agent_id: str,
        *,
        asset: str,
        amount: str,
        recipient: str,
        grant_token: str,
        idempotency_key: str,
        reference: str | None = None,
        note: str | None = None,
    ) -> dict:
        validate_amount_atomic(amount)
        if not isinstance(recipient, str) or not (2 <= len(recipient) <= 64) or not NEAR_ACCOUNT_RE.match(recipient):
            raise ValueError("recipient must be a NEAR-style account id (2-64 chars)")
        if not grant_token:
            raise ValueError("grant_token is required for transfer")
        body: dict[str, Any] = {
            "asset": asset,
            "amount": amount,
            "recipient": recipient,
            "confidential": True,
        }
        if reference is not None:
            body["reference"] = reference
        if note is not None:
            body["note"] = note
        return self._request(
            "POST",
            f"/v1/agents/{agent_id}/transfer",
            json_body=body,
            grant_token=grant_token,
            idempotency_key=idempotency_key,
        )

    def get_receipt(self, agent_id: str, correlation_id: str) -> dict:
        return self._request(
            "GET", f"/v1/agents/{agent_id}/operations/{correlation_id}/receipt"
        )

    def list_receipts(
        self, agent_id: str, *, receipt_type: str = "transfer", limit: int = 50, cursor: str | None = None
    ) -> dict:
        params: dict[str, Any] = {"type": receipt_type, "limit": limit}
        if cursor:
            params["cursor"] = cursor
        return self._request("GET", f"/v1/agents/{agent_id}/receipts", params=params)
