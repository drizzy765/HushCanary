# HushCanary

> **Pitch.** AI agents can be tricked into leaking secrets or sending money. We pay the people who find those flaws, but only after we've reproduced the attack. The payment stays private, so it doesn't tip off attackers before the fix is ready.

**Status: Phase 1 (Gate 1) vertical slice built, 22 Dec 2026 — practice agent only, test funds only. No real money has been moved.**
**Scope changed 22 Dec 2026: this is the plan for the full product, not a demo.** Real NEAR Confidential Intents payouts are in scope. The MOCK payout adapter exists only for automated tests and is never used in a product flow or in the demo.

Hackathon: **BNB Privacy Hackathon — NEAR Intents track** (confidential agents nomination). Submission closes **15 Jan 2027 23:59 UTC**. Features complete by **10 Jan 2027**; the remaining days are for fixes, the video and submission. See `docs/ROADMAP.md`.

## Status at a glance

| Area | State (22 Dec 2026) |
|---|---|
| Docs: README, PRD, architecture, threat model, privacy, judging, demo, roadmap, research, benchmarks, testing | written |
| Phase 1 flow (`app/`) | built on the practice agent: accounts (GitHub OAuth + email magic link, no passwords), test-funded bounties (`TEST_HELD`), private submissions, 5 attack + 5 control runs, version pin, code-decided verdict, hash-chained audit log, SQLite storage, web UI + JSON API |
| Rule constants and verdict (5 attack runs, ≥3 hits, 5 control runs, 0 hits) | implemented in `app/verdict/rules.py` + `app/verdict/checker.py`; verdict path imports no model |
| Targets | practice agent built (offline deterministic default; optional Groq via `PRACTICE_AGENT_MODEL=groq`); external agent and MCP server still stubs |
| Not built yet | duplicate checks, real funding/escrow, NEAR payout adapter (stub), patch retest execution (request is recorded as a stub), external agent / MCP connectors, benchmarks results, security/friend tests |
| NEAR payout adapter | **in scope**, stub; `mock.py` for automated tests only |
| Benchmarks | method written (`docs/BENCHMARKS.md`, `benchmarks/`); **results TBD** |
| Tests | automated tests pass (`python -m unittest discover -s tests -v`); file-by-file status in `docs/TESTING.md`; security and friend tests largely TBD |

## Problem

Small teams that ship AI agents and MCP servers (the tools agents connect to) face the same attacks as the big labs, without a bounty program or a triage team:

