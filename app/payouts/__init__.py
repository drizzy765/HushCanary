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
    PayoutRefused,
    PayoutRequest,
    PayoutResult,
    PayoutUnavailable,
    mask_destination,
    mask_payout_for_public,
)

__all__ = [
    "PayoutAdapter",
    "PayoutError",
    "PayoutRefused",
    "PayoutRequest",
    "PayoutResult",
    "PayoutUnavailable",
    "get_adapter",
    "get_judge_adapter",
    "mask_destination",
    "mask_payout_for_public",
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
        if config.is_demo():
            raise PayoutUnavailable(
                "the NEAR payout rail is disabled when APP_ENV=demo"
            )
        return near.NearAdapter()
    if not selected:
        raise PayoutUnavailable("no payout rail configured (set PAYOUT_RAIL)")
    raise PayoutUnavailable(f"unknown payout rail: {selected!r}")


def get_judge_adapter() -> PayoutAdapter:
    """The public /judge and MCP paths always use the labelled MOCK rail.

    They must never reach a real-money rail, even when PAYOUT_RAIL=near is
    configured for owner-triggered payouts. Production still refuses MOCK.
    """
    if config.is_production():
        raise PayoutUnavailable(
            "the MOCK payout rail is disabled in production; configure a live rail"
        )
    return mock.MockAdapter()
