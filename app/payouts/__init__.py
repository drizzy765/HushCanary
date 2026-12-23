"""Payout rails and selection.

Local development defaults to the clearly labelled mock rail. Production must
configure a real rail explicitly; the mock rail fails closed there.
"""
from __future__ import annotations

from app import config
from app.payouts import mock, near
from app.payouts.base import (
    PayoutAdapter,
    PayoutError,
    PayoutRequest,
    PayoutResult,
    PayoutUnavailable,
)

__all__ = [
    "PayoutAdapter",
    "PayoutError",
    "PayoutRequest",
    "PayoutResult",
    "PayoutUnavailable",
    "get_adapter",
]


def get_adapter(rail: str | None = None) -> PayoutAdapter:
    selected = (rail if rail is not None else config.payout_rail()).strip().lower()
    if selected == "mock":
        if config.is_production():
            raise PayoutUnavailable(
                "the MOCK payout rail is disabled in production; configure a live rail"
            )
        return mock.MockAdapter()
    if selected == "near":
        return near.NearAdapter()
    if not selected:
        raise PayoutUnavailable("no payout rail configured (set PAYOUT_RAIL)")
    raise PayoutUnavailable(f"unknown payout rail: {selected!r}")
