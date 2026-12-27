# app/payouts — pay the finder after a CONFIRMED verdict

- `base.py` — rail-agnostic `PayoutRequest`, `PayoutResult`, `PayoutAdapter` and errors.
- `service.py` — eligibility (CONFIRMED, funded bounty), idempotency (one payout per
  submission), receipt persistence, retry on failure with the same key, audit events.
- `mock.py` — **local/dev clearly labelled mock rail.** Receipts say
  `MOCK PAYOUT — NO REAL FUNDS` and `is_real_money: false`; no network, no money.
  It is selected only through the factory and refused when `APP_ENV=production`.
- `near.py` — the future product rail (NEAR Confidential Intents). It conforms to the
  adapter interface but is not configured in this build; Gate 2's mainnet proof was
  recorded on 26 Dec 2026 (`docs/evidence/phase2/summary.json`) and the live app rail
  stays owner-gated.

Swapping to live NEAR (including USDC/USDT on BSC) is an adapter/config change:
`PAYOUT_RAIL=near` plus the live implementation, without changing flow or schema.
