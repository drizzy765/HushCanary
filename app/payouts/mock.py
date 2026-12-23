"""Clearly labelled MOCK payout adapter for local development and tests.

No money moves and no network is used. Every receipt is marked as mock so it
can never be mistaken for a real NEAR payout. The production guard lives in
the payout factory: this rail is refused when APP_ENV=production.
"""
from __future__ import annotations

import hashlib

from app import db
from app.payouts.base import PayoutRequest, PayoutResult

RAIL = "MOCK"
LABEL = "MOCK PAYOUT — NO REAL FUNDS"


class MockAdapter:
    rail = RAIL
    is_real_money = False
    label = LABEL

    def send(self, request: PayoutRequest) -> PayoutResult:
        digest = hashlib.sha256(
            f"{request.idempotency_key}|{request.amount}|{request.asset}".encode("utf-8")
        ).hexdigest()
        reference = f"mock_{digest[:20]}"
        return PayoutResult(
            provider_ref=reference,
            raw_receipt={
                "mock": True,
                "rail": RAIL,
                "label": LABEL,
                "reference": reference,
                "amount": request.amount,
                "asset": request.asset,
                "destination": request.destination,
                "settled": True,
                "settled_at": db.now_iso(),
                "note": "Simulated receipt for local development. No funds moved.",
            },
        )


def pay(request: PayoutRequest) -> PayoutResult:
    return MockAdapter().send(request)
