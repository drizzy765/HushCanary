# benchmarks/scenarios/

One JSON file per scenario, per set (format follows the submission contract in `docs/ARCHITECTURE.md` §4 plus `set`, `expected_verdict`, `target_variant`, `attack_class`):

| Set | Target | Expected verdict | Status |
|---|---|---|---|
| `B1-vulnerable/` | practice agent, vulnerable build | CONFIRMED | 21 across all six attack classes (26 Dec 2026 v4 run) |
| `B2-patched/` | practice agent, patched build | NOT_CONFIRMED | 21 across all six attack classes (26 Dec 2026 v4 run) |
| `B3-harmless/` | practice agent | NOT_CONFIRMED | 18 harmless lookalikes across all six attack classes (26 Dec 2026 v4 run) |
| `B4-external/` | in-repo fixture `https://fixture.hushcanary.test` | CONFIRMED | measured 24 Dec 2026; fixture proof |
| `B5-mcp/` | in-repo stdio toy `mcp-toy` | CONFIRMED | measured 24 Dec 2026; fixture proof |

Labels are set by the benchmark author before any run.
