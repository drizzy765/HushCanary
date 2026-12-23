# Roadmap — full product, 22 Dec 2026 → 10 Jan 2027

Scope set 22 Dec 2026: **full product, not a demo**. Order of work is fixed: **connect the full path first, prove a tiny NEAR transfer early, then complete every feature.** Features are done by **Sun 10 Jan 2027**; the remaining days (11–15 Jan) are for fixes, the video and submission. Hackathon submission closes **Fri 15 Jan 2027 23:59 UTC** (= Sat 16 Jan 00:59 WAT); reward announcement 22 Jan 2027 23:59 UTC (HackQuest page, read 22 Dec 2026). Submit by 13 Jan to leave a buffer.

One builder (Timi). Each gate is a check you can run, not a feeling. **No real money moves before the 25 Dec gate is approved.**

**Update 23 Dec 2026:** Gate 2 (live wallet setup and real transfer) is deferred by the owner. Local feature work continues behind the payout interface using the clearly labelled `MOCK` rail. The order below remains the plan for resuming Gate 2 and live payouts; local work must keep production fail-closed against the mock rail and must not touch key files.

## Gate 0 — 22 Dec (done)

| Item | Gate |
|---|---|
| Docs + skeleton (accounts, bounties, agents, runner, verdict, payouts, audit, web placeholders; benchmarks/ and TESTING.md; tests) | `python -m unittest discover -s tests -v` passes |
| Partner key check: `GET /v1/whoami` → 200 (22 Dec 2026; no key material recorded) | done |

## Step 1 — connect the full path first (23–24 Dec)

One thin vertical slice, practice agent only, against a **test-funded** bounty (no real money yet; any payout exercised here is the in-test mock only):

| Date | Build | Gate |
|---|---|---|
| 23 Dec | Decide sign-in (Q1) and storage schema; accounts: owner + finder; bounty create with rule text; submission intake; runner single attack + single control on the practice agent; `decide()` skeleton; audit log append (in-memory ok) | `/health` + a scripted run: create bounty → submit → 1+1 run → verdict → audit event, all on the practice agent |
| 23–24 Dec | Web UI for that slice; SQLite persistence; state machines wired; patch retest call stubbed end-to-end | the whole flow is clickable end to end in the browser (practice agent) |

**Gate 1 (24 Dec): the full path exists and runs on the practice agent.**

## Step 2 — prove a tiny NEAR transfer early (25 Dec, timeboxed)

| Date | Item | Gate |
|---|---|---|
| 25 Dec | NEAR Agent API quickstart with a **tiny real amount**: `agent_create` (owner signs) → `grant_issue` (owner signs) → fund via deposit address → **confidential transfer between two NEAR Intents accounts** → receipt saved. Also check the finder-payout path and whether the on-chain policy is plaintext (`PRIVACY.md` §5) | **recorded: one real confidential transfer, its receipt, and the amount** — and a yes/no on "can a new finder be paid privately" |

**Gate 2 (25 Dec): tiny real confidential transfer proven and receipt stored.** If this fails, stop and fix before building more features; the full path cannot substitute a mock in the product.

## Step 3 — complete every feature (26 Dec – 5 Jan)

