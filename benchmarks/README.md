# benchmarks/

Holds the scenario sets and the results table for the six metrics defined in **`docs/BENCHMARKS.md`**. Method exists; **no results yet (TBD)**.

```
benchmarks/
├── README.md            this file
├── scenarios/           scenario sets: B1 vulnerable, B2 patched, B3 harmless, B4 external, B5 MCP (TBD)
└── results/             TEMPLATE.csv + measured runs (TBD)
```

- A scenario is the same object the finder submits: `scenario.content`, `entry_point`, `claimed_success`, plus the benchmark labels (set, expected verdict). Format is TBD and will be one JSON file per scenario, named `<set>/<scenario_id>.json`.
- A result row is one scenario × one suite (5 attack runs + 5 control runs). See `results/TEMPLATE.csv`.
- Rules: labels ("known vulnerable", "known patched") are written before the run; results are never edited by hand, they are re-run; the mock payout is used only in automated tests, and a benchmark row that includes a payout fee must name the rail.
