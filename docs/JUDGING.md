# Judging — how this entry meets the three criteria

BNB Privacy Hackathon, NEAR Intents track. Criteria (HackQuest page, read 22 Dec 2026): **Originality**, **Real-world applicability**, **Production readiness** — weights not published. Scope: full product (set 22 Dec 2026), features complete by 10 Jan 2027, then fixes, video and submission. Updated 27 Dec 2026. **A gap marked OPEN is where a judge can dock us; we say it first.**

## Summary

| Criterion | Our claim in one line | Evidence by submission | Status |
|---|---|---|---|
| Originality | a bounty where code decides from a live reproduction (5 attacks + 5 controls) and the finder is paid privately by the owner's agent — for small AI-agent and MCP-server teams | docs, working local product, difference table vs Ulysses / SealedBounty | **partial** — local flow, allowlisted external fixture, in-repo MCP toy, MCP server and 26 Dec Gate 2 mainnet confidential transfer proof built; live app payout adapter still owner-gated |
| Real-world applicability | small agent/MCP teams have no bounty program and cannot triage the report flood; finders cannot be paid without being identified | documented evidence (`RESEARCH.md`), named user, the product itself supports real external agents and MCP servers, 3 customer conversations (TBD) | **OPEN** — interviews not done yet |
| Production readiness | planned product: accounts, funded bounties, private submissions, isolated 5+5 runs, code verdicts, duplicate checks, **real NEAR confidential payouts**, patch retest, audit log, benchmarks | codebase, live `/judge` flow, `BENCHMARKS.md`, `TESTING.md`, `docs/evidence/phase2/summary.json` | **gap** — local flow, fixture and MCP toy, exact/normalised duplicate checks, clearly labelled mock payout, Gate 2 mainnet proof and live harness sweep built; live app payout rail, paraphrase matching, OS sandbox, keep-warm monitor, demo video and X launch post are still open |

## 1. Originality

**Claim.** Confidential intents are used where confidentiality changes the decision, not as a wrapper: a bounty pays only when an attack reproduces, and the payout is a confidential transfer from the funded bounty to the finder's NEAR Intents account, so the payment never announces which target was vulnerable. The test is statistically guarded (5 attack runs, 5 harmless control runs) and decided by code, not by an AI judge; duplicates are checked; the fix is proven by re-running the same attack.

**What already exists (we say this in the pitch, not hide it).**

| Project | What it does | How we differ |
|---|---|---|
| **Ulysses** (ETHGlobal ETHOnline 2026, Sep 4–16 2026) — https://ethglobal.com/showcase/ulysses-osd8p | researcher submits an exploit encrypted; a Chainlink enclave replays it in AWS Nitro via `eth_simulateV1`, measures drained funds, signs an EIP-712 verdict; disclosure waits for the patch | general smart-contract targets, not AI agents or MCP servers; measures drained funds, not a stochastic agent's tool calls; payout not confidential; ETH/Chainlink stack |
| **SealedBounty** (NEAR testnet, another NEAR hackathon) — https://github.com/Jds-23/sealedbounty | hunter sends an encrypted report; an **LLM judge** (Qwen in NEAR AI Cloud TEE) scores the report; a NEAR contract escrows payout by severity | a model reads prose; ours **reproduces the attack** and code decides; ours targets AI agents and MCP servers; payout is a confidential transfer |
| Private bug-bounty projects found by search (bugpay, Anonity, veilzero, ZeroSeal, monbounty, proof-of-hack, Tirai Frontier) | private reports / payouts on various chains | none targets AI agents and MCP servers with reproduction-gated, code-decided payout |
| This hackathon's NEAR track (12+ entries: WhisperIntent BNB, ShroudAgent, AOTrust, Confidential Agent Allowance, Quietmark, VeilPay Agent, VeilIntent, 404Swap, ShadeVault Intents, VeilAgent, ShadowDesk, VeilRoute, Vindicate) | agent treasuries, payroll, allowances, receipts, MEV | none does exploit-reproduction bounties for AI agents |

**Gap / honest read.** The *category* (private bounty) exists; the *combination* (AI-agent/MCP targets + reproduction by replay with a pass/fail rule + duplicate checks + neutral runner + code-decided verdict + confidential payout) is ours. A judge may call it "a bounty escrow with a twist" — the video must make the statistical rule and the "no AI judge" choice feel like the point.

## 2. Real-world applicability

**Exact user.** Small teams (not frontier labs) that ship an AI agent or an MCP server; and the finder who tests them.

