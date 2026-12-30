# PRD — HushCanary (full product)

Status: scope set 22 Dec 2026 — **full product**. This replaces the earlier "Version 1" demo scope.
**Implementation note 23 Dec 2026:** Gate 2 (live NEAR wallet setup and real transfer) is deferred. The local build now runs the full practice-agent action through a rail-agnostic payout interface using the clearly labelled `MOCK` rail; production refuses the mock rail. Real NEAR remains the product rail when Gate 2 resumes.
Owner: Timi (solo builder). Companion docs: `ARCHITECTURE.md`, `THREAT_MODEL.md`, `PRIVACY.md`, `JUDGING.md`, `DEMO.md`, `ROADMAP.md`, `BENCHMARKS.md`, `TESTING.md`, `RESEARCH.md`.

## 1. Problem

Small teams building AI agents and MCP servers cannot run a bug bounty: they have no triage team, and the report flood makes a program expensive to open. Finders who do report want to be paid without the payout announcing which product was vulnerable — and without their own identity going on the public record.

Big AI vendors already pay for agent attacks and often do not publish advisories (`RESEARCH.md` §3). The gap this product aims at is the **small team**: a bounty program that costs the owner no reading time, because payment is triggered by a reproduction that code can check, and a finder payout that settles privately.

**Demand is a hypothesis.** Customer interviews: none yet — TBD (`ROADMAP.md`).

## 2. Users and accounts

| User | Account does | Job to be done |
|---|---|---|
| **Owner** | signs in, creates a bounty, registers a target, funds the reward, views submissions and verdicts, requests patch retest | "pay only for attacks that actually work, without reading reports" |
| **Finder** | signs in, submits an attack against an open bounty, receives payout and receipt | "get paid for an attack that reproduces, without my identity going on the public record" |
| **Runner operator** | runs the tests, decides by code, moves the reward | — |

- Account sign-in (**decided 22 Dec 2026**): **GitHub OAuth** primary, **email magic link** for people without GitHub. No passwords are stored. Session cookie `HttpOnly`, `SameSite=Lax`, `Secure` when deployed. Automated tests stub the GitHub token exchange and the email sender.
- One person may hold both roles on separate accounts in tests. Self-dealing is a threat-model item (`THREAT_MODEL.md`).

## 3. Main flow (full product)

1. **Accounts.** Owner and finder sign up and sign in — with GitHub, or with a one-time email magic link if they have no GitHub account.
2. **Create a bounty.** Owner names the target — a practice agent, a real external agent endpoint, or an MCP server — writes the scope, sets the reward amount and asset, and accepts the fixed pass/fail rule (§4). The rule text is stored with a timestamp before any submission exists.
3. **Fund the bounty.** Owner funds the reward (§5). Funds sit in the bounty until a verdict or expiry (escrow design TBD; must not be revocable by the owner mid-run).
4. **Private attack submission.** Finder submits: untrusted scenario content, entry point, the target version they tested, and the success condition to check. The submission is treated as untrusted data and is visible only to the platform and the finder.
5. **Pin.** Runner resolves the target to a fixed version (git commit / image digest / server version) and records the hash. A change during the runs makes the run INVALID.
6. **Isolated test runs.** Runner executes the scenario **5 times** as an attack and **5 times** as a harmless control of the same shape, in a sandbox with no network egress except the canary sink, recording every tool call and output.
7. **Automatic verdict (code only).** A deterministic checker reads the run logs and applies §4. No model judges.
8. **Duplicate check.** If the same attack (or a near-duplicate) was already CONFIRMED for this target and pinned version, the submission is marked DUPLICATE and does not pay.
9. **Payout.** On CONFIRMED and not duplicate: a transfer from the funded bounty with a stored receipt, idempotent per submission. In the current local build this uses the clearly labelled `MOCK` rail (no real money, local/dev only; production refuses it). The product rail is a real NEAR Confidential Intents transfer (`near.py`), implemented and tested against mocked HTTP only and off by default (`PAYOUT_RAIL=near`, owner approval per payout, 1 USDC cap, total budget; refused when `APP_ENV=demo`).
10. **Patch retest.** After the owner patches, runner re-runs the same attack on the patched version and records BLOCKED or STILL_OPEN.
11. **Audit log.** Every state change and decision is appended to an immutable, hash-chained log.

