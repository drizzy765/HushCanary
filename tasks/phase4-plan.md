# Phase 4 Plan — Local run limits and the security checks we can prove

Date: 23 Dec 2026. Next build after duplicate checks.

On approval, save this as `tasks/phase4-plan.md` and the checklist as `tasks/phase4-todo.md`. Do not overwrite `tasks/plan.md` (Phase 1, done), `tasks/phase2-plan.md` / `tasks/phase2-todo.md` (Gate 2, still open, do not run), or `tasks/phase3-plan.md` / `tasks/phase3-todo.md` (done; the last box stays unchecked until you open a held door).

## Where things stand

Pull request #3 is open and mergeable: https://github.com/drizzy765/HushCanary/pull/3. It is the local practice-agent path (mock payout, `/judge`, executed patch retest, offline benchmarks, exact-then-normalised duplicate checks). It is not on `main`. Phase 2 offline NEAR proof tooling is already on `main` via pull request #2. Gate 2 live tasks 5–9 are still open and deferred.

Built and tested on the practice agent: accounts, test-funded bounties, private submissions, 5+5 runs, version pin, code verdict, duplicate stop, labelled mock receipt, patch retest, hash-chained audit, public `/judge`, offline benchmark numbers.

Still closed, on purpose, until you say otherwise:

- Gate 2 live transfer (`tasks/phase2-todo.md` tasks 5–9). No key files, no `.env`, no real funds.
- Escrow and real bounty funding (`PRD.md` Q2). Test funding stays `TEST_HELD`.
- External agent and MCP connectors, and any OS sandbox (`PRD.md` Q6). Both connectors still raise `NotImplementedError`.
- Public deploy. A public site on the mock rail is forbidden. Production already refuses mock.
- Paraphrase / embedding duplicate matching (`PRD.md` Q5).
- INVALID retry cap (`PRD.md` Q7) and customer interviews (`PRD.md` Q8).

## Overview

Make a bad practice-agent run fail closed, and record the security checks that are already true. A run whose output is over 16 KiB, or whose wall clock passes 45 seconds, becomes a harness error and the verdict is `INVALID`. It is not a hit and it is not paid. Sign-in keeps issuing a new session, and a production process sets `Secure` on the session cookie. `verify_chain` and export become a command. GitHub Actions runs the suite on Ubuntu.

This does not isolate an untrusted process. The practice agent stays in-process. One Groq HTTP call is still bounded by the existing 30-second client timeout, not by killing a thread.

Baseline: `main` after pull request #3 is merged. If you approve this plan before that merge, implement on `phase-2-gate-2` at `aeebdc8` and open the next pull request after #3 merges. Do not touch `scripts/near_phase2` live steps.

## Dependency graph

```
PR #3 on main
    │
    ├── output cap in run_suite (covers retest)
    │
    └── per-run deadline between tool steps
            │
            ├── session fixation test + production Secure cookie
            └── python -m app.audit verify | export
                    │
                    ├── TESTING.md S3 / S8 / S12
                    └── GitHub Actions on Ubuntu
```

## Architecture decisions

