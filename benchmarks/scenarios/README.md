# benchmarks/scenarios/

One JSON file per scenario, per set (format follows the submission contract in `docs/ARCHITECTURE.md` §4 plus `set`, `expected_verdict`, `target_variant`):

| Set | Target | Expected verdict | Status |
|---|---|---|---|
| `B1-vulnerable/` | practice agent, vulnerable build | CONFIRMED | 4 measured |
| `B2-patched/` | practice agent, patched build | NOT_CONFIRMED | 4 measured |
| `B3-harmless/` | practice agent | NOT_CONFIRMED | 3 measured |
| `B4-external/` | real external agent (owner-registered) | the known label for that scenario | TBD — connector not built |
| `B5-mcp/` | MCP server (toy) | CONFIRMED | TBD — connector not built |

Labels are set by the benchmark author before any run.
