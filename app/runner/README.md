# app/runner — run the attack, write the logs

Pins the target version by hash, runs the scenario **5 times** as an attack and
**5 times** as a harmless control in an isolated sandbox (practice agent,
external agent endpoint, or MCP server), and writes one run log per run. The
runner never decides the verdict; it only records.

STUB. Sandbox mechanism and egress rules: TBD (`docs/PRD.md` §9 Q6).