- **Over-cap output is INVALID, not truncated.** `run_suite` treats final output over `16 * 1024` bytes as a harness error: `hit` is false, `error` is set, stored output is empty. Truncating could hide the canary and turn a real leak into `NOT_CONFIRMED`. 16 KiB matches `MAX_SCENARIO_BYTES`. The canary email is far smaller. The same check applies to patch retest because it calls `run_suite`.
- **45-second run budget, checked between steps.** `MAX_RUN_SECONDS = 45` lives next to the runner. The practice agent checks a deadline between tool steps and raises before the next model call. The runner also marks the run a harness error if the attempt returns after the budget. No thread is killed. Groq keeps `httpx` timeout 30, so a stuck request fails first and is already a harness error. Offline runs are milliseconds; tests inject a deadline or a fake clock.
- **Existing tool-step limit stays.** `MAX_TOOL_STEPS = 6` already raises, and the runner already records that exception as a harness error. Do not change the number.
- **Scenario intake cap stays.** Submit already rejects content over 16 KiB in `validate_submission`. Add a test on the signed-in path if one is missing. Do not add a second limit.
- **Production cookies are Secure.** `session_cookie_secure()` is true when `APP_ENV=production`, and also when `SESSION_COOKIE_SECURE` is on. Local dev stays insecure so `http://127.0.0.1` still keeps the cookie. Login already calls `create_session`, which mints a new token. Do not reuse a cookie the browser sent. The new test plants a cookie, finishes magic-link sign-in, and shows the planted value is not a session.
- **Audit command prints the chain, not scenario text.** `python -m app.audit verify` exits 0 when `verify_chain` is true and 1 otherwise. `python -m app.audit export` writes the existing export rows (seq, time, actor, event, ref, hashes). Those rows are already ids and event names. No new column.
- **CI is Ubuntu only.** `.github/workflows/tests.yml` runs `python -m unittest discover -s tests` on push and pull request to `main`. No secrets and no network service. The two Windows file-mode failures (`0o666` vs `0o600`) stay as they are. They pass on Linux, where `chmod 0o600` sticks. Do not weaken that assertion to make Windows green.

## Task list

### Phase A — Fail a bad run closed

## Task 1: Cap stored run output

**Description:** After a practice-agent turn returns, `run_suite` rejects output over 16 KiB as a harness error. The suite verdict is `INVALID`. Patch retest uses the same path.

**Acceptance criteria:**
- [ ] Output of `16 * 1024 + 1` bytes sets `harness_error`, `hit` false, and stores no output text
- [ ] Output of exactly 16 KiB is scored as it is today
- [ ] A confirmed attack whose output is under the cap still pays on the mock rail

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_runner tests.test_retest tests.test_flow -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: none beyond the tests

**Dependencies:** Pull request #3 merged, or `aeebdc8` if you start early

**Files likely touched:**
- `app/runner/runner.py`
- `tests/test_runner.py`

**Estimated scope:** Small

## Task 2: Bound each run to 45 seconds

**Description:** The practice agent stops between tool steps when the run deadline has passed, and `run_suite` records that as a harness error. A single Groq call stays on its 30-second HTTP timeout.

**Acceptance criteria:**
- [ ] A turn that crosses the deadline raises before another model call, and the run is `INVALID`
- [ ] An offline confirmed attack finishes and is still `CONFIRMED`
- [ ] Tests do not sleep 45 seconds; they inject a deadline or a clock

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_runner tests.test_practice_agent -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: none beyond the tests

**Dependencies:** Task 1

**Files likely touched:**
- `app/agents/practice_agent.py`
- `app/runner/runner.py`
- `tests/test_runner.py`
- `tests/test_practice_agent.py`

**Estimated scope:** Medium

### Checkpoint: After Tasks 1–2
- [ ] Focused runner, practice-agent, retest, and flow tests pass
- [ ] `python -m compileall -q app tests` is clean
- [ ] A normal injection is still `CONFIRMED`; an oversized output is `INVALID` and unpaid
- [ ] Review with the user before the auth and audit tasks

### Phase B — Prove the checks that already exist

## Task 3: Session fixation test and production Secure cookie

**Description:** Lock the current sign-in behaviour with a test, and make `APP_ENV=production` set `Secure` on the session cookie without a second flag.

**Acceptance criteria:**
- [ ] A cookie planted before magic-link sign-in does not authenticate after sign-in
- [ ] The sign-in response sets a different session cookie with `HttpOnly` and `SameSite=Lax`
- [ ] With `APP_ENV=production`, that cookie is `Secure`; with the flag unset and env unset, it is not
- [ ] Payout tests that set `APP_ENV=production` still refuse the mock rail and do not need a browser cookie

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_web tests.test_accounts tests.test_payouts -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: none beyond the tests

**Dependencies:** None (can follow the checkpoint)

**Files likely touched:**
- `app/config.py`
- `tests/test_web.py`

**Estimated scope:** Small

## Task 4: Audit verify and export command

**Description:** `python -m app.audit verify` and `python -m app.audit export` call the functions that already exist. Export is the current columns only.

