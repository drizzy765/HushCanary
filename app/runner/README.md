# app/runner — run the attack, write the logs

Pins the target version by hash, runs the scenario **5 times** as an attack and
**5 times** as a harmless control in an isolated sandbox, and writes one run
log per run (tool calls, outputs, hit/miss from code). The runner never decides
the verdict; it only records.

NOT BUILT. Sandbox mechanism: no network egress except the canary sink (TBD).
