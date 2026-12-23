# Local end-to-end proof with mock payout — implementation plan

**Goal:** One public, no-login judge action runs a submitted attack through 5+5 isolated runs, a code verdict, a clearly labelled mock payout receipt, and a patched-agent retest proving the attack is blocked — with benchmark metrics recorded from real runs.

**Scope constraints:** No live NEAR, no money movement, no key files touched. Mock rail is local/dev only and fails closed outside development. Duplicate checks and external/MCP targets stay out of scope. Practice-agent isolation stays in-process with a fresh agent and canary sink per run. Tests use the offline deterministic model; Groq is optional and never called by tests.

**Tasks:**
1. Payout contract/service, mock adapter, near stub alignment, schema additions and migration.
2. Patched practice build + retest runner + timing/token/cost capture.
3. Flow orchestration, automatic payout on CONFIRMED, executed retest, updated signed-in UI/API.
4. Public `/judge` flow with editable attack, single action, result page, rate/payload limits.
5. Benchmark metrics, scenario sets, runner script, measured baseline.
6. Docs updated to match local mock policy and measured results; full test suite + real local smoke test.
