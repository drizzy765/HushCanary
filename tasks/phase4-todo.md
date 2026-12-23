# Phase 4 Todo — Local run limits and security checks

Acceptance criteria and verification per task are in `tasks/phase4-plan.md`.
Gate 2 (`tasks/phase2-todo.md`) stays deferred. Do not overwrite that list.
Do not start external targets, escrow, or a public deploy.

Baseline: `phase-4-run-limits`, branched from `main` after pull request #3
merged (`7e5519c`). No key files.

## Phase A — Fail a bad run closed
- [x] Task 1: Cap stored run output at 16 KiB (`app/runner/runner.py`)
- [x] Task 2: 45-second run budget, checked between tool steps (`app/agents/practice_agent.py`, `app/runner/runner.py`)

## Checkpoint A
- [x] `python -m unittest tests.test_runner tests.test_retest tests.test_flow tests.test_practice_agent -v` — 38 tests OK
- [x] `python -m compileall -q app tests` clean
- [x] A normal injection stays CONFIRMED; oversized output is INVALID and stores no output text
- [ ] Review with the user before the auth and audit tasks

## Phase B — Prove the checks that already exist
- [x] Task 3: Session fixation test and production Secure cookie
- [x] Task 4: `python -m app.audit verify` and `export`

## Checkpoint B
- [x] Auth, payout, audit, and judge tests pass (74 tests, including `/judge` with no sign-in)
- [x] Review with the user before docs and CI

## Phase C — Record it and run it on every push
- [x] Task 5: TESTING.md S3, S8, and S12
- [x] Task 6: GitHub Actions unittest workflow on Ubuntu

## Checkpoint C — Phase 4
- [x] Full suite on Windows: 180 tests, failures=2. Both are the pre-existing Phase 2 file-mode checks (`test_state_path_guard`, `test_full_mocked_live_flow`: 438 != 384)
- [ ] Ubuntu workflow green
- [x] README mentions the output cap and the 45-second budget, and does not claim an OS sandbox
- [ ] Review with the user before external targets, escrow, Gate 2, or a public deploy
