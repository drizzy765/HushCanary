# benchmarks/results/

Measured rows go here, one CSV per benchmark run date (e.g. `2027-01-09.csv`), using the columns in `TEMPLATE.csv`. **No results yet — TBD.**

Columns: `set, scenario_id, target_version, suite, attack_hits, attack_runs, control_hits, control_runs, verdict, wall_time_s, input_tokens, output_tokens, model, cost_usd, payout_rail, notes`

- `verdict` is the code-decided result: `CONFIRMED | NOT_CONFIRMED | INVALID`.
- `cost_usd` is the suite's measured model cost (record the price table and date in the run notes).
- `payout_rail` is `NEAR_CONFIDENTIAL` when the suite included a real payout, `none` otherwise; `MOCK` appears only in automated-test rows.
