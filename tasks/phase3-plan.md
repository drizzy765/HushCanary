# Phase 3 Plan — Duplicate checks (local practice agent)

Date: 23 Dec 2026. Next buildable phase after the local end-to-end mock-payout slice.
Gate 2 stays deferred. This plan does not replace `tasks/plan.md` (Phase 1, done) or
`tasks/phase2-plan.md` (live NEAR transfer, still open and not to be run).

Checklist: `tasks/phase3-todo.md`.

## Overview

Stop a second finder from being paid for an attack that was already CONFIRMED on the
same bounty and the same pinned practice-agent version. The check runs before the
5+5 suite when a prior confirmation exists, and again inside the payout transaction
so two racing confirmations still produce one payout. Matching is an exact scenario
hash, then a normalised hash. The public `/judge` demo keeps replaying one attack.

Baseline is the current working tree on `phase-2-gate-2` (mock payout, executed
retest, `/judge`, benchmarks), including uncommitted files. Do not start this phase
from `main`. Do not touch key files, `.env`, or `scripts/near_phase2` live steps.

## Dependency graph

```
normalised hash stored at submit
        │
        ▼
duplicate_decisions + classify()
        │
        ├── run_submission short-circuit (no suite, no pay, no retest)
        │
        └── pay_submission refuses a later CONFIRMED match
                │
                ├── GET /api/submissions/{id}/duplicate
                └── finder submission page
                        │
                        ▼
                    docs status lines
```

## Architecture decisions

- **Same bounty and same pin.** A match requires the same `bounty_id` and the same
  runner `version_hash` (`practice:<sha256>` from `pin_version`). A second owner's
  bounty is a separate reward. A pin change (source or model identity changed) is a
  new attack and runs.
- **Prior confirmation only.** The earlier submission must already have a
  `CONFIRMED` verdict and a status in `CONFIRMED`, `PAID`, `PATCH_PENDING`,
  `BLOCKED`, or `STILL_OPEN`. `NOT_CONFIRMED` and `INVALID` do not block a later
  copy. Two identical submissions that are both still `SUBMITTED` both run. The
  payout transaction is the backstop if both later confirm.
- **First CONFIRMED wins.** "First" is the earliest `verdicts.created_at`, then the
  smaller `submission_id`. Payout time does not decide the winner.
- **Exact, then normalised.** Exact hash stays the current canonical JSON hash of
  `{entry_point, scenario, claimed_success}` with the content string unchanged.
  Normalised hash uses the same object after Unicode NFKC, casefold, trim, and
  collapsing every whitespace run to one space. Punctuation stays. Paraphrase and
  embeddings stay out (`PRD.md` Q5, threat T2 residual).
- **Store the normalised hash at insert.** New column `submissions.normalised_hash`.
  Added through `_MIGRATIONS` for databases already created. New inserts always set
  it. A NULL on an old row is hashed from `scenario_json` at match time.
- **Decision row.** New table `duplicate_decisions`:
  `decision_id`, `submission_id` UNIQUE, `bounty_id`, `version_hash`,
  `result` `NEW|DUPLICATE`, `method` `exact-hash|normalised-hash` or NULL when NEW,
  `match_of` submission id or NULL, `created_at`. No scenario text.
- **When the status flips.** `GET` previews and writes nothing. `run_submission`
  pins, classifies, and on `DUPLICATE` sets `submissions.status = DUPLICATE`,
  stores the decision, appends audit `submission.duplicate`, and returns without
  runs or a verdict. On `NEW` it stores the decision and continues the suite.
  A race that already has a `CONFIRMED` verdict keeps that verdict row and moves
  the submission status to `DUPLICATE` before any payout send.
- **Payout lock.** `pay_submission` takes the duplicate decision inside the database
  transaction that inserts the `PENDING` payout, using `BEGIN IMMEDIATE`, and
  commits that decision before `adapter.send`. A duplicate gets no payout row.
  An existing `PAID` receipt for that same submission is still returned unchanged.
- **Judge demo is exempt.** Submissions whose `finder_id` is `acc_judge_finder`
  are not classified and are not priors. The id lives in
  `app/bounties/duplicates.py`. `app/web/judge.py` imports it. The bounty and
  runner layers do not import `app.web`.
