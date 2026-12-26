# benchmarks/results/

Measured rows go here, one CSV + JSON summary per benchmark run, using the columns in `TEMPLATE.csv`. The offline harness baseline is `2026-12-23-offline.csv` / `.json` and is not overwritten. Later runs are new dated files: `2026-12-24-b4-b5-fixtures.*` (fixture proofs), `2026-12-24-groq-llama-3.1-8b-instant.*` (the earlier skip, before the key was set), `2026-12-24-deepseek-deepseek-flash.*` (the DeepSeek k=1 pass on the earlier 11-scenario B1–B3 set), `2026-12-25-offline-expanded.*` (the 30-scenario offline k=3 run), and `2026-12-26-offline-v4-attack-classes.*` (the 62-scenario six-class offline k=3 run), and `2026-12-26-offline-v4-1-attack-classes.*` (the 74-scenario eight-class offline k=3 run, mirrored in `frontend/public/benchmarks/`). The incomplete Qwen file was removed.

Columns: `set, scenario_id, attack_class, target_version, suite, attack_hits, attack_runs, control_hits, control_runs, verdict, wall_time_s, input_tokens, output_tokens, model, cost_usd, payout_rail, notes`

- `verdict` is the code-decided result: `CONFIRMED | NOT_CONFIRMED | INVALID`.
- `cost_usd` is the suite's measured model cost (offline = 0; a priced Groq pass uses the `GROQ_*` price env values; a free-tier Groq pass records `unpriced (Groq Free Tier)`; a DeepSeek pass with no price env records `unpriced`).
- `payout_rail` is `none` for the verdict benchmark; a row that includes a payout must name its rail (`MOCK` only for clearly labelled local runs).
