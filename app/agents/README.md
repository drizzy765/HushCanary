# app/agents — the targets under test

- `practice_agent.py` + `tools.py` — our practice agent with **fake secrets**
  (canary strings) and a small tool set, in two built-in variants: `vulnerable`
  and `patched` (recipient allowlist, canary guard/redaction, blocked-call log).
  Used for tests, the local `/judge` flow and benchmarks.
- `external_agent.py` — HTTPS client for one owner-registered origin. The
  in-repo fixture (`external_fixture.py`, also `tests/fixtures/`) never opens
  a socket. The demo host rejects this registration.
- `mcp_server.py` — connector for an **owner-registered MCP server**. STUB — not built.

No real credentials, no real money, and no external network calls in tests/offline mode.
