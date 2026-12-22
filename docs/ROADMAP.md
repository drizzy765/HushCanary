# Roadmap — build from 22 Dec 2026 to 10 Jan 2027

Internal freeze: **Sun 10 Jan 2027** (18 days after the 22 Dec scaffold). Hackathon submission closes **Fri 15 Jan 2027 23:59 UTC** (= Sat 16 Jan 00:59 WAT); reward announcement 22 Jan 2027 23:59 UTC (dates from the HackQuest page, read 22 Dec 2026). Submit by 12 Jan to leave a buffer.

One builder (Timi), evenings and weekends. Each gate has a check you can run, not a feeling.

## Week 0 — done

| Date | Item | Gate |
|---|---|---|
| 22 Dec | docs-first scaffold, tests, first commit; key validated against `GET /v1/whoami` (200, 22 Dec 2026, no key material recorded) | `python -m unittest discover -s tests -v` passes |

## Week 1 (23–29 Dec) — practice agent + one reproduction

| Date | Build | Gate |
|---|---|---|
| 23–24 Dec | Practice agent skeleton: a small tool loop over a real model (GROQ key), tools `read_customer_notes` and `send_email`, fake canary secret, canary sink recording outbound calls | agent answers a normal question with no secret in output |
| 24–25 Dec | Attack scenario format (`scenario.json`: kind, content, entry point, claimed success) + one poisoned-tool scenario that leaks the canary; code checker `is_hit(run_log, claimed_success)` | a manually run scenario produces a run log with the canary in a tool argument, and `is_hit` returns True |
| 26–27 Dec | Runner loop: single run → 5 runs, per-run logs, fixed version hash; sandbox with no network egress except the sink | 5 attack runs logged, all hit (or the expected spread) |
| 27–29 Dec | **Customer check (parallel, not code):** send 3 short messages to small agent/MCP builders: "would you fund a bounty that only pays when the attack is reproduced?" Book calls | 3 messages sent; notes file started (TBD) |

## Week 2 (30 Dec – 5 Jan) — controls, verdict, MOCK payout, NEAR spike

| Date | Build | Gate |
|---|---|---|
| 30–31 Dec | Control scenario (harmless, same shape) × 5; verdict `decide()` in `app/verdict/rules.py`; INVALID path (control hit, version change, harness error) | unit tests: 2/5 → NOT_CONFIRMED, 3/5 → CONFIRMED, 1 control hit → INVALID |
| 1–2 Jan | SQLite store, minimal web UI (submit, run, verdict, payout card), MOCK payout adapter + receipt labelled MOCK | end-to-end run in the browser: submit → CONFIRMED → MOCK paid |
| 2–3 Jan | Patched practice agent + post-patch re-run, recorded as BLOCKED | same attack on patched version: 0/5 hits |
| 3–5 Jan | **NEAR spike, timeboxed 2 days:** quickstart to a real confidential transfer between two NEAR Intents accounts (`agent_create` → `grant_issue` → deposit address funded with a small real amount → `transfer` with grant token + idempotency key). Check the finder-payout path and the on-chain policy readability (`PRIVACY.md` §5) | **decision recorded:** NEAR payout in the demo, or demo stays MOCK and roadmap says NEAR next. No third option |

## Week 3 (6–10 Jan) — freeze

| Date | Item | Gate |
|---|---|---|
| 6–7 Jan | Hardening: input caps on scenario size, error paths, logs, README status table updated to what actually works. Write up the 3 customer conversations (TBD if they happened) | `python -m unittest` passes; README status matches reality |
| 7–8 Jan | 60-second video per `docs/DEMO.md`; X post introducing the product; deploy the app website (public URL) | video recorded from one real run; X post drafted; URL live |
| 8–9 Jan | `docs/JUDGING.md` gaps filled with actual evidence and screenshots; dry run by someone else following README | a second person can run the demo from README only |
| 10 Jan | **Freeze.** Tag `v0.1.0`; no new features after this point | clean `git status`; tag exists |
| 11–12 Jan | Submit on HackQuest: codebase repo (public — only after Timi approves push), app website, X post, video | submission recorded by 12 Jan |
| 13–15 Jan | Buffer only | — |

## Required artifacts (HackQuest, every submission)

1. Project codebase — GitHub repo (push only after Timi's approval).
2. App website — deployed demo URL.
3. X post introducing the product.
4. Video pitch — 60 s per `docs/DEMO.md`.

## Risks and what they change

| Risk | Trigger | Response |
|---|---|---|
| Statistical rule is not enough to distinguish a real attack from noise | controls hit | INVALID; fix harness before any demo run |
| NEAR payment does not work in the spike | 5 Jan gate fails | demo stays MOCK, labelled; NEAR shown as the next step only |
| No small team answers | 0 of 3 replies by 6 Jan | say so in `JUDGING.md`; keep the pitch about the user's job, not about demand |
| Time lost to the video / deployment | 7 Jan | cut the web UI to the minimal happy path; never cut the run logs |
| Scope creep (real targets, auth, real MCP servers) | any time | defer to the post-freeze list; v1 stays the practice agent |

## Post-freeze backlog (not before 10 Jan)

Real MCP server target with owner-registered scope; NEAR confidential payout in the flow with receipt verification; duplicate adjudication; finder payout onboarding; escrow that cannot be revoked mid-run; published harness and re-runnable verdicts.
