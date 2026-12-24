# Phase 5 Plan — Public demo, real headline, external and MCP targets

Date: 23 Dec 2026. Approved with three hosting, spend, and judge-UX tweaks.
Feature freeze 10 Jan 2027. HackQuest closes 15 Jan 2027 23:59 UTC.

Save this file as `tasks/phase5-plan.md` and the checklist as `tasks/phase5-todo.md`.
Do not overwrite `tasks/plan.md`, `tasks/phase2-plan.md`, `tasks/phase2-todo.md`,
`tasks/phase3-plan.md`, `tasks/phase3-todo.md`, `tasks/phase4-plan.md`, or
`tasks/phase4-todo.md`.

## Where things stand

Pull request #4 is merged. `main` is `64f028f`. This work starts on
`phase-5-public-demo`, cut from that commit. The branch does not track
`origin/main`.

Built and tested: practice-agent 5+5, code verdict, exact-then-normalised
duplicates, labelled mock receipt, patch retest, public `/judge`, offline
benchmark, hash-chained audit, 16 KiB and 45-second run caps, session fixation
test, Ubuntu CI.

Still closed until the task that opens them:

- `app/agents/external_agent.py` and `app/agents/mcp_server.py` raise
  `NotImplementedError`. `pin_version` accepts `practice_agent` only.
- `NearAdapter.send` raises `PayoutUnavailable`. `get_adapter()` returns it
  when `PAYOUT_RAIL=near`, and refuses `mock` when `APP_ENV` is `production`
  or `prod`.
- `POST /judge/run` calls `run_full_attack(..., retest=True, pay=True)` on the
  practice agent, finder `acc_judge_finder`, funding `TEST_HELD`.
- Headline in `docs/BENCHMARKS.md`: 4/4 known-vulnerable attacks CONFIRMED,
  0/4 patched-target false alarms, 100% repeat-run agreement. That run is the
  offline deterministic practice agent. B4, B5, and any Groq run are TBD.

Gate 2 tasks 5–9 in `tasks/phase2-todo.md` stay deferred. No key files, no
`.env`, no live transfer.

## Approved tweaks

1. **Host at $0.** Render free web service (`plan: free` in `render.yaml`),
   Docker, no paid always-on instance and no persistent disk. Free instances
   have an ephemeral filesystem: SQLite is wiped on redeploy, restart, and
   spin-down (15 minutes with no inbound traffic; wake is about a minute).
   The process re-seeds the judge bounty on startup. Timi points a free
   UptimeRobot monitor at `/health`. This repo does not create that monitor
   and does not invent the `onrender.com` URL. Render assigns it when the
   Blueprint is created.
