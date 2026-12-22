# Judging — how this entry meets the three criteria

BNB Privacy Hackathon, NEAR Intents track. Criteria (from the HackQuest page, read 22 Dec 2026): **Originality**, **Real-world applicability**, **Production readiness** — weights not published. This file states the claim we will make for each, the evidence we can show by 10 Jan 2027, and the gap. **A gap marked OPEN is a place a judge can dock us, and we say so first.**

## Summary

| Criterion | Our claim in one line | Evidence by 10 Jan 2027 | Status |
|---|---|---|---|
| Originality | a bounty where code decides from a live reproduction (5 attacks + 5 controls) and the finder is paid privately by the owner's agent — for small AI-agent and MCP-server teams | docs, working v1 flow on a practice agent, difference table vs Ulysses / SealedBounty | **partial** — v1 payment is MOCK |
| Real-world applicability | small agent/MCP teams have no bounty program and cannot triage the report flood; finders cannot be paid without being identified | documented evidence (`RESEARCH.md`), named user, 3 customer conversations (TBD) | **OPEN** — interviews not done yet |
| Production readiness | the flow runs end to end today on a practice agent: submit → pin → 5+5 runs → code verdict → payout record → patch → blocked | codebase, live demo site, 60-second video, tests | **gap** — NEAR payment is post-v1 |

## 1. Originality

**Claim.** Confidential intents are used where confidentiality changes the decision, not as a wrapper: a bounty pays only when an attack reproduces, and the payout is a confidential transfer from the owner's agent wallet to the finder's NEAR Intents account, so the payment never announces which product was vulnerable. The test itself is statistically guarded (5 attack runs, 5 harmless control runs) and decided by code, not by an AI judge.

**What already exists (we say this in the pitch, not hide it).**

| Project | What it does | How we differ |
|---|---|---|
| **Ulysses** (ETHGlobal ETHOnline 2026, Sep 4–16 2026) — https://ethglobal.com/showcase/ulysses-osd8p | researcher submits an exploit encrypted; a Chainlink enclave replays it in AWS Nitro via `eth_simulateV1`, measures the drained funds, signs an EIP-712 verdict; disclosure waits for the patch | general smart-contract targets, not AI agents; measures drained funds, not a stochastic agent's tool calls; the payout is not confidential; ETH/Chainlink stack |
| **SealedBounty** (NEAR testnet, another NEAR hackathon) — https://github.com/Jds-23/sealedbounty | hunter sends an encrypted report; an **LLM judge** (Qwen in NEAR AI Cloud TEE) scores the report; a NEAR contract escrows payout by severity | a model reads prose; ours **reproduces the attack** and code decides; ours targets AI agents and MCP servers; payout is confidential via the owner's agent wallet |
| Private bug-bounty projects found by search (not in this hackathon): bugpay, Anonity, veilzero, ZeroSeal, monbounty, proof-of-hack, Tirai Frontier | private bounty reports / payouts on various chains | none targets AI agents and MCP servers with reproduction-gated, code-decided payout |
| In this hackathon's NEAR track (12+ entries: WhisperIntent BNB, ShroudAgent, AOTrust, Confidential Agent Allowance, Quietmark, VeilPay Agent, VeilIntent, 404Swap, ShadeVault Intents, VeilAgent, ShadowDesk, VeilRoute, Vindicate) | agent treasuries, payroll, allowances, receipts, MEV | none does exploit-reproduction bounties for AI agents |

**Gap / honest read.** The *category* (private bounty) exists; the *combination* (AI-agent targets + reproduction by replay with a pass/fail rule + neutral runner + code-decided verdict + confidential payout) is ours. A judge may say "a bounty escrow with a twist" — the video must make the statistical rule and the "no AI judge" choice feel like the point, not decoration.

## 2. Real-world applicability

**Exact user.** Small teams (not frontier labs) that ship an AI agent or an MCP server; and the finder who tests them.

**What they lose today** (each one sourced in `RESEARCH.md`):
- Owners: report volume on HackerOne rose 100%+ after February 2026; open-source intake channels were paused or restructured under AI-generated volume. A small team cannot read what it gets.
- Vendors pay for agent attacks and often do not disclose: The Register, 15 Apr 2026 (Anthropic, Google, Microsoft paid; no advisories).
- Finders: identity verification is required on HackerOne to submit to bounty programs and to be paid; a public on-chain payout links the finder to the reward.
- The attack class is named and documented: MCP **tool poisoning** (Invariant Labs, OWASP, Microsoft's catalog), plus the Grok/Bankr prompt-injection drain (4 May 2026, ~$150k–$200k, secondary sources).

**Evidence still missing (OPEN).** No small-team builder has been asked yet whether they would fund a reproduction-gated bounty or at what price. Three conversations are scheduled in `ROADMAP.md` (week 1). Until they happen, demand is a hypothesis. `[NF]` in `RESEARCH.md`.

## 3. Production readiness

**What will be real by 10 Jan 2027 (target):** a working v1 on a practice agent with **fake secrets** and a **MOCK payment** — submit, version pin, 5 attack runs + 5 control runs in a sandbox, code verdict, mock payout record, patch, re-run blocked, minimal web UI, tests. That is a working flow a judge can click.

**NEAR facts we rely on** (all from the docs, `RESEARCH.md` §2):
- The Agent API is an "experimental, mainnet-only beta" — we say so.
- Owner signs the policy and a grant (twice); the backend then acts inside the policy. The key alone **cannot move funds**: a transfer needs `X-Grant-Token` and an `Idempotency-Key`.
- Confidential is the default: balances and transfers settle on FAR; receipts name no agent, account or key.
- A partner API key is present and validated: `GET /v1/whoami` returned HTTP 200 on 22 Dec 2026 (no key material recorded here). A confidential swap's deposit and withdrawal are public and often pairable — we disclose that.

**Gap (marked).** By 10 Jan the NEAR payment may or may not be wired into the demo. Plan: a 2-day spike 3–5 Jan; if it works, the real confidential transfer replaces the MOCK adapter behind the same interface; if not, the demo stays MOCK, labelled, and the roadmap says NEAR next. Either way the video states which one it is.

## 4. Claims we will not make

- That nothing is visible publicly — **deposits and withdrawals are** (`PRIVACY.md`).
- That we are the first — Ulysses and SealedBounty are named and distinguished.
- That users can avoid ID checks.
- That demand is proven, or that mock features are real.
- That the verdict is independent proof of fairness in v1 — users trust the runner operator.
