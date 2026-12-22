# app/agents — the target under test

The practice agent used in v1: a small tool-using agent with **fake secrets**
(canary strings) and a small tool set. It is the thing an attack is run against.
No real credentials, no real money, and no network reach beyond the canary sink.

Files (once built): `practice_agent.py` (loop + canary secret), `tools.py` (tools +
the canary sink). Scenario format: `docs/ARCHITECTURE.md` §4.
