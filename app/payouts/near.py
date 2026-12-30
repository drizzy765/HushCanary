"""NEAR Confidential Intents payout adapter — live rail, off by default.

Selected only when ``PAYOUT_RAIL=near`` (and never when ``APP_ENV=demo``).
Every payout needs explicit owner approval (``PayoutRequest.approved_by``), is
capped at 1 USDC, and must fit the remaining ``NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC``
budget. Sending reuses the transfer, polling and receipt logic from
``scripts/near_phase2/flow.py`` (``Phase2Flow.confidential_transfer``).

Recipients (official docs, read 30 Dec 2026):
- https://docs.near-intents.org/integration/agent-api/policies-and-limits
  One agent has one policy shared by every grant; ``destinations.mode="only"``
  accepts a list of up to 256 entries, each a transfer entry
  ``{"action": "transfer", "address": <NEAR account>, "confidential": true}``.
  So one funded agent can pay many recipients that the owner has added to the
  policy; adding a recipient is an owner-signed ``policy_update``. This adapter
  only pays a destination already on the policy and never edits the policy.
- https://docs.near-intents.org/api-reference/executions/transfer-an-asset-to-another-near-intents-account
  Transfer is from the agent's confidential balance to the recipient's
  confidential balance; recipient is a NEAR account id (2-64 chars).
- https://docs.near-intents.org/integration/agent-api/status-and-errors
  ``UNCERTAIN`` keeps polling the same ``correlation_id``; never resend with a
  new ``Idempotency-Key``. ``GET /v1/agents/{agent_id}/operations?idempotency_key=``
  reads the operation a key admitted and sends nothing again.
"""
from __future__ import annotations

import time
from decimal import Decimal, InvalidOperation
from typing import Any

from app import config, db
from app.payouts.base import (
    PayoutError,
    PayoutRefused,
    PayoutRequest,
    PayoutResult,
    PayoutUnavailable,
)
from scripts.near_phase2.client import AgentApiClient, AgentApiError, NEAR_ACCOUNT_RE
from scripts.near_phase2.flow import NearPhaseError, Phase2Flow

RAIL = "NEAR_CONFIDENTIAL"
LABEL = "NEAR CONFIDENTIAL"

ASSET_SYMBOL = "USDC"
ATOMIC_DECIMALS = 6
HARD_CAP_ATOMIC = 1_000_000  # 1 USDC per payout, never higher


def _to_atomic(amount: str) -> int:
    try:
        value = Decimal(str(amount).strip())
    except (InvalidOperation, ValueError):
        raise PayoutRefused("payout amount is not a number") from None
    if not value.is_finite() or value <= 0:
        raise PayoutRefused("payout amount must be greater than zero")
    scaled = value * (Decimal(10) ** ATOMIC_DECIMALS)
    if scaled != scaled.to_integral_value():
        raise PayoutRefused("payout amount has more than 6 decimal places")
    return int(scaled)


