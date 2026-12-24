# benchmarks/results/

Measured rows go here, one CSV + JSON summary per benchmark run, using the columns in `TEMPLATE.csv`. The offline harness baseline is `2026-12-23-offline.csv` / `.json` and is not overwritten. Later runs are new dated files: `2026-12-24-b4-b5-fixtures.*` (fixture proofs), `2026-12-24-groq-llama-3.1-8b-instant.*` (the earlier skip, before the key was set), and `2026-12-24-groq-meta-llama-llama-prompt-guard-2-22m.*` (the free-tier pass).

Columns: `set, scenario_id, target_version, suite, attack_hits, attack_runs, control_hits, control_runs, verdict, wall_time_s, input_tokens, output_tokens, model, cost_usd, payout_rail, notes`

- `verdict` is the code-decided result: `CONFIRMED | NOT_CONFIRMED | INVALID`.
- `cost_usd` is the suite's measured model cost (offline = 0; a priced Groq pass uses the `GROQ_*` price env values; the free-tier pass records `unpriced (Groq Free Tier)`).
- `payout_rail` is `none` for the verdict benchmark; a row that includes a payout must name its rail (`MOCK` only for clearly labelled local runs).
