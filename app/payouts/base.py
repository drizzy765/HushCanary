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


@dataclass(frozen=True)
class PayoutRequest:
    submission_id: str
    verdict_id: str
    amount: str
    asset: str
    destination: str | None
    idempotency_key: str


@dataclass(frozen=True)
class PayoutResult:
    provider_ref: str
    raw_receipt: dict[str, Any]


class PayoutAdapter(Protocol):
    rail: str
    is_real_money: bool
    label: str

    def send(self, request: PayoutRequest) -> PayoutResult: ...
