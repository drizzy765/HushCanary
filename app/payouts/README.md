# app/payouts — pay the finder after a CONFIRMED verdict

- `base.py` — rail-agnostic `PayoutRequest`, `PayoutResult`, `PayoutAdapter` and errors.
- `service.py` — eligibility (CONFIRMED, funded bounty), idempotency (one payout per
  submission), receipt persistence, retry on failure with the same key, audit events.
- `mock.py` — **local/dev clearly labelled mock rail.** Receipts say
  `MOCK PAYOUT — NO REAL FUNDS` and `is_real_money: false`; no network, no money.
  It is selected only through the factory and refused when `APP_ENV=production`.
- `near.py` — the live NEAR Confidential Intents rail. **Off by default.** It is
  selected only with `PAYOUT_RAIL=near`, refuses to start when `APP_ENV=demo`, and
  never runs for the public `/judge` or MCP paths (they use `get_judge_adapter()`,
  always the labelled MOCK rail). Each payout needs explicit owner approval, is
  capped at 1 USDC, must fit the total budget, and must already be on the
  owner-signed agent policy destination list. It reuses `Phase2Flow.confidential_transfer`
  from `scripts/near_phase2/flow.py` and reconciles timeouts by looking up the
  operation admitted by the existing idempotency key instead of sending again.
  It is tested against mocked HTTP only; no end-to-end app payout has been run.

Recipients: per the NEAR Intents Agent API docs (read 30 Dec 2026),
`destinations.mode="only"` holds a list of up to 256 entries and one policy is
shared by every grant, so one funded agent can pay many recipients the owner has
added with a signed `policy_update`. This adapter only pays listed destinations.