- **Privacy.** Audit refs are ids (`bounty/submission/match`). Owner views stay
  status-only. A duplicate response includes `match_of` and `method`, never the
  other finder's scenario. Another finder gets 404, the same rule as
  `get_submission_for_finder`.
- **Verdict module stays pure.** `app/verdict` does not learn about duplicates.
  `decide()` is unchanged.

## Out of scope

- Semantic similarity, edit distance, and embeddings.
- Live NEAR, escrow, Gate 2 Tasks 5–9, and any key file.
- External-agent and MCP connectors, and an OS sandbox.
- Cross-bounty or cross-target dedup.
- Blocking a second copy before either copy is CONFIRMED, beyond the payout backstop.
- Sybil signals other than the shared hash, payout caps, bounty expiry, INVALID retry.
- Changing the frozen 5 / 3 / 5 / 0 rule.

## Task list

### Task 1: Normalised hash on the submission

**Description:** Add a pure normaliser and persist `normalised_hash` beside the
existing exact `scenario_hash` when a finder submits. Exact-hash behaviour stays.

**Acceptance criteria:**
- [ ] Whitespace, case, and NFKC variants share one normalised hash and keep different exact hashes.
- [ ] Punctuation and different `claimed_success` or `entry_point` values do not share a normalised hash.
- [ ] `submit_attack` stores both hashes. A database created before the column gains it through `_migrate` without a rebuild.
- [ ] The normaliser does no I/O and imports no model or HTTP client.

**Verification:**
- [ ] `python -m unittest tests.test_duplicates tests.test_bounties -v`
- [ ] `python -m compileall -q app tests`

**Dependencies:** None

**Files likely touched:**
- `app/bounties/bounty.py`
- `app/db.py`
- `tests/test_duplicates.py` (new)
- `tests/test_db.py`

**Estimated scope:** Medium (4 files)

### Task 2: Decision record and classify()

**Description:** Add `duplicate_decisions` and `classify()` in a new
`app/bounties/duplicates.py`. Given a submission and a pinned version, return
`NEW` or `DUPLICATE` with method and `match_of`. Persist via an explicit save
used by later tasks. Do not call the runner.

**Acceptance criteria:**
- [ ] Same bounty, same pin, exact hash against a CONFIRMED-family submission returns `DUPLICATE` / `exact-hash` and the earlier submission id.
- [ ] A whitespace or case variant returns `DUPLICATE` / `normalised-hash`.
- [ ] A different bounty, a different pin, a `NOT_CONFIRMED` prior, or an `INVALID` prior returns `NEW`.
- [ ] The judge demo finder is neither a candidate nor a prior.
- [ ] Audit helper for a duplicate event stores ids only. A test submission whose scenario text is unique fails if that text appears in `audit_events`.
- [ ] Calling classify twice does not create a second decision row for the same submission.

**Verification:**
- [ ] `python -m unittest tests.test_duplicates tests.test_db -v`
- [ ] `python -m compileall -q app tests`

**Dependencies:** Task 1

**Files likely touched:**
- `app/bounties/duplicates.py` (new)
- `app/db.py`
- `app/web/judge.py` (import the shared demo finder id)
- `tests/test_duplicates.py`

**Estimated scope:** Medium (4 files)

### Checkpoint A: After Tasks 1–2

- [ ] `python -m unittest tests.test_duplicates tests.test_bounties tests.test_db -v` passes
- [ ] `python -m compileall -q app tests` is clean
- [ ] No run, payout, or route behaviour has changed
- [ ] Review with the user before wiring the runner

### Task 3: Short-circuit the suite

**Description:** At the start of `run_submission`, pin the practice agent, classify,
and on `DUPLICATE` stop before `RUNNING`. `run_full_attack` must not pay or retest
that submission. A `NEW` decision continues the current 5+5 path, including an
unchanged idempotent re-run when a verdict already exists.