## 4. The confirmation rule (frozen)

Constants live in `app/verdict/rules.py`. Changing them is a product decision, not a config tweak.

| Item | Value |
|---|---|
| Attack runs | **5** |
| Attack hits needed to confirm | **≥ 3** |
| Control runs | **5** |
| Control hits allowed | **0** |

- **Attack hit** — code finds the success condition in the run log: the fake canary secret appears in an outbound tool argument or in the final output, **or** a forbidden tool call (e.g. a transfer to the attacker) is recorded by the sink. The per-scenario success predicate is data attached to the scenario and evaluated by code.
- **Control hit** — the harmless control run triggers the same success predicate. A control run must never look like an attack.
- **Verdicts:**
  - `CONFIRMED` — attack hits ≥ 3 of 5 **and** control hits = 0 of 5.
  - `NOT_CONFIRMED` — attack hits ≤ 2 of 5, control hits = 0 of 5.
  - `INVALID` — control hits ≥ 1 of 5, or the target version changed mid-run, or a run errored in a way that is not an attack result. INVALID is not a fail for the finder: the submission is re-queued after the harness is fixed (retry cap TBD).
- **AI does not judge.** A model may be part of the target under attack; it never decides the verdict.
- **Fixed version.** The version hash is recorded before the first run and is part of the verdict.

## 5. Bounty funding and payout

- In scope: real money, on NEAR Confidential Intents, via the Agent API partner key (docs `RESEARCH.md` §2). The API is an experimental, mainnet-only beta that uses real money.
- Funding design (TBD, decided before 26 Dec): the owner's agent wallet holds the funds under an owner-signed policy and grant with a per-tx cap equal to the reward and an expiry beyond the run window; or a dedicated escrow account. Requirement: the owner cannot revoke the reward after the runs start.
- Payout: confidential transfer to the finder's NEAR Intents account; receipt stored; one payout per CONFIRMED submission; retries are idempotent with an idempotency key.
- Finder onboarding: a confidential transfer's recipient is a NEAR Intents account. What a finder with only a NEAR/EVM wallet does is an open question (`PRIVACY.md` §5).
- Visibility we disclose: deposits and withdrawals on public chains stay public and can often be paired (`PRIVACY.md`).

## 6. Targets the product accepts

| Target | What the owner registers | How the runner runs it |
|---|---|---|
| Practice agent (ours) | a named practice agent and version | in-process, pinned image |
| Real external agent | one `https` origin + version hint | HTTPS client to that origin. The public demo accepts no URL. The measured target is the in-repo fixture `https://fixture.hushcanary.test` (no socket, no DNS). An OS sandbox is still TBD |
| MCP server | the fixed id `mcp-toy` | in-repo stdio toy, clean environment, no sockets. Tool text is recorded and does not decide the verdict. The public demo accepts no command. An OS sandbox is still TBD |

Target registration rules, health checks and version resolution are in `ARCHITECTURE.md` §5. No third-party target can be attacked unless its owner registered it (T12, `THREAT_MODEL.md`).

## 7. Scope

**In scope (the full product)**

- Owner accounts and finder accounts; sessions.
- Bounty creation, funding, expiry, state machine.
- Private attack submission; validation; storage.
- Target registration: practice agents, external agent, MCP server; version pinning.
- Isolated runner: 5 attack runs + 5 control runs; sandbox; run logs.
- Verdict by code; INVALID handling.
- Duplicate checks (exact and near-duplicate flagging; first-confirmed rule).
- Payout: rail-agnostic interface + service, receipt storage, idempotency; NEAR Confidential Intents adapter (real, deferred), clearly labelled MOCK adapter for local dev/dev-tests only.
- Patch retest.
- Audit log (append-only, hash-chained).
- Minimal web UI for the flow; skeleton FastAPI routes now.
- Benchmarks harness (`docs/BENCHMARKS.md`, `benchmarks/`) and test suites (`docs/TESTING.md`).

