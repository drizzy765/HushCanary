"""NEAR Confidential Intents payout adapter — live rail, not configured yet.

Gate 2 proof was recorded on 26 Dec 2026 (see docs/evidence/phase2/summary.json).
This adapter conforms to the payout interface so a later swap only needs this file
and PAYOUT_RAIL=near; it never moves money now.
"""
from __future__ import annotations

from app.payouts.base import PayoutRequest, PayoutResult, PayoutUnavailable

RAIL = "NEAR_CONFIDENTIAL"
LABEL = "NEAR CONFIDENTIAL"


class NearAdapter:
    rail = RAIL
    is_real_money = True
    label = LABEL

    def send(self, request: PayoutRequest) -> PayoutResult:
        raise PayoutUnavailable(
            "NEAR payout rail is not configured in this build; use PAYOUT_RAIL=mock locally"
        )


def pay(verdict: dict, *, finder_account: str) -> dict:
    """Legacy stub kept explicit: live NEAR is not built in this phase."""
    raise NotImplementedError("skeleton: NEAR payout not built yet (Gate 2 deferred)")
