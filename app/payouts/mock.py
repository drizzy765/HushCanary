"""MOCK payout adapter — the only payout in v1. STUB.

Writes a fake payout record and a receipt that is unmistakably labelled MOCK.
No chain, no funds, no key. Every surface that shows this record must also show
"MOCK PAYMENT - NO REAL FUNDS" (docs/DEMO.md, docs/JUDGING.md).
"""

RAIL = "MOCK"
LABEL = "MOCK PAYMENT - NO REAL FUNDS"


def pay(verdict: dict) -> dict:
    """Return a MOCK PayoutReceipt for a CONFIRMED verdict. Not built."""
    raise NotImplementedError("v1 skeleton: mock payout not built yet (docs/ROADMAP.md week 2)")
