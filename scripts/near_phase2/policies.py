"""Policy builders for the Phase 2 proof agents."""
from __future__ import annotations

from scripts.near_phase2.client import validate_amount_atomic

NO_BUDGET = {"daily_usd": None, "weekly_usd": None, "monthly_usd": None}


def recipient_agent_policy(asset: str, per_tx_cap: str) -> dict:
    """Recipient agent B: receives only; no transfer destinations permitted."""
    validate_amount_atomic(per_tx_cap)
    return {
        "frozen": False,
        "actions": ["transfer"],
        "confidential": True,
        "owner_approval": False,
        "assets": [asset],
        "limits": {"per_transaction": {asset: per_tx_cap}},
        "max_actions_per_hour": 1,
        "destinations": {"mode": "only", "list": []},
        "budget": NO_BUDGET,
        "timelock_ms": 0,
    }


def transfer_agent_policy(asset: str, per_tx_cap: str, recipient_account: str) -> dict:
    """Funded agent A: one asset, one destination (agent B wallet), confidential transfer only."""
    validate_amount_atomic(per_tx_cap)
    if not recipient_account:
        raise ValueError("recipient_account is required")
    return {
        "frozen": False,
        "actions": ["transfer"],
        "confidential": True,
        "owner_approval": False,
        "assets": [asset],
        "limits": {"per_transaction": {asset: per_tx_cap}},
        "max_actions_per_hour": 1,
        "destinations": {
            "mode": "only",
            "list": [
                {
                    "action": "transfer",
                    "address": recipient_account,
                    "confidential": True,
                }
            ],
        },
        "budget": NO_BUDGET,
        "timelock_ms": 0,
    }


def parse_max_atomic(value: str | None) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        parsed = int(str(value).strip())
    except ValueError:
        raise ValueError("NEAR_PHASE2_MAX_ATOMIC must be an integer") from None
    if parsed <= 0:
        raise ValueError("NEAR_PHASE2_MAX_ATOMIC must be greater than zero")
    return parsed


def assert_within_cap(amount_atomic: str, max_atomic: int | None, *, required: bool = False) -> None:
    """Refuse an amount above the hard cap; require a cap for live spend calls."""
    validate_amount_atomic(amount_atomic)
    if max_atomic is None:
        if required:
            raise ValueError("NEAR_PHASE2_MAX_ATOMIC is required before any real spend")
        return
    if int(amount_atomic) > max_atomic:
        raise ValueError(
            f"amount {amount_atomic} exceeds the hard cap NEAR_PHASE2_MAX_ATOMIC={max_atomic}"
        )
