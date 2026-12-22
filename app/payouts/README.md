# app/payouts — pay the finder after CONFIRMED (MOCK in v1)

Two adapters behind one interface:

- `mock.py` — **the only one used in v1.** Records a fake payout and a receipt
  marked `MOCK` / "MOCK PAYMENT - NO REAL FUNDS". Nothing touches a chain.
- `near.py` — post-v1. A confidential transfer from the owner's NEAR Intents
  agent wallet to the finder's NEAR Intents account, on a `CONFIRMED` verdict.
  Not imported by v1. Deposits and withdrawals on NEAR stay public and pairable
  (`docs/PRIVACY.md`).