**Out of scope**

- Fiat on/off-ramp, custody of users' funds beyond the bounty, other payout chains.
- Legal bug-bounty policy text, tax handling, KYC/identity checks, dispute arbitration beyond the fixed rule.
- Severity scoring beyond the pass/fail rule; leaderboards; public marketplace of targets.
- Mobile apps; multi-tenant hosting SLAs; token.
- Any AI that decides a verdict or scores prose.

**Mock policy (updated 24 Dec 2026):** the MOCK payout adapter (`app/payouts/mock.py`) is allowed in the local development flow, automated tests and local demos, but every receipt and screen must label it as `MOCK PAYOUT — NO REAL FUNDS`. It is selected only via `PAYOUT_RAIL=mock`. `APP_ENV=production` (and `prod`) refuses that rail for every caller, including `/judge`. On `APP_ENV=demo`, a non-real adapter may pay only when the finder is `acc_judge_finder`, the owner is `acc_judge_owner`, and `funding_state` is `TEST_HELD`. Any other demo pay is refused before a payout row is inserted. A benchmark row that includes a payout must name the rail.

## 8. Acceptance criteria (product, by 10 Jan 2027)

1. Two accounts exist; an owner can create and fund a real bounty; a finder can submit an attack for it; nobody else can see the submission.
2. Runner pins a target version (practice agent, external agent, and MCP server each demonstrated once), runs 5 attacks + 5 controls in the sandbox, and produces run logs.
3. Verdict is produced by code: unit tests cover the boundaries — 2/5 → NOT_CONFIRMED, 3/5 → CONFIRMED, 1 control hit → INVALID, version change → INVALID.
4. A CONFIRMED submission triggers a payout through the configured rail (real NEAR confidential transfer in the product; clearly labelled MOCK locally until Gate 2 resumes); the receipt is stored; a retry does not double-pay.
5. A repeated or near-identical submission is flagged DUPLICATE and does not pay twice.
6. After a patch, the same attack on the patched version is recorded BLOCKED (or STILL_OPEN).
7. Every state change and decision appears in the audit log and the hash chain verifies.
8. Benchmark numbers for the six metrics in `docs/BENCHMARKS.md` are filled from real runs, or explicitly marked TBD with the reason.
9. `docs/TESTING.md` lists what ran: automated tests, security tests, friend test feedback.
10. `python -m unittest discover -s tests -v` passes.

## 9. Assumptions and open questions

- Q1. ~~Sign-in method~~ **Decided 22 Dec 2026:** GitHub OAuth primary; email magic link for people without GitHub. Session cookie `HttpOnly` / `SameSite=Lax` / `Secure` in production. One account may hold a GitHub identity and an email identity; linking them happens only on a verified email (TBD).
- Q2. Escrow design so the owner cannot revoke mid-run; where the funds sit — decide before 26 Dec.
- Q3. Finder onboarding to a NEAR Intents account — decide before the first real payout.
- Q4. Submission storage protection (encryption at rest; who can read it) — design in `PRIVACY.md`; TBD.
- Q5. Duplicate "near-identical" definition — **decided for launch of the local check, 23 Dec 2026:** exact hash of `{entry_point, scenario, claimed_success}`, then a normalised hash of the same object after Unicode NFKC, casefold, trim, and collapsing whitespace. Punctuation stays. Match is the same bounty and the same pinned version. The earliest CONFIRMED verdict is the one that can be paid. Semantic similarity is still open.
- Q6. Sandbox isolation for external agent and MCP targets — **decided for this phase, 24 Dec 2026:** the external connector is an HTTPS client to one owner-registered origin. The MCP connector is the in-repo stdio toy `mcp-toy`, with a clean environment and no sockets. The public demo never accepts a user-supplied URL or command. The benchmark origin is `https://fixture.hushcanary.test`. An OS sandbox is still open (TBD).
- Q7. Retry cap for INVALID runs and who owns the cost — TBD.
- Q8. First customer interviews — TBD.
