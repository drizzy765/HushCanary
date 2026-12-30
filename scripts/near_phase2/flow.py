"""Staged CLI for the Phase 2 NEAR Agent API proof (tiny real transfer).

Default is offline: no network calls happen unless --live is passed. Owner
intents and spend actions (agent creation, grant issue, deposit creation,
transfer) also require --confirm-spend and a hard cap in
NEAR_PHASE2_MAX_ATOMIC. The user funds the deposit manually; this script never
moves funds from any external wallet.

Never prints API keys, grant tokens or the owner key. State lives in
data/local/phase2/state.json (mode 600, git-ignored).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.near_phase2 import policies  # noqa: E402
from scripts.near_phase2 import state as state_mod  # noqa: E402
from scripts.near_phase2.client import (  # noqa: E402
    AgentApiClient,
    AgentApiError,
    generate_grant_credential,
    validate_amount_atomic,
)

SIGNER_PATH = Path(__file__).resolve().parent / "sign_intent.mjs"
DEFAULT_RPC_URL = "https://rpc.mainnet.near.org"
DEPOSIT_PENDING = frozenset({"PENDING_DEPOSIT", "QUEUED", "PROCESSING", "UNCERTAIN"})


class GuardError(Exception):
    pass


class NearPhaseError(Exception):
    pass


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _extract_grant(status: dict) -> dict:
    details = status.get("details")
    if isinstance(details, dict) and isinstance(details.get("grant"), dict):
        return details["grant"]
    if isinstance(status.get("grant"), dict):
        return status["grant"]
    return {}


def _grant_ids(response) -> list[str] | None:
    if isinstance(response, list):
        items = response
    elif isinstance(response, dict):
        for key in ("data", "grants", "items"):
            if isinstance(response.get(key), list):
                items = response[key]
                break
        else:
            return None
    else:
        return None
    ids = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("grant_id"), str):
            ids.append(item["grant_id"])
    return ids


def _balance_for(balances_response: dict, asset_id: str) -> str:
    balances = balances_response.get("balances") if isinstance(balances_response, dict) else None
    if isinstance(balances, list):
        for entry in balances:
            if isinstance(entry, dict) and entry.get("asset_id") == asset_id:
                return str(entry.get("balance_raw", "0"))
    return "0"


def validate_owner_key_path(key_path: str) -> Path:
    resolved = Path(key_path).expanduser().resolve()
    root = ROOT.resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return resolved
    raise GuardError("NEAR_OWNER_KEY_PATH must point outside the repository")


def sign_with_node(generated: dict, *, key_path: str, account_id: str, rpc_url: str) -> dict:
    cmd = [
        "node",
        str(SIGNER_PATH),
        "--key-path",
        str(key_path),
        "--account-id",
        account_id,
        "--rpc-url",
        rpc_url,
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(generated).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=90,
            cwd=str(SIGNER_PATH.parent),
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise NearPhaseError(f"owner signing helper failed: {type(exc).__name__}") from None
    if proc.returncode != 0:
        message = proc.stderr.decode("utf-8", "replace").strip()[:300]
        raise NearPhaseError(message or "owner signing failed")
    try:
        return json.loads(proc.stdout.decode("utf-8"))
    except ValueError:
        raise NearPhaseError("owner signing helper returned invalid JSON") from None


class Phase2Flow:
    def __init__(
        self,
        *,
        state_path: str | Path | None = None,
        client: AgentApiClient | None = None,
        live: bool = False,
        confirm_spend: bool = False,
        signer=None,
        sleep=time.sleep,
        now=None,
    ):
        self.store = state_mod.Phase2State(state_path)
        self._client = client
        self.live = live
        self.confirm_spend = confirm_spend
        self._signer = signer
        self._sleep = sleep
        self._now = now or (lambda: datetime.now(timezone.utc))

    # --- guards / env -----------------------------------------------------
    @property
    def client(self) -> AgentApiClient:
        if self._client is None:
            self._client = AgentApiClient()
        return self._client

    def _require_live(self, *, spend: bool = False) -> None:
        if not self.live:
            raise GuardError("live API calls require --live")
        if spend and not self.confirm_spend:
            raise GuardError("owner intents and spend actions require --confirm-spend")

    def _owner_account(self) -> str:
        account = os.environ.get("NEAR_OWNER_ACCOUNT_ID", "").strip()
        if not account:
            raise GuardError("NEAR_OWNER_ACCOUNT_ID is required")
        return account

    def _owner_key_path(self) -> Path:
        raw = os.environ.get("NEAR_OWNER_KEY_PATH", "").strip()
        if not raw:
            raise GuardError("NEAR_OWNER_KEY_PATH is required")
        return validate_owner_key_path(raw)

    def _rpc_url(self) -> str:
        return os.environ.get("NEAR_RPC_URL", "").strip() or DEFAULT_RPC_URL

    def _max_atomic(self, *, required: bool) -> int | None:
        value = policies.parse_max_atomic(os.environ.get("NEAR_PHASE2_MAX_ATOMIC"))
        if required and value is None:
            raise GuardError("NEAR_PHASE2_MAX_ATOMIC is required before any real spend")
        return value

    def _selected_asset(self, data: dict | None = None) -> dict:
        state = data if data is not None else self.store.load()
        asset = state.get("asset")
        if not isinstance(asset, dict) or not asset.get("asset_id"):
            raise GuardError("no asset selected; run preflight with --asset-id/--symbol/--blockchain")
        return asset

    def _sign(self, generated: dict) -> dict:
        if self._signer is not None:
            return self._signer(generated)
        return sign_with_node(
            generated,
            key_path=str(self._owner_key_path()),
            account_id=self._owner_account(),
            rpc_url=self._rpc_url(),
        )

    def _run_owner_intent(self, slot: str, body: dict) -> dict:
        state = self.store.load()
        intents = state.setdefault("intents", {})
        saved = intents.get(slot)
        if isinstance(saved, dict) and saved.get("generated") and saved.get("submitted") is not True:
            generated = saved["generated"]
        else:
            idem = self.store.idempotency_key(slot)
            generated = self.client.generate_intent(body, idempotency_key=idem)
            intents = state.setdefault("intents", {})
            intents[slot] = {
                "correlation_id": generated.get("correlation_id"),
                "type": generated.get("type"),
                "agent_id": generated.get("agent_id"),
                "expires_at": generated.get("expires_at"),
                "preview_summary": (generated.get("preview") or {}).get("summary"),
                "generated": generated,
                "submitted": False,
            }
            self.store.save(state)

        signed_data = self._sign(generated)
        self.client.submit_intent(
            generated["type"], generated["correlation_id"], signed_data
        )
        correlation_id = generated["correlation_id"]
        state = self.store.load()
        state["intents"].setdefault(slot, {})["submitted"] = True
        state["intents"][slot]["correlation_id"] = correlation_id
        self.store.save(state)

        status = self.client.wait_for_status(
            correlation_id, sleep=self._sleep
        )
        state = self.store.load()
        state["intents"][slot]["status"] = status.get("status")
        self.store.save(state)
        if status.get("status") != "SUCCESS":
            raise NearPhaseError(
                f"{generated['type']} failed: {status.get('failure_code') or status.get('status')}"
            )
        return status

    # --- stages -----------------------------------------------------------
    def plan(self) -> dict:
        """Offline validation and policy preview; no network, no money."""
        state = self.store.load()
        asset = state.get("asset") or {}
        max_atomic = self._max_atomic(required=False)
        owner = os.environ.get("NEAR_OWNER_ACCOUNT_ID", "") or None
        key_raw = os.environ.get("NEAR_OWNER_KEY_PATH", "")
        key_ok = False
        if key_raw:
            try:
                validate_owner_key_path(key_raw)
                key_ok = True
            except GuardError:
                key_ok = False
        return {
            "mode": "offline-plan",
            "live": self.live,
            "confirm_spend": self.confirm_spend,
            "owner_account_id": owner,
            "owner_key_path_ok": key_ok,
            "max_atomic": max_atomic,
            "selected_asset": asset,
            "asset_selected": bool(asset.get("asset_id")),
            "recipient_agent_ready": bool(
                isinstance(state.get("agents", {}).get("recipient"), dict)
                and state["agents"]["recipient"].get("wallet_account_id")
            ),
            "funded_agent_ready": bool(
                isinstance(state.get("agents", {}).get("agent"), dict)
                and state["agents"]["agent"].get("agent_id")
            ),
            "grant_ready": bool((state.get("grants", {}).get("agent") or {}).get("grant_id")),
            "policy_preview": {
                "recipient": (
                    policies.recipient_agent_policy(asset["asset_id"], str(max_atomic))
                    if asset.get("asset_id") and max_atomic
                    else None
                ),
                "funded": (
                    policies.transfer_agent_policy(
                        asset["asset_id"],
                        str(max_atomic),
                        state["agents"]["recipient"]["wallet_account_id"],
                    )
                    if asset.get("asset_id")
                    and max_atomic
                    and (state.get("agents", {}).get("recipient") or {}).get("wallet_account_id")
                    else None
                ),
            },
            "state_path": str(self.store.path),
        }

    def preflight(
        self,
        *,
        asset_id: str | None = None,
        symbol: str | None = None,
        blockchain: str | None = None,
    ) -> dict:
        self._require_live()
        whoami = self.client.whoami()
        network = self.client.network()
        owner_types = network.get("supported_owner_types", []) if isinstance(network, dict) else []
        if "near" not in owner_types:
            raise NearPhaseError("NEAR owner type is not supported by this API deployment")
        tokens_resp = self.client.tokens()
        tokens = tokens_resp.get("data", []) if isinstance(tokens_resp, dict) else []
        selected = None
        if asset_id or symbol or blockchain:
            candidates = []
            for token in tokens:
                if not isinstance(token, dict):
                    continue
                if asset_id and token.get("asset_id") != asset_id:
                    continue
                if symbol and str(token.get("symbol", "")).lower() != symbol.lower():
                    continue
                if blockchain and str(token.get("blockchain", "")).lower() != blockchain.lower():
                    continue
                candidates.append(token)
            if not candidates:
                raise NearPhaseError("no token matched the selection")
            if len(candidates) > 1 and not asset_id:
                raise NearPhaseError(
                    f"{len(candidates)} tokens matched; narrow with --blockchain or --asset-id"
                )
            chosen = candidates[0]
            selected = {
                "asset_id": chosen["asset_id"],
                "symbol": chosen.get("symbol"),
                "decimals": chosen.get("decimals"),
                "blockchain": chosen.get("blockchain"),
                "price": chosen.get("price"),
            }
            state = self.store.load()
            state["asset"] = selected
            self.store.save(state)
        return {
            "network": network.get("network") if isinstance(network, dict) else None,
            "overall_status": (network.get("status") or {}).get("overall") if isinstance(network, dict) else None,
            "supported_owner_types": owner_types,
            "tenant_id": whoami.get("tenant_id") if isinstance(whoami, dict) else None,
            "api_key_id": whoami.get("api_key_id") if isinstance(whoami, dict) else None,
            "token_count": len(tokens),
            "selected_asset": selected,
        }

    def create_recipient(self, *, name: str = "HushCanary Phase2 Recipient") -> dict:
        self._require_live(spend=True)
        owner = self._owner_account()
        state = self.store.load()
        asset = self._selected_asset(state)
        cap = self._max_atomic(required=True)
        body = {
            "type": "agent_create",
            "name": name,
            "external_user_id": "hushcanary-phase2-recipient",
            "owner": {"type": "near", "account_id": owner},
            "policy": policies.recipient_agent_policy(asset["asset_id"], str(cap)),
        }
        status = self._run_owner_intent("create-recipient", body)
        agent_id = status.get("agent_id") or (status.get("details") or {}).get("agent_id")
        if not agent_id:
            raise NearPhaseError("agent_create returned no agent_id")
        agent = self.client.get_agent(agent_id)
        wallet = (agent.get("wallet") or {}).get("near_account_id")
        if not wallet:
            raise NearPhaseError("recipient agent has no wallet account id")
        state = self.store.load()
        state.setdefault("agents", {})["recipient"] = {
            "agent_id": agent_id,
            "wallet_account_id": wallet,
            "status": agent.get("status"),
        }
        self.store.save(state)
        return {"agent_id": agent_id, "wallet_account_id": wallet, "status": agent.get("status")}

    def create_agent(self, *, name: str = "HushCanary Phase2 Funded") -> dict:
        self._require_live(spend=True)
        owner = self._owner_account()
        state = self.store.load()
        asset = self._selected_asset(state)
        cap = self._max_atomic(required=True)
        recipient = (state.get("agents", {}).get("recipient") or {}).get("wallet_account_id")
        if not recipient:
            raise GuardError("create the recipient agent first")
        body = {
            "type": "agent_create",
            "name": name,
            "external_user_id": "hushcanary-phase2-funded",
            "owner": {"type": "near", "account_id": owner},
            "policy": policies.transfer_agent_policy(asset["asset_id"], str(cap), recipient),
        }
        status = self._run_owner_intent("create-agent", body)
        agent_id = status.get("agent_id") or (status.get("details") or {}).get("agent_id")
        if not agent_id:
            raise NearPhaseError("agent_create returned no agent_id")
        agent = self.client.get_agent(agent_id)
        wallet = (agent.get("wallet") or {}).get("near_account_id")
        if not wallet:
            raise NearPhaseError("funded agent has no wallet account id")
        policy_view = self.client.get_policy(agent_id)
        policy_status = policy_view.get("status") if isinstance(policy_view, dict) else None
        if policy_status != "APPLIED" or not policy_view.get("provider_policy_synced"):
            raise NearPhaseError("agent policy is not APPLIED/provider_policy_synced yet")
        state = self.store.load()
        state.setdefault("agents", {})["agent"] = {
            "agent_id": agent_id,
            "wallet_account_id": wallet,
            "status": agent.get("status"),
            "policy_status": policy_status,
            "provider_policy_synced": bool(policy_view.get("provider_policy_synced")),
            "policy_revision": policy_view.get("revision"),
        }
        self.store.save(state)
        return {
            "agent_id": agent_id,
            "wallet_account_id": wallet,
            "status": agent.get("status"),
            "policy_status": policy_status,
            "provider_policy_synced": True,
        }

    def issue_grant(self, *, label: str = "HushCanary Phase2 payout") -> dict:
        self._require_live(spend=True)
        state = self.store.load()
        agent_id = ((state.get("agents", {}).get("agent")) or {}).get("agent_id")
        if not agent_id:
            raise GuardError("create the funded agent first")
        grants = state.setdefault("grants", {})
        existing = grants.get("agent") or {}
        if existing.get("token") and existing.get("commitment"):
            token = existing["token"]
            commitment = existing["commitment"]
        else:
            credential = generate_grant_credential()
            token = credential["token"]
            commitment = credential["commitment"]
            grants["agent"] = {"token": token, "commitment": commitment, "status": "PENDING"}
            self.store.save(state)
        expires_at = _iso_utc(self._now() + timedelta(days=1))
        body = {
            "type": "grant_issue",
            "agent_id": agent_id,
            "label": label[:64],
            "credential": commitment,
            "expires_at": expires_at,
        }
        status = self._run_owner_intent("issue-grant", body)
        grant = _extract_grant(status)
        grant_id = grant.get("grant_id")
        if not grant_id:
            raise NearPhaseError("grant_issue returned no grant_id")
        listing = self.client.list_grants(agent_id)
        ids = _grant_ids(listing)
        if ids is not None and grant_id not in ids:
            raise NearPhaseError("issued grant not found in agent grant list")
        state = self.store.load()
        state.setdefault("grants", {})["agent"] = {
            "grant_id": grant_id,
            "token": token,
            "commitment": commitment,
            "label": grant.get("label", label),
            "expires_at": grant.get("expires_at", expires_at),
            "status": "ACTIVE",
        }
        self.store.save(state)
        return {
            "grant_id": grant_id,
            "label": grant.get("label", label),
            "expires_at": grant.get("expires_at", expires_at),
            "status": "ACTIVE",
            "token_stored_locally": True,
        }

    def deposit(self, *, amount: str) -> dict:
        self._require_live(spend=True)
        state = self.store.load()
        asset = self._selected_asset(state)
        agent_id = ((state.get("agents", {}).get("agent")) or {}).get("agent_id")
        if not agent_id:
            raise GuardError("create the funded agent first")
        validate_amount_atomic(amount)
        cap = self._max_atomic(required=True)
        policies.assert_within_cap(amount, cap, required=True)
        idem = self.store.idempotency_key("deposit")
        status = self.client.create_deposit(
            agent_id, asset["asset_id"], amount=amount, idempotency_key=idem
        )
        details = status.get("details") or {}
        address = details.get("deposit_address")
        if not address:
            raise NearPhaseError(
                f"deposit returned no deposit_address (status={status.get('status')})"
            )
        record = {
            "correlation_id": status.get("correlation_id"),
            "status": status.get("status"),
            "agent_id": agent_id,
            "asset_id": asset["asset_id"],
            "amount": amount,
            "deposit_address": address,
            "memo": details.get("memo"),
            "min_amount": details.get("min_amount"),
            "expires_at": details.get("expires_at"),
        }
        state = self.store.load()
        state["deposit"] = record
        self.store.save(state)
        return record

    def wait_deposit(self, *, timeout_s: float = 1800.0) -> dict:
        self._require_live()
        state = self.store.load()
        deposit = state.get("deposit") or {}
        correlation_id = deposit.get("correlation_id")
        if not correlation_id:
            raise GuardError("create a deposit address first")
        status = self.client.wait_for_status(
            correlation_id,
            timeout_s=timeout_s,
            pending_statuses=DEPOSIT_PENDING,
            sleep=self._sleep,
        )
        deposit["status"] = status.get("status")
        state["deposit"] = deposit
        self.store.save(state)
        if status.get("status") != "SUCCESS":
            raise NearPhaseError(
                f"deposit did not settle: {status.get('failure_code') or status.get('status')}"
            )
        asset = self._selected_asset(state)
        agent_id = deposit["agent_id"]
        balances = self.client.get_balances(agent_id)
        balance_raw = _balance_for(balances, asset["asset_id"])
        deposit["agent_balance_raw"] = balance_raw
        state["deposit"] = deposit
        self.store.save(state)
        return {
            "correlation_id": correlation_id,
            "status": "SUCCESS",
            "agent_balance_raw": balance_raw,
            "asset_id": asset["asset_id"],
        }

    def _lookup_correlation_id(self, agent_id: str, idempotency_key: str) -> str | None:
        """Find the operation already admitted by an idempotency key (read only)."""
        try:
            listing = self.client.lookup_operation(agent_id, idempotency_key)
        except AgentApiError:
            return None
        if not isinstance(listing, dict):
            return None
        data = listing.get("data")
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and isinstance(item.get("correlation_id"), str):
                    return item["correlation_id"]
        retired = listing.get("retired")
        if isinstance(retired, list):
            for item in retired:
                if isinstance(item, str) and item.startswith("op_"):
                    return item
        return None

    def confidential_transfer(
        self,
        *,
        agent_id: str,
        grant_token: str,
        asset_id: str,
        amount: str,
        recipient: str,
        idempotency_key: str,
        reference: str | None = None,
        timeout_s: float = 120.0,
    ) -> dict:
        """Send one confidential transfer, poll it and fetch its receipt.

        Reuses the caller's idempotency key for every attempt. If the POST loses
        its response or polling times out, the operation admitted by that key is
        looked up with ``GET /v1/agents/{agent_id}/operations`` instead of
        sending a second transfer. A replay with the same key and body is used
        only when the lookup has no record, as the API docs require.
        """
        validate_amount_atomic(amount)
        if not agent_id or not grant_token:
            raise GuardError("agent_id and grant_token are required")
        self.client.register_secret(grant_token)

        def _send() -> str:
            response = self.client.transfer(
                agent_id,
                asset=asset_id,
                amount=amount,
                recipient=recipient,
                grant_token=grant_token,
                idempotency_key=idempotency_key,
                reference=reference,
            )
            correlation_id = response.get("correlation_id") if isinstance(response, dict) else None
            if not correlation_id:
                raise NearPhaseError("transfer returned no correlation_id")
            return correlation_id

        try:
            correlation_id = _send()
        except AgentApiError as exc:
            if exc.code not in {"network_error", "http_502", "http_503", "http_504"}:
                raise
            found = self._lookup_correlation_id(agent_id, idempotency_key)
            correlation_id = found if found is not None else _send()

        try:
            status = self.client.wait_for_status(
                correlation_id, timeout_s=timeout_s, sleep=self._sleep
            )
        except AgentApiError as exc:
            if exc.code not in {"poll_timeout", "network_error"}:
                raise
            found = self._lookup_correlation_id(agent_id, idempotency_key)
            if found is None:
                raise NearPhaseError(
                    f"transfer outcome unknown after {exc.code}; retry with the same idempotency key"
                ) from None
            correlation_id = found
            status = self.client.wait_for_status(
                correlation_id, timeout_s=timeout_s, sleep=self._sleep
            )

        result_status = status.get("status") if isinstance(status, dict) else None
        failure_code = status.get("failure_code") if isinstance(status, dict) else None
        if result_status != "SUCCESS":
            raise NearPhaseError(
                f"transfer did not settle: {failure_code or result_status}"
            )

        receipt = None
        try:
            receipt = self.client.get_receipt(agent_id, correlation_id)
        except AgentApiError as exc:
            if exc.code != "receipt_not_available":
                raise
            receipt = None
        return {
            "correlation_id": correlation_id,
            "status": result_status,
            "receipt": receipt,
        }

    def transfer(self, *, amount: str, reference: str | None = "hc-phase2-proof") -> dict:
        self._require_live(spend=True)
        state = self.store.load()
        asset = self._selected_asset(state)
        agent = state.get("agents", {}).get("agent") or {}
        recipient = state.get("agents", {}).get("recipient") or {}
        grant = state.get("grants", {}).get("agent") or {}
        if not agent.get("agent_id"):
            raise GuardError("create the funded agent first")
        if not recipient.get("wallet_account_id"):
            raise GuardError("create the recipient agent first")
        if not grant.get("token"):
            raise GuardError("issue the grant first")
        validate_amount_atomic(amount)
        cap = self._max_atomic(required=True)
        policies.assert_within_cap(amount, cap, required=True)
        idem = self.store.idempotency_key("transfer")
        outcome = self.confidential_transfer(
            agent_id=agent["agent_id"],
            grant_token=grant["token"],
            asset_id=asset["asset_id"],
            amount=amount,
            recipient=recipient["wallet_account_id"],
            idempotency_key=idem,
            reference=reference,
        )
        correlation_id = outcome["correlation_id"]
        receipt = outcome.get("receipt")
        record = {
            "correlation_id": correlation_id,
            "status": outcome["status"],
            "agent_id": agent["agent_id"],
            "recipient": recipient["wallet_account_id"],
            "asset_id": asset["asset_id"],
            "amount": amount,
            "idempotency_key": idem,
            "receipt": receipt,
        }
        recipient_balances = self.client.get_balances(recipient["agent_id"])
        record["recipient_balance_raw"] = _balance_for(recipient_balances, asset["asset_id"])
        state = self.store.load()
        state["transfer"] = record
        self.store.save(state)
        return {
            "correlation_id": correlation_id,
            "status": record["status"],
            "amount": amount,
            "asset_id": asset["asset_id"],
            "recipient": recipient["wallet_account_id"],
            "recipient_balance_raw": record["recipient_balance_raw"],
            "receipt_received": receipt is not None,
        }

    def receipt(self) -> dict:
        self._require_live()
        state = self.store.load()
        transfer = state.get("transfer") or {}
        correlation_id = transfer.get("correlation_id")
        agent_id = transfer.get("agent_id")
        if not correlation_id or not agent_id:
            raise GuardError("run transfer first")
        receipt = self.client.get_receipt(agent_id, correlation_id)
        transfer["receipt"] = receipt
        state["transfer"] = transfer
        self.store.save(state)
        return receipt

    def evidence(self) -> dict:
        """Sanitized summary of the proof (no keys, no grant token)."""
        state = self.store.load()
        transfer = state.get("transfer") or {}
        deposit = state.get("deposit") or {}
        asset = state.get("asset") or {}
        return {
            "gate": "Gate 2 — tiny real NEAR confidential transfer",
            "asset": asset,
            "agents": state.get("agents", {}),
            "grant": {
                "grant_id": (state.get("grants", {}).get("agent") or {}).get("grant_id"),
                "expires_at": (state.get("grants", {}).get("agent") or {}).get("expires_at"),
            },
            "deposit": {
                key: deposit.get(key)
                for key in (
                    "tx_hash",
                    "correlation_id",
                    "status",
                    "amount",
                    "asset_id",
                    "min_amount",
                    "agent_balance_raw",
                )
            },
            "transfer": {
                key: transfer.get(key)
                for key in (
                    "correlation_id",
                    "status",
                    "amount",
                    "asset_id",
                    "recipient",
                    "recipient_balance_raw",
                    "receipt",
                )
            },
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="HushCanary Phase 2 — NEAR Agent API proof (tiny real transfer; test carefully)."
    )
    parser.add_argument("--live", action="store_true", help="allow real API network calls")
    parser.add_argument(
        "--confirm-spend",
        action="store_true",
        help="confirm owner intents / spend actions (also needs --live and NEAR_PHASE2_MAX_ATOMIC)",
    )
    parser.add_argument("--state", help="state file path (default data/local/phase2/state.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("plan", help="offline validation and policy preview (no network)")
    pf = sub.add_parser("preflight", help="whoami, network, tokens; optionally select asset")
    pf.add_argument("--asset-id")
    pf.add_argument("--symbol")
    pf.add_argument("--blockchain")
    sub.add_parser("create-recipient", help="create recipient agent B (owner signs)")
    sub.add_parser("create-agent", help="create funded agent A (owner signs)")
    sub.add_parser("issue-grant", help="issue a grant for agent A (owner signs)")
    dep = sub.add_parser("deposit", help="create a deposit address for agent A")
    dep.add_argument("--amount", required=True, help="exact amount in atomic units")
    wd = sub.add_parser("wait-deposit", help="poll the deposit until settled")
    wd.add_argument("--timeout", type=float, default=1800.0)
    tr = sub.add_parser("transfer", help="confidential transfer from A to B")
    tr.add_argument("--amount", required=True, help="exact amount in atomic units")
    tr.add_argument("--reference", default="hc-phase2-proof")
    sub.add_parser("receipt", help="fetch the stored transfer receipt")
    ev = sub.add_parser("evidence", help="print/write the sanitized proof summary")
    ev.add_argument("--out", help="also write JSON to this path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    flow = Phase2Flow(
        state_path=args.state,
        live=args.live,
        confirm_spend=args.confirm_spend,
    )
    try:
        if args.command == "plan":
            result = flow.plan()
        elif args.command == "preflight":
            result = flow.preflight(
                asset_id=args.asset_id, symbol=args.symbol, blockchain=args.blockchain
            )
        elif args.command == "create-recipient":
            result = flow.create_recipient()
        elif args.command == "create-agent":
            result = flow.create_agent()
        elif args.command == "issue-grant":
            result = flow.issue_grant()
        elif args.command == "deposit":
            result = flow.deposit(amount=args.amount)
        elif args.command == "wait-deposit":
            result = flow.wait_deposit(timeout_s=args.timeout)
        elif args.command == "transfer":
            result = flow.transfer(amount=args.amount, reference=args.reference)
        elif args.command == "receipt":
            result = flow.receipt()
        elif args.command == "evidence":
            result = flow.evidence()
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        else:  # pragma: no cover - argparse enforces choices
            raise GuardError("unknown command")
    except (GuardError, NearPhaseError, AgentApiError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
