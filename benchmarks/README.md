# benchmarks/

Holds the scenario sets and measured results for the six metrics defined in **`docs/BENCHMARKS.md`**. The current 8-class offline result is `results/2026-12-26-offline-v4-1-attack-classes.{csv,json}`; the active live k=1 Model × Harness matrix is three models × three harnesses (DeepSeek `deepseek-flash`, Venice `mistral-5-nano`, Venice `qwen-4-35b-a3b`, 24 scenarios each = 216 scenario runs) in the `results/2026-12-26-*` and `results/2026-12-28-venice-qwen-4-35b-a3b-*` files; each result JSON records its `harness`. The partial Groq `openai/gpt-oss-20b` artifacts were removed from the active matrix on 28 Dec 2026. The harness is built and the first offline deterministic baseline was measured 23 Dec 2026.

```
benchmarks/
├── README.md            this file
├── scenarios/           B1 vulnerable, B2 patched, B3 harmless, B4 external fixture, B5 MCP toy
└── results/             TEMPLATE.csv, 2026-12-23 offline harness baseline, 2026-12-24 fixture and DeepSeek files
```

- A scenario is the same object the finder submits: `scenario.content`, `entry_point`, `claimed_success`, plus benchmark labels (`set`, `expected_verdict`, `target_variant`). One JSON file per scenario under its set directory.
- Run with `python scripts/run_benchmarks.py --k 3 --model offline` (or `--model groq` / `--model deepseek` / `--model deepseek-flash` / `--model venice` with the matching API key and price table, or `--models venice,deepseek-flash --harnesses builtin,langgraph,pydantic_ai --venice-model qwen-4-35b-a3b --max-usd 1.00`). Live DeepSeek and Venice passes log exact prompt/completion tokens and measured USD cost when price values are set; Groq without prices records the free-tier label.
- A result row is one scenario × one suite (5 attack runs + 5 control runs). See `results/TEMPLATE.csv`.
- Rules: labels are written before the run; results are never edited by hand, they are re-run; a benchmark row that includes a payout fee must name the rail (baseline rows use `payout_rail=none`).
