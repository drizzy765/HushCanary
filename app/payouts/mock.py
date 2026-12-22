"""MOCK payout adapter — automated tests only. STUB.

Produces a fake payout record and a receipt labelled MOCK so automated tests
can exercise payout logic without moving money. It must never be imported by a
product route, a benchmark result or the demo (docs/PRD.md section 7).
"""

RAIL = "MOCK"
LABEL = "MOCK PAYMENT - NO REAL FUNDS - TESTS ONLY"


def pay(verdict: dict) -> dict:
    """Return a MOCK PayoutReceipt for a CONFIRMED verdict. STUB."""
    raise NotImplementedError("skeleton: mock payout not built yet (docs/ROADMAP.md Step 3)")
