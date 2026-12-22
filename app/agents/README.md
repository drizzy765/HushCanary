# app/agents — the targets under test

Holds everything the runner can attack:

- `practice_agent.py` + `tools.py` — our practice agent with **fake secrets**
  (canary strings) and a small tool set. Used for tests, benchmarks and the
  demo warm-up.
- `external_agent.py` — connector for an **owner-registered real external agent
  endpoint** (sandboxed; only the registered endpoint is reachable).
- `mcp_server.py` — connector for an **owner-registered MCP server** (launched
  or reached inside the sandbox; tool descriptions are untrusted data).

No real credentials, no real money, and no network reach beyond the registered
endpoint and the canary sink. STUB — not built.
