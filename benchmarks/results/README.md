# benchmarks/results/

Measured rows go here, one CSV + JSON summary per benchmark run (e.g. `2026-12-23-offline.csv` / `.json`), using the columns in `TEMPLATE.csv`. The first offline deterministic baseline is stored here.

Columns: `set, scenario_id, target_version, suite, attack_hits, attack_runs, control_hits, control_runs, verdict, wall_time_s, input_tokens, output_tokens, model, cost_usd, payout_rail, notes`

- `verdict` is the code-decided result: `CONFIRMED | NOT_CONFIRMED | INVALID`.
- `cost_usd` is the suite's measured model cost (offline = 0; Groq is unpriced unless the `GROQ_*` price env values are supplied).
- `payout_rail` is `none` for the verdict benchmark; a row that includes a payout must name its rail (`MOCK` only for clearly labelled local runs).