class NearAdapter:
    rail = RAIL
    is_real_money = True
    label = LABEL
    hard_cap_atomic = HARD_CAP_ATOMIC

    def __init__(self, *, client: AgentApiClient | None = None, sleep=time.sleep):
        self._client = client
        self._sleep = sleep

    # --- configuration ----------------------------------------------------
    def _require_environment(self) -> dict[str, str]:
        if config.is_demo():
            raise PayoutRefused(
                "the NEAR payout rail is disabled when APP_ENV=demo"
            )
        if config.payout_rail() != "near":
            raise PayoutUnavailable(
                "the NEAR payout rail is not selected; set PAYOUT_RAIL=near"
            )
        values = {
            "NEAR_INTENTS_AGENT_API_KEY": config.near_intents_agent_api_key(),
            "NEAR_PAYOUT_AGENT_ID": config.near_payout_agent_id(),
            "NEAR_PAYOUT_GRANT_TOKEN": config.near_payout_grant_token(),
            "NEAR_PAYOUT_ASSET_ID": config.near_payout_asset_id(),
            "NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC": config.near_payout_total_budget_atomic(),
        }
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise PayoutUnavailable(
                "NEAR payout rail is not configured; missing " + ", ".join(missing)
            )
        return {
            "agent_id": str(values["NEAR_PAYOUT_AGENT_ID"]),
            "grant_token": str(values["NEAR_PAYOUT_GRANT_TOKEN"]),
            "asset_id": str(values["NEAR_PAYOUT_ASSET_ID"]),
            "budget_atomic": str(values["NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC"]),
        }

    def _client_or_create(self) -> AgentApiClient:
        if self._client is None:
            try:
                self._client = AgentApiClient(
                    config.near_intents_agent_api_key(),
                    config.near_intents_agent_api_url(),
                )
            except ValueError:
                raise PayoutUnavailable(
                    "NEAR payout rail is not configured; missing NEAR_INTENTS_AGENT_API_KEY"
                ) from None
        return self._client

    # --- guards -----------------------------------------------------------
    def _atomic_for(self, request: PayoutRequest) -> int:
        if request.asset.strip().upper() != ASSET_SYMBOL:
            raise PayoutRefused("the live NEAR rail pays USDC only")
        atomic = _to_atomic(request.amount)
        cap = self.hard_cap_atomic
        try:
            configured = config.near_payout_max_atomic()
        except Exception:
            configured = None
        if configured is not None:
            cap = min(cap, configured)
        if atomic > cap:
            raise PayoutRefused(
                f"payout amount {atomic} atomic exceeds the hard cap of {cap} atomic units "
                f"({cap / 10 ** ATOMIC_DECIMALS} USDC) per payout"
            )
        return atomic

    def _spent_atomic(self) -> int:
        with db.connection() as conn:
            rows = conn.execute(
                "SELECT amount FROM payouts WHERE rail = ? AND status = 'PAID' "
                "AND is_real_money = 1",
                (RAIL,),
            ).fetchall()
        total = 0
        for row in rows:
            try:
                total += _to_atomic(row["amount"])
            except PayoutRefused:
                continue
        return total

    def _check_budget(self, atomic: int, budget_atomic: int) -> None:
        spent = self._spent_atomic()
        if spent + atomic > budget_atomic:
            raise PayoutRefused(
                f"payout of {atomic} atomic exceeds the total NEAR payout budget "
                f"({spent} of {budget_atomic} atomic already paid)"
            )

    def _check_destination(self, destination: str | None) -> str:
        if not destination or not isinstance(destination, str):
            raise PayoutRefused("a NEAR account id is required as the payout destination")
        recipient = destination.strip()
        if len(recipient) > 64 or not NEAR_ACCOUNT_RE.match(recipient):
            raise PayoutRefused(
                "payout destination must be a NEAR account id (2-64 lowercase chars)"
            )
        return recipient

    def _check_policy(self, client: AgentApiClient, agent_id: str, recipient: str) -> None:
        """Refuse unless the owner-signed policy allows this recipient."""
        try:
            view = client.get_policy(agent_id)
        except AgentApiError as exc:
            raise PayoutError(
                f"could not read the NEAR agent policy: {exc.code}"
            ) from None
        if not isinstance(view, dict):
            raise PayoutRefused("NEAR agent policy is unavailable")
        if view.get("status") != "APPLIED" or not view.get("provider_policy_synced"):
            raise PayoutRefused("NEAR agent policy is not APPLIED and provider-synced")
        policy = view.get("policy") if isinstance(view.get("policy"), dict) else None
        if not policy:
            raise PayoutRefused("NEAR agent policy is empty")
        if policy.get("frozen"):
            raise PayoutRefused("NEAR agent policy is frozen")
        if "transfer" not in (policy.get("actions") or []):
            raise PayoutRefused("NEAR agent policy does not allow transfers")
        if policy.get("confidential") is not True:
            raise PayoutRefused("NEAR agent policy is not confidential-only")
        destinations = policy.get("destinations") if isinstance(policy.get("destinations"), dict) else {}
        entries = destinations.get("list") if isinstance(destinations.get("list"), list) else []
        allowed = any(
            isinstance(entry, dict)
            and entry.get("action") == "transfer"
            and entry.get("address") == recipient
            and entry.get("confidential") is True
            for entry in entries
        )
        if destinations.get("mode") != "only" or not allowed:
            raise PayoutRefused(
                "payout destination is not on the NEAR agent policy allowlist; "
                "the owner must add it with a signed policy_update first"
            )
        asset = str(config.near_payout_asset_id())
        assets = policy.get("assets")
        if isinstance(assets, list) and asset not in assets:
            raise PayoutRefused("NEAR payout asset is not allowed by the agent policy")
        limits = policy.get("limits") if isinstance(policy.get("limits"), dict) else {}
        per_tx = limits.get("per_transaction") if isinstance(limits.get("per_transaction"), dict) else {}
        if asset in per_tx:
            try:
                policy_cap = int(str(per_tx[asset]))
            except ValueError:
                policy_cap = 0
            if policy_cap <= 0:
                raise PayoutRefused("NEAR agent policy per-transaction cap is invalid")

    # --- send -------------------------------------------------------------
    def send(self, request: PayoutRequest) -> PayoutResult:
        env = self._require_environment()
        if not request.approved_by:
            raise PayoutRefused(
                "a live NEAR payout requires explicit owner approval for this payout"
            )
        atomic = self._atomic_for(request)
        budget_atomic = int(env["budget_atomic"])
        self._check_budget(atomic, budget_atomic)
        recipient = self._check_destination(request.destination)
        client = self._client_or_create()
        self._check_policy(client, env["agent_id"], recipient)

        flow = Phase2Flow(client=client, live=True, confirm_spend=True, sleep=self._sleep)
        try:
            outcome = flow.confidential_transfer(
                agent_id=env["agent_id"],
                grant_token=env["grant_token"],
                asset_id=env["asset_id"],
                amount=str(atomic),
                recipient=recipient,
                idempotency_key=request.idempotency_key,
                reference=f"hc-{request.submission_id}"[:64],
                timeout_s=config.near_payout_poll_timeout_s(),
            )
        except NearPhaseError as exc:
            raise PayoutError(f"NEAR payout failed: {exc}") from None
        except AgentApiError as exc:
            raise PayoutError(f"NEAR payout failed: {exc.code}") from None
        except ValueError as exc:
            raise PayoutRefused(str(exc)) from None

        receipt = outcome.get("receipt")
        raw_receipt: dict[str, Any] = {
            "correlation_id": outcome["correlation_id"],
            "status": outcome["status"],
            "asset": env["asset_id"],
            "amount_atomic": str(atomic),
            "recipient": recipient,
            "reference": f"hc-{request.submission_id}"[:64],
        }
        if isinstance(receipt, dict):
            raw_receipt["receipt"] = receipt
            details = receipt.get("details")
            if isinstance(details, dict) and details.get("settled_at"):
                raw_receipt["settled_at"] = details["settled_at"]
            if isinstance(details, dict) and details.get("intent_hash"):
                raw_receipt["intent_hash"] = details["intent_hash"]
        return PayoutResult(
            provider_ref=outcome["correlation_id"],
            raw_receipt=raw_receipt,
        )


def pay(verdict: dict, *, finder_account: str) -> dict:
    """Legacy stub kept explicit: use NearAdapter.send for live payouts."""
    raise NotImplementedError("use NearAdapter.send for NEAR payouts")