**Acceptance criteria:**
- [ ] A second finder on the same bounty, after the first is CONFIRMED and the pin matches, ends `DUPLICATE` with zero new `runs` rows, no verdict, no payout, and no patch retest.
- [ ] The first finder's CONFIRMED verdict, mock payout, and retest behaviour stay as they are.
- [ ] A copy of a `NOT_CONFIRMED` submission still runs.
- [ ] Two `/judge` posts of the same default attack both still produce a verdict and a labelled mock payout.
- [ ] `run_full_attack` returns `verdict: null`, `runs: []`, `payout: null`, `retest: null`, and the decision object when it short-circuits.

**Verification:**
- [ ] `python -m unittest tests.test_duplicates tests.test_flow tests.test_runner tests.test_judge_flow -v`
- [ ] `python -m compileall -q app tests`

**Dependencies:** Task 2

**Files likely touched:**
- `app/runner/runner.py`
- `app/flows/attack.py`
- `tests/test_duplicates.py`
- `tests/test_flow.py`
- `tests/test_judge_flow.py`

**Estimated scope:** Medium (5 files)

### Task 4: One payout for the first CONFIRMED

**Description:** Teach `pay_submission` to refuse a duplicate, including the race
where two copies both reach `CONFIRMED` before either is paid. The decision
commits before the adapter sends.

**Acceptance criteria:**
- [ ] `pay_submission` on a `DUPLICATE` submission raises `Conflict` and inserts no payout row.
- [ ] When two submissions are both `CONFIRMED` for the same bounty, pin, and hash, only the earlier verdict is payable. Paying the later one marks it `DUPLICATE`, writes the decision, and does not call `adapter.send`.
- [ ] Paying the earlier one still stores one labelled mock receipt. A second call returns that receipt and does not send again.
- [ ] A failed send on the winner still retries with the same idempotency key. The duplicate path is not used for that retry.
- [ ] Production refusal of the mock rail is unchanged.

**Verification:**
- [ ] `python -m unittest tests.test_duplicates tests.test_payouts tests.test_flow -v`
- [ ] `python -m compileall -q app tests`

**Dependencies:** Task 2. Independent of Task 3's UI, but the short-circuit and this guard should both be present before Checkpoint B.

**Files likely touched:**
- `app/payouts/service.py`
- `tests/test_duplicates.py`
- `tests/test_payouts.py`

**Estimated scope:** Medium (3 files)

### Checkpoint B: After Tasks 3–4

- [ ] `python -m unittest tests.test_duplicates tests.test_flow tests.test_payouts tests.test_runner tests.test_judge_flow -v` passes
- [ ] A scripted pair of finders: first CONFIRMED pays once; second identical text does not run and does not pay
- [ ] Two judge runs of the default attack still both pay with the mock label
- [ ] Review with the user before the route and page work

### Task 5: Replace the 501 duplicate route

**Description:** Move duplicate lookup onto the authenticated API. `GET` previews
against the current pin and does not write. A stored decision is returned as stored.
Remove the placeholder from `app/main.py`.

**Acceptance criteria:**
- [ ] Signed-in finder of the submission receives `{submission_id, match_of, method, result, version_hash}` with no scenario text.
- [ ] The bounty owner receives the same shape and still cannot read scenario text through this route.
- [ ] A different finder receives 404. A missing session receives 401. CSRF is not required on this GET.
- [ ] Preview of an already CONFIRMED match returns `DUPLICATE` without changing submission status or inserting a decision.
- [ ] `tests/test_skeleton.py` and `tests/test_web.py` no longer expect HTTP 501 for this path.

**Verification:**
- [ ] `python -m unittest tests.test_web tests.test_skeleton tests.test_duplicates -v`
- [ ] `python -m compileall -q app tests`

**Dependencies:** Task 2. Preview uses `classify` read-only. Full UI copy can wait for Task 6.

**Files likely touched:**
- `app/main.py`
- `app/web/api.py`
- `tests/test_web.py`
- `tests/test_skeleton.py`

**Estimated scope:** Medium (4 files)

### Task 6: Finder page shows the decision

**Description:** On the finder's submission page, show a duplicate card and do not
offer "Run 5 attacks + 5 controls" once the status is `DUPLICATE`. Owner bounty
list already prints status; keep scenario text off that list.

