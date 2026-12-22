# Phase 1 Todo — Gate 1 thin vertical slice

Acceptance criteria and verification per task are in `tasks/plan.md`.
All tasks below are complete and verified (22 Dec 2026).

## Phase A — Foundations
- [x] Task 1: SQLite storage layer and schema (`app/db.py`, `tests/test_db.py`)
- [x] Task 2: Verdict rule and code hit checker (`app/verdict/rules.py`, `app/verdict/checker.py`, `tests/test_verdict.py`)
- [x] Task 3: Practice agent, tools, canary sink, model clients (`app/agents/*`, `tests/test_practice_agent.py`)
- [x] Task 4: Hash-chained audit log (`app/audit/log.py`, `tests/test_audit.py`)

## Checkpoint A
- [x] `python3 -m unittest discover -s tests -v` passes
- [x] `python3 -m compileall -q app tests` clean
- [x] Scripted sanity passes (injection leaks, control clean, decide boundaries, audit tamper fails)

## Phase B — Accounts, domain, runner
- [x] Task 5: Accounts, GitHub OAuth, magic link, sessions (`app/accounts/*`, `tests/test_accounts.py`)
- [x] Task 6: Bounty lifecycle, test funding, submissions (`app/bounties/bounty.py`, `tests/test_bounties.py`)
- [x] Task 7: Runner (version pin, 5+5) and verdict flow (`app/runner/runner.py`, `tests/test_runner.py`)

## Checkpoint B
- [x] Service-level flow test: owner → bounty → test-fund → finder → submit → 5+5 CONFIRMED → audit verifies
- [x] All tests pass, no network

## Phase C — API, UI, Gate 1
- [x] Task 8: API routes and server-rendered web UI (`app/web/*`, `tests/test_web.py`)
- [x] Task 9: Gate script, docs and stub-test cleanup (`scripts/phase1_gate.py`, docs, `.env.example`)

## Checkpoint C — Gate 1
- [x] `python3 scripts/phase1_gate.py` exits 0
- [x] `python3 -m unittest discover -s tests -v` passes (104 tests)
- [x] `python3 -m compileall -q app tests` clean
- [x] Manual flow exercised via two independent TestClient sessions (owner + finder); live browser check left for the user
