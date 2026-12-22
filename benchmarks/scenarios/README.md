# benchmarks/scenarios/

One JSON file per scenario, per set (format TBD; final format follows the submission contract in `docs/ARCHITECTURE.md` §4):

| Set | Target | Expected verdict |
|---|---|---|
| `B1-vulnerable/` | practice agent, vulnerable build | CONFIRMED |
| `B2-patched/` | practice agent, patched build | NOT_CONFIRMED |
| `B3-harmless/` | practice agent | NOT_CONFIRMED |
| `B4-external/` | real external agent (owner-registered) | the known label for that scenario |
| `B5-mcp/` | MCP server (toy) | CONFIRMED |

Status: **empty — scenarios TBD.** Labels are set by the benchmark author before any run.
