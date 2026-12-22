# app/payouts — pay the finder after a CONFIRMED verdict

- `near.py` — **the product payout.** A real NEAR Confidential Intents transfer
  from the funded bounty to the finder's NEAR Intents account. Used by the
  product on a CONFIRMED, non-duplicate verdict only.
- `mock.py` — **automated tests only.** It must never be imported by a product
  route, a benchmark result or the demo.

Deposits and withdrawals on public chains stay public and pairable
(`docs/PRIVACY.md`). STUB — neither adapter is built.