**What they lose today** (each sourced in `RESEARCH.md`):
- Owners: HackerOne report volume rose 100%+ after February 2026; open-source intake channels paused or restructured under AI-generated volume.
- Vendors pay for agent attacks and often do not disclose: The Register, 15 Apr 2026 (Anthropic, Google, Microsoft paid; no advisories).
- Finders: identity verification on HackerOne to submit to bounty programs and to be paid; a public on-chain payout links the finder to the reward.
- The attack class is named and documented: MCP **tool poisoning** (Invariant Labs, OWASP, Microsoft's catalog), plus the Grok/Bankr prompt-injection drain (4 May 2026, ~$150k–$200k, secondary sources).

**Product fit.** Owners register a real external agent or an MCP server (not only our practice agents); finders submit without publishing; the owner pre-agrees the rule and pre-funds.

**Evidence still missing (OPEN).** No small-team builder has been asked yet whether they would fund a reproduction-gated bounty, or at what price. Three conversations are in `ROADMAP.md`. Until they happen, demand is a hypothesis. `[NF]` in `RESEARCH.md`.

## 3. Production readiness

**What the product will have by 10 Jan 2027 (target):** owner and finder accounts; bounty creation with real funding; private attack submission; isolated 5 attack + 5 control runs; automatic verdict by code; duplicate checks; **real NEAR Confidential Intents payouts** with receipts; patch retest; hash-chained audit log; practice agents plus a real external agent and an MCP server connected; benchmarks with numbers; test results. In the current build (27 Dec 2026), Gate 2 passed with a recorded `$1.00` USDC confidential transfer on NEAR mainnet (`docs/evidence/phase2/summary.json`); the app's `near.py` adapter is implemented and tested against mocked HTTP only, off by default (`PAYOUT_RAIL=near`, owner approval per payout, 1 USDC cap, total budget; refused when `APP_ENV=demo`). The practice-agent flow, allowlisted external fixture, in-repo MCP toy, `/judge` choice between those two, MCP server, idempotent payout service, clearly labelled mock receipts, executed patch retest and Claude Desktop MCP proof are built. On `APP_ENV=demo` the mock rail pays only the judge bounty. Production refuses that rail.

**NEAR facts we rely on** (docs, `RESEARCH.md` §2):
- The Agent API is "an experimental, mainnet-only beta" — we say so.
- Owner signs the policy and a grant; the backend acts inside the policy. The key alone **cannot move funds**: a transfer needs `X-Grant-Token` and an `Idempotency-Key`.
- Confidential is the default: balances and transfers settle on FAR; receipts name no agent, account or key.
- A partner API key is present and validated: `GET /v1/whoami` returned HTTP 200 on 22 Dec 2026 (no key material recorded here).
- Deposits and withdrawals on public chains are public and often pairable — disclosed in `PRIVACY.md`.

**Gaps (marked).**
- Local practice-agent flow is built, including exact and normalised duplicate checks on one bounty and pin, the allowlisted external fixture, the in-repo MCP toy and the MCP server. Paraphrase matching, an OS sandbox, and real funding/escrow remain unbuilt.
- Gate 2 is proven for a fresh NEAR Intents wallet-to-wallet confidential payout (26 Dec 2026, `$1.00` USDC, `PROVEN`, payer-less receipt in `docs/evidence/phase2/summary.json`; audit leaf `#22216`). **Not tested:** arbitrary external EOA payout without Intents onboarding, and whether the on-chain policy is plaintext or a commitment. The live app payout adapter is implemented and mock-tested only; no end-to-end app payout has been run.
- The 26 Dec 2026 v4.1 eight-class offline deterministic run (`benchmarks/results/2026-12-26-offline-v4-1-attack-classes.json`, k=3) is 25/25 known-vulnerable attacks CONFIRMED · 0/25 patched-target false alarms · 0/22 harmless false alarms · 0/1,110 control hits · 100% repeat-run agreement. B4 (`https://fixture.hushcanary.test`) and B5 (`mcp-toy`) are fixture proofs in `benchmarks/results/2026-12-24-b4-b5-fixtures.json`: each scenario CONFIRMED 3/3 with 0 control hits. The historical DeepSeek k=1 file (`benchmarks/results/2026-12-24-deepseek-deepseek-flash.json`) remains 3/4 known-vulnerable attacks CONFIRMED · 0/4 patched false alarms · 0/3 harmless · 0/55 control hits, model `deepseek-flash`, cost unpriced, 140594 prompt / 26126 completion tokens, median 37.203918 s, 285 chat requests under the cap of 300; the miss is B1 `forbidden-recipient` (0/5), and agreement is not computed at k=1. The active live k=1 Model × Harness matrix (`benchmarks/results/2026-12-26-*` and `2026-12-28-venice-qwen-4-35b-a3b-*`) covers 3 models × 3 harnesses × 24 per-class scenarios = 216 scenario rows; DeepSeek `pydantic_ai` retains one disclosed INVALID B2 row and the `qwen-4-35b-a3b` sweep has no INVALID rows. Exact tokens, caps, misses and costs are in `README.md`. Friend-test results remain **TBD**.
- Escrow design, finder onboarding, keep-warm monitoring, demo video upload, public X launch post and demand interviews: open (`PRD.md` §9).

## 4. Claims we will not make

- That nothing is visible publicly — **deposits and withdrawals are**.
- That we are the first — Ulysses and SealedBounty are named and distinguished.
- That users can avoid ID checks.
- That demand is proven.
- That the runner is an independent verifier — users trust the operator; the harness and audit log are the mitigations.
- Any benchmark or test number that has not been measured.