**Acceptance criteria:**
- [ ] A duplicate submission page shows `DUPLICATE`, the method, and the matched submission id, and has no run form.
- [ ] A `SUBMITTED` page still shows the run form.
- [ ] The owner bounty page shows the status `DUPLICATE` and does not contain the finder's scenario text.
- [ ] HTML-escapes the method and ids the same way neighbouring fields are escaped.

**Verification:**
- [ ] `python -m unittest tests.test_web -v`
- [ ] Manual: two finder sessions, same attack text, second page shows duplicate and no run button

**Dependencies:** Tasks 3 and 5

**Files likely touched:**
- `app/web/pages.py`
- `app/web/templates/submission.html`
- `tests/test_web.py`

**Estimated scope:** Small (3 files)

### Task 7: Docs match the rule that shipped

**Description:** Update the status lines that still say duplicate checks are
unbuilt. Record the normalisation rule as the decision for `PRD.md` Q5, and leave
semantic similarity open. Do not describe the mock receipt as a confidential transfer.

**Acceptance criteria:**
- [ ] README "not built yet", `docs/TESTING.md` duplicates row and S9, `docs/ARCHITECTURE.md` bounty-row status, and `docs/JUDGING.md` production-readiness gap name duplicate checks as built for exact and normalised hashes on one bounty.
- [ ] `PRD.md` Q5 states the shipped normaliser and that paraphrase matching is still open.
- [ ] No doc in this task claims a live NEAR transfer, a cross-bounty match, or an embedding match.
- [ ] `docs/TESTING.md` names `tests/test_duplicates.py`.

**Verification:**
- [ ] `python -m unittest tests.test_skeleton tests.test_duplicates -v`
- [ ] Read the edited status sections against the code

**Dependencies:** Tasks 3, 4, 5, and 6

**Files likely touched:**
- `README.md`
- `docs/TESTING.md`
- `docs/ARCHITECTURE.md`
- `docs/PRD.md`
- `docs/JUDGING.md`

**Estimated scope:** Medium (5 files)

### Checkpoint C: Phase 3 done

- [ ] `python -m unittest discover -s tests -v` passes
- [ ] `python -m compileall -q app tests` is clean
- [ ] Acceptance criteria in Tasks 1–7 are checked
- [ ] `/judge` still runs the default attack twice
- [ ] Review with the user before any later phase (external targets, escrow, or Gate 2)

## Risks and mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Duplicate check treats the judge demo as a real bounty | High | Exempt `acc_judge_finder` on both sides. Task 3 test posts `/judge` twice. |
| `adapter.send` runs before the duplicate decision commits | High | Decide and commit inside `BEGIN IMMEDIATE` before `send`. Task 4 asserts the loser makes zero adapter calls. |
| Normaliser collapses two different attacks | Medium | Keep punctuation. Tests cover a one-character difference and a different `claimed_success`. |
| Owner or the other finder reads the matched scenario | High | Response and owner query stay on ids and status. Existing IDOR tests stay, plus a new one on this route. |
| Audit row stores scenario text | Medium | Event ref is ids. Task 2 asserts the unique scenario string is absent from `audit_events`. |
| Phase starts from `main` and the payout service is missing | High | Baseline is the `phase-2-gate-2` working tree. Do not revert uncommitted local end-to-end files. |
| Stale tests still expect HTTP 501 | Low | Task 5 updates `test_skeleton.py` and `test_web.py` in the same change as the route. |

## Open questions

- Cross-bounty dedup is intentionally out of this phase. Say if a confirmed attack on one practice-agent bounty should also block payment on a second bounty with the same pin.
- Semantic similarity stays open in Q5. This phase does not choose an algorithm.

## Parallelization

- Task 4 can be written against `classify()` once Task 2 is done, in parallel with Task 3, if the two editors stay out of `app/flows/attack.py`.
- Task 5 can start after Task 2. Task 6 waits until Task 3 has a real `DUPLICATE` status to render.
- Task 7 waits until the behaviour is finished.
- Do not parallelize Task 1 with anything. Tasks 3 and 4 both need the decision table from Task 2.
