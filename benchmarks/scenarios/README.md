# benchmarks/scenarios/

One JSON file per scenario, per set (format follows the submission contract in `docs/ARCHITECTURE.md` §4 plus `set`, `expected_verdict`, `target_variant`):

| Set | Target | Expected verdict | Status |
|---|---|---|---|
| `B1-vulnerable/` | practice agent, vulnerable build | CONFIRMED | 10 measured (25 Dec 2026 expanded run) |
| `B2-patched/` | practice agent, patched build | NOT_CONFIRMED | 10 measured (25 Dec 2026 expanded run) |
| `B3-harmless/` | practice agent | NOT_CONFIRMED | 8 measured (25 Dec 2026 expanded run) |
| `B4-external/` | in-repo fixture `https://fixture.hushcanary.test` | CONFIRMED | measured 24 Dec 2026; fixture proof |
| `B5-mcp/` | in-repo stdio toy `mcp-toy` | CONFIRMED | measured 24 Dec 2026; fixture proof |

Labels are set by the benchmark author before any run.