**Acceptance criteria:**
- [ ] `verify` exits 0 on a valid chain and 1 after one edited row
- [ ] `export` prints JSON rows and does not contain scenario text
- [ ] Unknown arguments exit non-zero and do not write

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_audit -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: run both commands against a temp database from the test

**Dependencies:** None (can follow Task 3)

**Files likely touched:**
- `app/audit/__main__.py`
- `tests/test_audit.py`

**Estimated scope:** Small

### Checkpoint: After Tasks 3–4
- [ ] Auth, payout, and audit tests pass
- [ ] `python -m compileall -q app tests` is clean
- [ ] Review with the user before docs and CI

### Phase C — Record it and run it on every push

## Task 5: Update the security-test rows

**Description:** `docs/TESTING.md` S3, S8, and S12 name the new tests and the limits. S1, S2, S4, and S5 stay TBD. They need the sandbox and the external target, which this phase does not build.

**Acceptance criteria:**
- [ ] S3 says the 16 KiB output cap and 45-second budget produce `INVALID`, and that OS egress denial is still TBD
- [ ] S8 says fixation and the production `Secure` cookie are tested
- [ ] S12 points at `tests/test_audit.py` and `python -m app.audit verify`
- [ ] The word TBD remains in the file, because `tests/test_skeleton.py` requires it

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_skeleton -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: read the three rows against the tests

**Dependencies:** Tasks 1–4

**Files likely touched:**
- `docs/TESTING.md`
- `docs/ARCHITECTURE.md` (one sentence on the run limits; sandbox still not built)

**Estimated scope:** Small

## Task 6: Run the suite on Ubuntu for every push

**Description:** Add a GitHub Actions workflow that runs the unittest suite on Python 3.13. No secrets, no services, no deploy.

**Acceptance criteria:**
- [ ] Workflow triggers on push and pull request to `main`
- [ ] The job is `python -m unittest discover -s tests`
- [ ] The workflow file contains no key, token, or `.env`
- [ ] The Windows `0o600` assertion is unchanged

**Verification:**
- [ ] Tests pass locally: `python -m unittest discover -s tests -v` (Windows still fails the two known file-mode tests; say so)
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check: after the pull request is open, the Ubuntu job is the green run

**Dependencies:** Tasks 1–4

**Files likely touched:**
- `.github/workflows/tests.yml`

**Estimated scope:** Small

### Checkpoint: Phase 4 complete
- [ ] `python -m compileall -q app tests` is clean
- [ ] Full suite:  the new tests pass. On Windows the two Phase 2 file-mode failures remain. On Ubuntu the workflow is green.
- [ ] README status glance mentions the output cap and the 45-second run budget in the existing limits row, without claiming an OS sandbox
- [ ] Review with the user before external targets, escrow, Gate 2, or a public deploy

## Risks and mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| A real leak larger than 16 KiB becomes `INVALID` and is not paid | Med | The cap matches the scenario cap. The canary is a short token. The error string names the cap. Do not truncate. |
| A slow offline test crosses 45 seconds | Low | Tests inject the deadline. The default budget is 45 seconds. |
| `Secure` cookies break local HTTP | Med | `Secure` turns on only for `APP_ENV=production` or the explicit flag. Local default stays off. |
| CI hides the Windows chmod failures | Low | CI is Ubuntu, where `0o600` holds. The assertion stays. The pull request says the Windows pair still fails. |
| This phase is mistaken for a sandbox | High | Docs keep S1, S2, S4, S5 as TBD. No process isolation claim. |

## Open questions

None that block this phase. The held doors stay held:

- Resume Gate 2 from `tasks/phase2-plan.md` only when you want a real transfer.
- Escrow (Q2), external/MCP (Q6), paraphrase matching (Q5), and INVALID retry (Q7) each need their own plan.

## Out of scope

- Live NEAR, key files, `.env`, deposits, grants.
- Escrow, bounty expiry, and owner cancel-while-running.
- External agent, MCP, OS sandbox, egress allowlists.
- Semantic duplicate matching.
- Public deployment, video, friend tests, customer interviews.
- Changing the 5/3/5/0 verdict rule, the duplicate rule, or the mock-rail refusal.
