# app/runner — run the attack, write the logs

Pins the target version by hash (variant included), runs the scenario **5 times**
as an attack and **5 times** as a harmless control with a fresh agent and canary
sink per run, and records tool calls, blocked calls, output, timing, tokens and
cost. The runner never decides the verdict.

`retest.py` executes the same attack 5+5 against the built-in patched practice
build and records `BLOCKED`, `STILL_OPEN` or `INVALID`. Practice-agent isolation
is in-process with no real side effects; OS-level sandboxing for external/MCP
targets is not built (docs/PRD.md §9 Q6).
