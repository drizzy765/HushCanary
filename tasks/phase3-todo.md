# Phase 3 Todo — Duplicate checks

Acceptance criteria and verification per task are in `tasks/phase3-plan.md`.
Gate 2 (`tasks/phase2-todo.md`) stays deferred. Do not overwrite that list.

Baseline: working tree on `phase-2-gate-2`, including the uncommitted local
end-to-end slice. No key files.

## Phase A — Hash and matcher
- [x] Task 1: Normalised hash stored on submit (`app/bounties/bounty.py`, `app/db.py`)
- [x] Task 2: `duplicate_decisions` and `classify()` (`app/bounties/duplicates.py`)

## Checkpoint A
- [x] `python -m unittest tests.test_duplicates tests.test_bounties tests.test_db -v` passes
- [x] `python -m compileall -q app tests` clean
- [x] Tasks 1–2 verified, then the runner was wired under the approved plan
- [x] Review with the user before wiring the runner

## Phase B — Stop the second payout
- [x] Task 3: Short-circuit `run_submission` before the 5+5 suite; `/judge` stays exempt
- [x] Task 4: `pay_submission` pays only the earliest CONFIRMED match, decided before send

## Checkpoint B
- [x] Focused runner, flow, payout, and judge tests pass
- [x] First finder paid once; second identical submission does not run and does not pay
- [x] Two judge runs of the default attack still both produce a labelled mock payout
- [x] Review with the user before routes and pages

## Phase C — API, page, docs
- [x] Task 5: Authenticated `GET /api/submissions/{id}/duplicate` replaces HTTP 501
- [x] Task 6: Finder submission page shows DUPLICATE and hides the run button
- [x] Task 7: README, TESTING, ARCHITECTURE, PRD Q5, JUDGING match the shipped rule

## Checkpoint C — Phase 3
- [x] `python -m compileall -q app tests` clean
- [x] `python -m unittest discover -s tests -v`: duplicate-check tests and the rest of the product suite pass. Two pre-existing Phase 2 failures remain on Windows (`test_state_path_guard`, `test_full_mocked_live_flow`: file mode is 0o666, the test expects 0o600).
- [x] `/judge` default attack still runs twice
- [ ] Review with the user before external targets, escrow, or Gate 2
