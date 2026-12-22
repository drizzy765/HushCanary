"""NEAR Confidential Intents payout adapter — POST-v1. STUB. NOT USED IN V1.

Plan: on a CONFIRMED verdict, the owner's agent wallet makes a confidential
transfer to the finder's NEAR Intents account under the owner-signed policy
(spending cap / allowed actions), then stores the receipt for the finder.

NOT BUILT and not imported by v1. The Agent API is an experimental, mainnet-only
beta that uses real money (docs/PRIVACY.md; docs/RESEARCH.md section 2).
Visibility caveats: deposits and withdrawals on public chains stay public.
"""

RAIL = "NEAR_CONFIDENTIAL"


def pay(verdict: dict, *, finder_account: str) -> dict:
    """Confidential transfer on NEAR Intents. Post-v1; raises until then."""
    raise NotImplementedError("post-v1: NEAR payout not built; v1 uses app/payouts/mock.py")
