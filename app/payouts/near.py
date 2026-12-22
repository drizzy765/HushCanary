"""NEAR Confidential Intents payout adapter — the product rail. STUB.

On a CONFIRMED, non-duplicate verdict the funded bounty makes a real
confidential transfer to the finder's NEAR Intents account under the owner-signed
policy (cap, allowed actions), then stores the receipt for the finder. One
payout per submission; retries reuse the same idempotency key.

NOT BUILT. The Agent API is an experimental, mainnet-only beta that uses real
money (docs/PRIVACY.md; docs/RESEARCH.md section 2). Visibility caveat: deposits
and withdrawals on public chains stay public.
"""

RAIL = "NEAR_CONFIDENTIAL"


def pay(verdict: dict, *, finder_account: str) -> dict:
    """Confidential transfer on NEAR Intents. STUB."""
    raise NotImplementedError("skeleton: NEAR payout not built yet (docs/ROADMAP.md Step 2)")