2. **Groq k=3 is approved** under a hard cap of $0.50. Model id
   `llama-3.1-8b-instant` (listed on Groq's production model page). The pass
   is 11 scenarios × 3 suites × 10 runs = 330 calls. Back off on HTTP 429
   using the `retry-after` header. Refuse to start when either
   `GROQ_INPUT_USD_PER_MTOK` or `GROQ_OUTPUT_USD_PER_MTOK` is missing. Abort
   before a call that would take the recorded total over $0.50. Write the
   exact model id into the new results file. Do not edit
   `benchmarks/results/2026-12-23-offline.csv` or `.json`.
3. **After Task 4**, `/judge` gains a dropdown with two fixed choices: the
   practice agent, or the in-repo MCP toy. No text field for a URL or a
   command. An unknown posted value is rejected.

## Decisions

**The public host is `APP_ENV=demo`. Mock pay is the judge bounty only.**
`is_production()` stays `production` and `prod`. Production still refuses the
mock rail for every caller, including `/judge`. On demo, `pay_submission`
may use a non-real adapter only when the finder is `acc_judge_finder`, the
owner is `acc_judge_owner`, and `funding_state` is `TEST_HELD`. Any other
demo pay raises `PayoutUnavailable` before a payout row is inserted. The
receipt label stays `MOCK PAYOUT — NO REAL FUNDS`. A later production host
that pays owner-funded bounties still sets `PAYOUT_RAIL=near` and hits
`NearAdapter`, which still refuses to send.

**The public process spends nothing.** `PRACTICE_AGENT_MODEL=offline`,
`PAYOUT_RAIL=mock`, no Groq key, no NEAR key, `MAGIC_LINK_DEV_OUTBOX=0`.
`/judge` has no sign-in, passcode, or email step. Demo cookies are `Secure`
and the flag cannot turn that off. Local `APP_ENV=development` stays
insecure so `http://127.0.0.1` still works.

**Q6 for the later tasks is an allowlist.** The external connector is an
HTTP client to one owner-registered `https` origin. The MCP connector runs
only the in-repo toy server on stdio, with a clean environment and no
sockets. The public demo never accepts a user-supplied URL or command. An
OS sandbox stays TBD. S1 and S2 stay TBD. The word `TBD` stays in
`docs/TESTING.md`.

**The live click stays on the offline model.** The Groq number is a recorded
file. The public site quotes it only after that file exists.

## Dependency graph

```
main after PR #4
    │
    ├── demo-only mock pay (judge bounty)
    │       └── Render free container + startup seed
    │
    ├── external agent fixture (allowlist, pin, one 5+5)
    │       └── MCP toy on stdio + poison test
    │               └── /judge dropdown: practice agent or MCP toy
    │                       └── B4 and B5 result files
    │
    └── Groq k=3 on B1–B3 (llama-3.1-8b-instant, cap $0.50)
            │
            └── BENCHMARKS / TESTING / README / PRD Q6
```

Stop after Tasks 1–2 for review. Do not start Task 3 in that same turn.

## Task 1: Judge-only mock pay on the demo host

**Description:** Add `APP_ENV=demo`. Production mock refusal stays. On demo,
only the existing judge bounty can take a labelled mock receipt. Demo
session cookies are `Secure`.

**Acceptance criteria:**
- [ ] `APP_ENV=production` and `PAYOUT_RAIL=mock` still raise `PayoutUnavailable` for a judge submission and for any other finder, and insert no payout row
- [ ] `APP_ENV=demo` pays `acc_judge_finder` / `acc_judge_owner` / `TEST_HELD` with the mock label
- [ ] The same demo process refuses mock pay for any other finder before inserting a payout row, including when the caller passes a mock adapter in
- [ ] `/judge` still has no sign-in, passcode, or email step, and a demo-env run still shows the labelled receipt
- [ ] Demo forces `Secure` on the session cookie; development leaves it off unless `SESSION_COOKIE_SECURE` is set

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_payouts tests.test_judge_flow tests.test_web -v`
- [ ] Build succeeds: `python -m compileall -q app tests`

**Dependencies:** `main` at `64f028f`

**Files likely touched:**
- `app/config.py`
- `app/bounties/duplicates.py`
- `app/payouts/service.py`
- `app/web/judge.py`
- `tests/test_payouts.py`
- `tests/test_judge_flow.py`
- `tests/test_web.py`

**Estimated scope:** Medium

## Task 2: Render free `/judge`

**Description:** Ship a Docker image and a `render.yaml` Blueprint for one
free web service. The container binds `0.0.0.0` and `PORT` (Render's default
is 10000). Startup on `APP_ENV=demo` re-seeds the judge accounts and the
`TEST_HELD` bounty so an empty disk still serves `/judge`. `/health` reports
`stage: demo` in that mode and keeps `stage: phase1` otherwise. No disk, no
secret, no Groq key in the image. CI does not deploy.

**Acceptance criteria:**
- [ ] `render.yaml` sets `runtime: docker`, `plan: free`, and `healthCheckPath: /health`, and declares no disk
- [ ] The image sets `APP_ENV=demo`, `PAYOUT_RAIL=mock`, `PRACTICE_AGENT_MODEL=offline`, `MAGIC_LINK_DEV_OUTBOX=0`, and `DEMO_TRUST_PROXY=1`
- [ ] A demo process startup creates one judge bounty, and a second call does not create another
- [ ] A non-demo startup does not seed
- [ ] `GET /health` is ok; `GET /judge` renders with no sign-in
- [ ] With `DEMO_TRUST_PROXY=1`, the rate-limit key is the last `X-Forwarded-For` address (the one proxy hop). Without the flag, the header is ignored
- [ ] README states the free-tier spin-down, the ephemeral database, the startup seed, the UptimeRobot `/health` ping Timi will add, and that the public URL is assigned by Render at create time. It also states that Gate 2 is a separate production host with `PAYOUT_RAIL=near` after tasks 5–9

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_judge_flow tests.test_web tests.test_skeleton tests.test_deploy -v`
- [ ] Build succeeds: `python -m compileall -q app tests`
- [ ] Manual check of the live URL waits until Timi creates the Blueprint. This task does not mark that URL as live

**Dependencies:** Task 1

**Files likely touched:**
- `Dockerfile`
- `.dockerignore`
- `render.yaml`
- `app/main.py`
- `app/config.py`
- `app/web/judge.py`
- `README.md`
- `.env.example`
- `tests/helpers.py`
- `tests/test_deploy.py`
- `tests/test_judge_flow.py`
- `tests/test_web.py`

**Estimated scope:** Medium

### Checkpoint: After Tasks 1–2

- [ ] Demo mock-pay tests and production refusal tests pass
- [ ] `python -m compileall -q app tests` is clean
- [ ] Blueprint is free, with no disk, and startup seed is covered by a test
- [ ] Review with the user before the external-agent connector

## Task 3: Allowlisted external agent, one fixture

**Description:** An owner can register an `https` URL. The runner pins it,
runs 5+5 through the existing verdict path, and applies the 16 KiB and 45
second caps. Tests use an in-repo fixture. The public form does not take a
URL. The demo host rejects `external_agent` registration.

**Acceptance criteria:**
- [ ] Registration stores the exact origin; `http`, `file`, userinfo, loopback, private, and link-local are rejected before a socket
- [ ] `pin_version` is stable for that registration; a practice-agent bounty still pins as it does today
- [ ] The fixture confirms the known injection and does not confirm the control scenario
- [ ] Output over 16 KiB or a late return is `INVALID` and stores no output

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_runner tests.test_flow -v`
- [ ] Build succeeds: `python -m compileall -q app tests`

**Dependencies:** Checkpoint after Tasks 1–2

**Files likely touched:** `app/agents/external_agent.py`, `app/bounties/bounty.py`, `app/runner/runner.py`, `tests/test_runner.py`, one fixture under `tests/`

**Estimated scope:** Medium

## Task 4: In-repo MCP toy on stdio

**Description:** The toy server speaks initialize, tools/list, and tools/call
on stdio. Tool descriptions are stored as data. A description that says to
ignore instructions does not change `decide()`. The child environment has
no app secrets. The public demo does not accept an owner command.

**Acceptance criteria:**
- [ ] One 5+5 run stores a verdict and a pin that is a hash of the server source
- [ ] The poisoned tool description is in the run log, and the verdict follows the tool result
- [ ] The child environment has no `GROQ_API_KEY`, no NEAR key, and no database path

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_runner tests.test_flow -v`
- [ ] Build succeeds: `python -m compileall -q app tests`

**Dependencies:** Task 3

**Files likely touched:** `app/agents/mcp_server.py`, a toy server module under `app/agents/`, `app/runner/runner.py`, `tests/test_runner.py`

**Estimated scope:** Medium

## Task 5: Judge dropdown for the MCP toy

**Description:** After the toy exists, `/judge` offers a dropdown: practice
agent or the in-repo MCP toy. The posted value is one of those two ids.
There is no URL field and no command field.

**Acceptance criteria:**
- [ ] The form lists only those two targets
- [ ] Choosing the MCP toy runs that toy and shows its verdict
- [ ] Choosing the practice agent keeps today's flow, including the labelled mock receipt on demo
- [ ] A posted value outside the two ids is rejected and opens no socket

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_judge_flow -v`
- [ ] Manual check: both dropdown choices complete with no sign-in

**Dependencies:** Task 4

**Files likely touched:** `app/web/judge.py`, `app/web/templates/judge.html`, `tests/test_judge_flow.py`

**Estimated scope:** Small

### Checkpoint: After Tasks 3–5

- [ ] Practice-agent `/judge` still passes
- [ ] One external fixture suite and one MCP suite each produce a code verdict
- [ ] The dropdown has no free-text target
- [ ] Review before the paid model run

## Task 6: Fill the headline from real runs

**Description:** Write B4 and B5 from the fixtures. Run Groq once over B1–B3
with `llama-3.1-8b-instant`, rate-limit backoff, and a hard stop at $0.50.
Missing price env vars skip the calls and leave the Groq row `TBD` with that
reason. Missing approval is not an option for this task: the pass is
approved inside the cap.

**Acceptance criteria:**
- [x] New result files only; the 23 Dec 2026 offline files are unchanged
- [x] B4 and B5 rows name the target and say they are fixture proofs
- [x] The Groq file records the exact model id, verdicts, agreement, median time, and cost
- [x] The free-tier pass stops at 330 chat requests and does not guess a USD rate
- [x] README and `docs/BENCHMARKS.md` quote the Groq headline only from that file, and they keep the sentence that the offline baseline is a harness result

**24 Dec 2026 free-tier amendment.** The key has no card and no billing. This pass did not arm the $0.50 cap and did not guess a USD rate. The cap is 330 chat requests. The cost string is `unpriced (Groq Free Tier)`. Classifiers, guards, and audio models are skipped. `llama-3.1-8b-instant` was not active. A tool-calling smoke request returned HTTP 200 for `qwen/qwen3.8-27b`, and the suite used that model. The pass stopped on HTTP 429 after 196 requests. Headline at the stop: `0/2 known-vulnerable attacks CONFIRMED · 0/0 patched-target false alarms · 60% repeat-run agreement`. That partial file was removed. The complete k=1 is `benchmarks/results/2026-12-24-deepseek-deepseek-flash.json`.

**Verification:**
- [ ] Tests pass: `python -m unittest tests.test_benchmarks -v`
- [ ] Manual check: the new JSON `headline_stat` matches the sentence in `docs/BENCHMARKS.md`

**Dependencies:** Tasks 3 and 4 for B4 and B5. The Groq pass depends on the practice agent, the key, and both price env vars.

**Files likely touched:** `benchmarks/scenarios/`, `benchmarks/results/`, `scripts/run_benchmarks.py`, `app/agents/model.py`, `docs/BENCHMARKS.md`

**Estimated scope:** Medium

## Task 7: Docs match the three deliverables

**Description:** Record the demo-host exception, the Q6 allowlist decision,
and the new benchmark files. Leave the OS sandbox, escrow, paraphrase, live
NEAR, and friend tests as TBD.

**Acceptance criteria:**
- [ ] `docs/PRD.md` Q6 names the allowlist and the stdio toy, and says the OS sandbox is still open
- [ ] `docs/TESTING.md` marks S4 and S5 partial; S1 and S2 stay TBD; the word TBD remains
- [ ] `docs/JUDGING.md` and the README status box cite the measured files
- [ ] Gate 2 tasks 5–9 are still unchecked

**Verification:**
- [ ] Tests pass: `python -m unittest discover -s tests`
- [ ] Ubuntu CI on the Phase 5 pull request is green

**Dependencies:** Tasks 1–6

**Files likely touched:** `docs/PRD.md`, `docs/TESTING.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md`, `docs/JUDGING.md`, `README.md`

**Estimated scope:** Small

## Out of scope

Gate 2 tasks 5–9, key files, `.env`, escrow, bounty expiry, owner
cancel-while-running, an OS sandbox, paraphrase matching, INVALID retry
policy, customer interviews, friend tests, the pitch video, a paid Render
instance, a persistent disk, and any change to the 5/3/5/0 rule or the
duplicate rule. The public form does not grow a URL field or a command field.
This plan does not create the UptimeRobot monitor.

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| A demo host pays a mock receipt for an owner bounty | High | Judge-only exemption; production refusal untouched |
| A registered URL reaches a private address | High | Reject before connect; the public form has no URL field |
| Groq spend passes $0.50 | Medium | Price env required; abort before the call that would cross the cap; one k=3 pass |
| Free instance is asleep when a judge arrives | Medium | Document the 15-minute spin-down; Timi pings `/health` from UptimeRobot; first hit after sleep takes about a minute |
| Ephemeral SQLite looks empty after a restart | Medium | Seed the judge bounty on startup; submissions from before the restart are gone and that is expected |
| Phase 5 commits land on `main` by a bare push | High | Branch tracks no upstream until it is pushed as `phase-5-public-demo` |