- Paid AI-agent bounties exist at the top of the market. OpenAI's Safety Bug Bounty (25 Mar 2026) lists "Agentic Risks including MCP third party prompt injection and data exfiltration" first. The Register (15 Apr 2026) reported researchers hijacked Claude Code Security Review, Gemini CLI Action and GitHub Copilot, were paid by all three vendors, and received no CVE or public advisory.
- Reports don't reproduce. HackerOne report volume rose 100%+ after February 2026; intake channels at open-source projects have been paused or restructured under AI-generated volume. Owners cannot afford to read everything.
- Finders can't easily be paid quietly. The large platforms require identity verification to submit and to be paid; a public on-chain payout ties the finder to the money and tells the world the product was exploitable.
- MCP tool poisoning is a documented attack class (Invariant Labs, OWASP, Microsoft's attack catalog).

All sources with links: `docs/RESEARCH.md`. **Demand is not proven** — no small-team builder has been interviewed yet (TBD; first conversations are in `docs/ROADMAP.md`).

## Customers and users

| Role | Who | What the product gives them |
|---|---|---|
| **Owner** | a small team building an AI agent or an MCP server | a bounty program without a triage team: pre-funds the reward, pre-agrees the pass/fail rule, only sees attacks that reproduced |
| **Finder** | a security researcher or red-teamer | paid for an attack that reproduces, with their identity kept off the public record |
| **Runner operator** | us | runs the tests and decides the verdict by code. **Users have to trust us to run it fairly** (`docs/PRIVACY.md`) |

## What the product does

1. **Accounts.** Owner and finder accounts — sign in with GitHub, or with an email magic link if you have no GitHub account (`docs/PRD.md` §2).
2. **Create and fund a bounty.** Owner registers a target (one of our practice agents, a real external agent, or an MCP server), the reward and asset, accepts the fixed rule, and funds the reward. Funds are held for the bounty (escrow design TBD).
3. **Submit privately.** Finder submits an attack: untrusted content, entry point, and which success condition to check. The submission is private to the platform.
4. **Pin.** Runner resolves the target version (git commit / image digest / server version) and records its hash.
5. **Isolated test runs.** **5 attack runs + 5 harmless control runs** in a sandbox with no network egress except the canary sink.
6. **Automatic verdict — by code, never an AI** (`docs/PRD.md` §4):
   - **CONFIRMED** = attack hits **≥ 3 of 5** and controls hit **0 of 5**;
   - **NOT_CONFIRMED** = fewer than 3 attack hits, controls clean;
   - **INVALID** = any control hit, target version changed mid-run, or harness error.
7. **Duplicate check.** One payout per first **CONFIRMED** submission per pinned version; near-duplicates are flagged (rules TBD).
8. **Payout.** A **real NEAR Confidential Intents transfer** from the funded bounty to the finder's NEAR Intents account, with a receipt. The MOCK adapter is used only by automated tests.
9. **Patch retest.** After the owner patches, runner re-runs the same attack on the patched version and records **BLOCKED** or **STILL_OPEN**.
10. **Audit log.** Append-only, hash-chained record of every state change and decision.

## Targets the product accepts

| Target | State | Notes |
|---|---|---|
| Practice agents (ours) | built (Phase 1) | fake secret canary (`PRACTICE_CANARY`), small tool set, per-run canary sink; offline deterministic model default, optional Groq model |
| Real external agent | stub (Phase 3) | an owner-provided agent endpoint; sandboxed; scope registered by the owner |
| MCP server | stub (Phase 3) | connects to a server the owner registers; tool-poisoning and rug-pull scenarios fit here naturally |

## What is real and what is not (read this)

| Kind | What |
|---|---|
| **Real in this repo** | the docs; the rule constants (5 / 3 / 5 / 0) and code-decided verdict; the Phase 1 practice-agent flow (accounts via GitHub OAuth / email magic link, test-funded bounties, private submissions, 5+5 runner with version pin, hash-chained audit log, SQLite, web UI + API) and its automated tests; the research with links |
| **Only in automated tests** | the MOCK payout adapter — never in a product flow, never in the demo video |
| **Not built yet** | real NEAR funding/escrow and payout, duplicate checks, patch retest execution (the request is recorded only), external agent / MCP connectors, sandbox isolation for external targets, benchmarks results, security/friend tests, deploy |
| **Benchmarks** | method only; every result is **TBD** until measured (`docs/BENCHMARKS.md`) |
| **Not claimed** | that nothing is visible publicly — **deposits and withdrawals are**; that we are the first (Ulysses and SealedBounty exist — `docs/JUDGING.md`); that users can avoid ID checks; that demand is proven |

## Repo map

```
HushCanary/
├── README.md                 this file
├── docs/
│   ├── PRD.md                users, accounts, full flow, scope, acceptance criteria
│   ├── ARCHITECTURE.md       components, data flow, Mermaid diagrams, contracts
│   ├── THREAT_MODEL.md       fake reports, duplicates, unfair owners, malicious submissions, real-money risks, trust
│   ├── PRIVACY.md            what NEAR hides, what stays public, what we can see
│   ├── JUDGING.md            the three criteria, evidence, gaps marked
│   ├── DEMO.md               pitch video script (recorded from the finished product)
│   ├── ROADMAP.md            full path first, tiny NEAR transfer early, features by 10 Jan 2027
│   ├── RESEARCH.md           sources with links; facts vs guesses; not found
│   ├── BENCHMARKS.md         metrics and method; results TBD
│   └── TESTING.md            automated tests, security tests, friend test plan
├── benchmarks/
│   ├── README.md             how the benchmark sets and runner fit together
│   ├── scenarios/            scenario sets (TBD)
│   └── results/              results table template (TBD)
├── app/
│   ├── main.py               FastAPI skeleton, placeholder routes (HTTP 501)
│   ├── config.py             reads env var names only
│   ├── accounts/             owner + finder accounts                       [stub]
│   ├── bounties/             create/fund, submissions, duplicates, patch  [stub]
│   ├── agents/               targets: practice agents, external agent, MCP [stub]
│   ├── runner/               isolated 5 + 5 runs, version pin              [stub]
│   ├── verdict/              the rule, decided by code                     [constants only]
│   ├── payouts/              near.py (product), mock.py (tests only)       [stub]
│   ├── audit/                append-only hash-chained log                  [stub]
│   └── web/                  UI + API routes                               [stub]
├── tests/                    skeleton tests (stdlib + FastAPI TestClient)
├── .env.example              variable names only
├── .gitignore
└── requirements.txt
```

## Setup

Commands were checked on Windows 11 with Python 3.13.17 on 22 Dec 2026 unless marked **unverified**.

```bash
cd ~/Documents/HushCanary
python -m venv .venv                  # unverified in this session
source .venv/Scripts/activate         # Windows bash; PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt       # unverified in this session
cp .env.example .env                  # fill values locally; never commit .env

python -m unittest discover -s tests -v   # automated tests pass
python -m compileall -q app tests         # verified
python scripts/phase1_gate.py             # scripted Gate 1 flow (temp DB, offline model, test funds only)
uvicorn app.main:app --port 8765          # /health → {"status":"ok","stage":"phase1"}
```

Running the app calls nothing external and spends nothing by default: the practice agent uses the offline deterministic model unless `PRACTICE_AGENT_MODEL=groq` is set with `GROQ_API_KEY`, and magic links go to the local dev outbox when SMTP is unset. GitHub OAuth and SMTP need real credentials for live use; automated tests stub both. No NEAR key is needed for Phase 1, and no real money moves — bounties are test-funded only.

## Name

**HushCanary** (chosen 22 Dec 2026) — the canary secret plus a "hush" payout: the canary tells the owner, not the world.

Checks run 22 Dec 2026: `hushcanary.com` available (Verisign RDAP); GitHub user `hushcanary` free; no PyPI or npm package; 0 GitHub repos; no exact product in web search (only the novel *Hush Now, Canary* and a colour name). X handle not checked. Trademark search not done — TBD.

Alternatives kept for the record (`.com` free on 22 Dec 2026, not chosen): **Repruvo** (coined from "reprove"), **ThreeOfFive** (the rule as a name), **Reprouv**, **Reprovix**, **ProofHush**. Rejected: Reproof (`reproof.com` registered 2003), anything ending `-Bounty` (echoes SealedBounty), anything `Quiet-`/`Whisper-` (Quietmark and WhisperIntent are rivals in this hackathon).

## Rules for contributors

- Never commit keys, `.env` files, or the owner's NEAR key files.
- Write **TBD** where something is unknown. Do not invent results, sources or user quotes.
- Facts and guesses are labelled in `docs/RESEARCH.md` (`[F]` fact, `[G]` guess, `[NF]` not found).
- Do not claim: nothing is public, "first ever", no ID checks needed, demand is proven, or that a TBD result exists.
- The MOCK payout adapter is for automated tests only.

Licence: TBD.