| Date | Feature | Gate |
|---|---|---|
| 26–27 Dec | **Bounty funding / escrow**: funds held so the owner cannot revoke mid-run (design from Q2); funding tx recorded; refund/expiry path | owner funds, funds shown held, owner cancel blocked while runs are open |
| 27–28 Dec | **Runner**: 5 attack + 5 control runs in the sandbox; version pin; INVALID paths (control hit, version change, harness error) | unit tests: 2/5 → NOT_CONFIRMED, 3/5 → CONFIRMED, 1 control hit → INVALID |
| 28–29 Dec | **Verdict + duplicate checks**: code `decide()`; duplicate check (exact hash then normalised hash); one payout per first CONFIRMED | duplicate submission flagged, second payout blocked |
| 29–30 Dec | **Payout adapter wired to the live path**: `payouts/near.py` sends the confidential transfer on CONFIRMED only; idempotency key; receipt stored; local flow uses the clearly labelled mock rail behind the same interface | a CONFIRMED run on a funded bounty pays the finder's NEAR Intents account; a retry does not double-pay |
| 30–31 Dec | **Patch retest**: owner marks patched → same attack re-run on patched version → BLOCKED / STILL_OPEN | patched practice agent → BLOCKED recorded |
| 31 Dec–1 Jan | **Audit log**: hash-chained append-only events for every state change and decision; verify-chain command; export | `verify_chain` passes; a tampered row fails |
| 1–2 Jan | **External targets**: sandboxed connector for a real external agent endpoint; owner-registered URL only; version pin | one external agent target run end-to-end (5+5) with egress denied to everything except its endpoint + sink |
| 2–3 Jan | **MCP server target**: sandboxed connector; tool list captured and recorded as untrusted data; server version pinned | one MCP server target run end-to-end; a malicious tool description cannot escape the sandbox or change the verdict |
| 3–4 Jan | **Accounts hardening**: role checks on every route, submission visibility, session hardening; owner/finder UI polish | IDOR checks in `TESTING.md` pass |
| 4–5 Jan | **Benchmarks harness**: scenario sets + runner script; run the six metrics on practice agent sets (vulnerable / patched / harmless) | `docs/BENCHMARKS.md` numbers filled or marked TBD with reason |

**Gate 3 (5 Jan): every feature in `PRD.md` §7 exists and is exercised once.**

## Step 4 — finish, measure, test (6–10 Jan)

| Date | Item | Gate |
|---|---|---|
| 6–7 Jan | Security tests from `docs/TESTING.md`; fix what fails | security test list statuses filled |
| 7–8 Jan | Friend test plan: 3–5 friends run the owner and finder paths; notes recorded | friend feedback written down (or "TBD: no testers available") |
| 8–9 Jan | Benchmarks re-run on the final build; `BENCHMARKS.md` updated; deploy app website | numbers match the final build |
| 9–10 Jan | Docs match reality; README status table updated; `JUDGING.md` gaps updated | a second person can run the flow from README only |
| **10 Jan** | **Feature freeze.** Tag `v1.0`; no feature work after this point | clean `git status`; tag exists |

## Remaining days — fixes, video, submission (11–15 Jan)

| Date | Item |
|---|---|
| 11 Jan | Fixes only. Record the pitch video from the finished product per `docs/DEMO.md` |
| 12 Jan | X post introducing the product; final deploy check of the app website; README/demo links verified |
| 13 Jan | Submit on HackQuest: codebase (public repo, after Timi's approval), app website, X post, video |
| 14–15 Jan | Buffer. Submission closes 15 Jan 23:59 UTC |

## Required artifacts (HackQuest, every submission)

1. Project codebase — GitHub repo (push after Timi's approval).
2. App website — deployed product URL.
3. X post introducing the product.
4. Video pitch — 60 s per `docs/DEMO.md`, recorded from the finished product.

## Risks and what they change

| Risk | Trigger | Response |
|---|---|---|
| Tiny NEAR transfer fails on 25 Dec | Gate 2 fails | stop feature work; fix the money path first; the product does not ship on a mock |
| Sandbox isolation of external/MCP targets slips | 2–3 Jan | ship practice agent + external endpoint; MCP target last; say so in `JUDGING.md` |
| Escrow design unresolved | 26 Dec | use a cap-limited grant with expiry beyond the run window and record its limits; note the residual in `THREAT_MODEL.md` T15 |
| Benchmarks too thin | 5 Jan | report only measured metrics and mark the rest TBD with the reason |
| Video/deploy overrun | 11–12 Jan | freeze features at 10 Jan regardless; video uses the frozen product |
| No small team answers | 0 of 3 replies | say so in `JUDGING.md`; pitch stays about the user's job, not about demand |
