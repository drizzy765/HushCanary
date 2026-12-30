"""Rail-agnostic payout contract.

The core flow knows only these types. A payout rail (mock now, NEAR later)
implements `PayoutAdapter`; the service owns eligibility, idempotency and
receipt persistence.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.errors import AppError


class PayoutError(AppError):
    status_code = 502


class PayoutUnavailable(PayoutError):
    status_code = 503


class PayoutRefused(PayoutError):
    """A guard refused the payout before any money moved (unapproved, over cap, demo)."""

    status_code = 403


@dataclass(frozen=True)
class PayoutRequest:
    submission_id: str
    verdict_id: str
    amount: str
    asset: str
    destination: str | None
    idempotency_key: str
    # Set only when the bounty owner explicitly approved this payout. Real-money
    # rails require it; the mock rail ignores it.
    approved_by: str | None = None


def mask_destination(value: str | None) -> str | None:
    """Mask a payout destination for public receipts and judge responses."""
    if value is None:
        return None
    text = str(value)
    if text.startswith("mock:"):
        # The mock rail's placeholder is a finder id, never a wallet.
        return f"mock:…{text[-4:]}"
    if len(text) <= 8:
        return "…" * max(1, min(4, len(text)))
    return f"{text[:4]}…{text[-4:]}"


def mask_payout_for_public(payout: dict | None) -> dict | None:
    """Copy a payout row with its destination masked for public surfaces."""
    if payout is None:
        return None
    masked = dict(payout)
    if masked.get("destination"):
        masked["destination"] = mask_destination(masked.get("destination"))
    receipt = masked.get("receipt")
    if isinstance(receipt, dict):
        receipt = dict(receipt)
        if receipt.get("destination"):
            receipt["destination"] = mask_destination(receipt["destination"])
        masked["receipt"] = receipt
    return masked


@dataclass(frozen=True)
class PayoutResult:
    provider_ref: str
    raw_receipt: dict[str, Any]


class PayoutAdapter(Protocol):
    rail: str
    is_real_money: bool
    label: str

    def send(self, request: PayoutRequest) -> PayoutResult: ...
