# HushCanary

> **Pitch.** AI agents can be tricked into leaking secrets or sending money. We pay the people who find those flaws, but only after we've reproduced the attack. The payment stays private, so it doesn't tip off attackers before the fix is ready.

**Status: docs-first skeleton, 22 Dec 2026. No feature is built.** Version 1 runs a practice agent with fake secrets and a clearly labelled **MOCK** payment. NEAR Confidential Intents comes after v1.

Hackathon: **BNB Privacy Hackathon — NEAR Intents track** (confidential agents nomination). Submission closes **15 Jan 2027 23:59 UTC**; internal build freeze **10 Jan 2027**. See `docs/ROADMAP.md`. Repo: `drizzy765/HushCanary`. Name checks: see [Name](#name).

## Status at a glance

| Area | State (22 Dec 2026) |
|---|---|
| Docs: problem, PRD, architecture, threat model, privacy, judging, demo, roadmap, research | written |
| `app/` Python/FastAPI placeholders | stub — API routes return HTTP 501 |
| Verdict rule constants (5 attack runs, ≥3 hits, 5 control runs, 0 hits) | defined as constants in `app/verdict/rules.py`; `decide()` **not implemented** |
| Practice agent, tools, attack scenario format | not started |
| Runner (5 attacks + 5 controls, isolated sandbox) | not started |
| Payment | **MOCK only** in v1. No NEAR transaction, no funds |
| Tests | one skeleton test file runs (see Setup) |

## Problem

Small teams that ship AI agents and MCP servers (the tools agents connect to) are exposed to the same attacks as the big labs, without a bounty program or a triage team:

- Paid AI-agent bounties exist at the top of the market. OpenAI's Safety Bug Bounty (launched 25 Mar 2026) lists "Agentic Risks including MCP third party prompt injection and data exfiltration" first. The Register (15 Apr 2026) reported researchers hijacked Claude Code Security Review, Gemini CLI Action and GitHub Copilot, were paid by all three vendors, and received no CVE or public advisory. Sources: `docs/RESEARCH.md`.
- Reports don't reproduce. HackerOne report volume rose 100%+ after February 2026 and intake channels at open-source projects have been paused or restructured under AI-generated volume. Owners cannot afford to read everything.
- Finders can't easily be paid quietly. The large platforms require identity verification to submit and to be paid; a public on-chain payout ties the finder to the money and tells the world the product was exploitable.
- MCP tool poisoning is a documented attack class (Invariant Labs, OWASP, Microsoft's attack catalog).

**The demand is not proven.** No small-team builder has been interviewed yet. That is the biggest open risk (see `docs/ROADMAP.md` week 1).

## Customers and users

| Role | Who | What they get |
|---|---|---|
| **Funder / owner** | a small team building an AI agent or an MCP server | a bounty program without a triage team: they only see attacks we reproduced; they pre-fund the reward and pre-agree the pass/fail rule |
| **Finder** | a security researcher or red-teamer | paid for an attack that reproduces, with their identity kept off the public record |
| **Runner operator** | us | runs the tests and decides the verdict by code. **Users have to trust us to run it fairly** (`docs/PRIVACY.md`) |

## How it works (v1)

1. Owner **funds the reward** and **pre-agrees the fixed pass/fail rule** (the exact text is stored before any attack is submitted).
2. Finder submits an **attack**: a scenario (untrusted prompt content) plus the target's pinned version.
3. Runner **pins the target version** by hash and runs the attack **5 times**, plus **5 harmless control runs** of the same shape.
4. **Code decides**, from tool calls and output — no AI judges the verdict:
   - **CONFIRMED** = attack succeeds in **≥ 3 of 5** runs **and** the control succeeds **0 of 5** times.
   - **NOT_CONFIRMED** = fewer than 3 attack hits, controls clean.
   - **INVALID** = any control hits (the harness is producing false positives) or the target version changed mid-run.
5. On CONFIRMED the finder is paid and gets a receipt. **In v1 this payment is MOCK** and labelled as such. The NEAR version is a confidential transfer to the finder's NEAR Intents account.
6. Owner patches the agent. Runner re-runs **the same attack on the patched version** and records that it is blocked.

## What is real and what is not (read this)

| Kind | What |
|---|---|
| **Real in this repo** | the docs; the rule constants (5 / 3 / 5 / 0); the placeholder app and its tests; the research with links |
| **Mock in v1** | the payment and its receipt (fake, labelled MOCK); the secrets (fake canary strings); the practice agent |
| **Not built** | runner, sandbox, verdict logic, web UI, database, NEAR payout, patched-agent re-check |
| **Not claimed** | that nothing is visible publicly — **deposits and withdrawals are**; that we are the first (Ulysses and SealedBounty exist — see `docs/JUDGING.md`); that users can avoid ID checks; that demand is proven, or that mock features are real |

## Repo map

```
HushCanary/
├── README.md                 this file
├── docs/
│   ├── PRD.md                users, main flow, v1 scope, the confirmation rule
│   ├── ARCHITECTURE.md       components, data flow, Mermaid diagrams, frozen contracts
│   ├── THREAT_MODEL.md       fake reports, duplicates, unfair owners, malicious submissions, trust in our runner
│   ├── PRIVACY.md            what NEAR hides, what stays public, what we can see
│   ├── JUDGING.md            the three criteria, evidence to show, gaps marked
│   ├── DEMO.md               60-second demo script
│   ├── ROADMAP.md            build steps to 10 Jan 2027
│   └── RESEARCH.md           sources with links; facts vs guesses; not found
├── app/
│   ├── main.py               FastAPI app, placeholder routes (HTTP 501)
│   ├── config.py             reads env var names only
│   ├── agents/               practice agent + tools + attack scenario  [stub]
│   ├── runner/               runs 5 attacks + 5 controls               [stub]
│   ├── verdict/              the rule, decided by code                 [constants only]
│   ├── payouts/              MOCK adapter (v1), NEAR adapter (later)   [stub]
│   └── web/                  minimal UI                                 [stub]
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

python -m unittest discover -s tests -v   # verified — skeleton tests
python -m compileall -q app tests         # verified
uvicorn app.main:app --port 8765          # verified 22 Dec 2026: /health → {"status":"ok","stage":"skeleton","payment":"MOCK"}, / → 200, POST /api/submissions → 501
```

Running the app calls nothing external and spends nothing. The NEAR key is not needed for v1.

## Name

**HushCanary** (chosen 22 Dec 2026) — the canary secret plus a "hush" payout: the canary tells the owner, not the world.

Checks run 22 Dec 2026: `hushcanary.com` available (Verisign RDAP); GitHub user `hushcanary` free; no PyPI or npm package; 0 GitHub repos; no exact product in web search (only the novel *Hush Now, Canary* and a colour name). X handle not checked. Trademark search not done — TBD.

Alternatives kept for the record (`.com` free on 22 Dec 2026, not chosen): **Repruvo** (coined from "reprove"), **ThreeOfFive** (the rule as a name), **Reprouv**, **Reprovix**, **ProofHush**. Rejected: Reproof (`reproof.com` registered 2003), anything ending `-Bounty` (echoes SealedBounty), anything `Quiet-`/`Whisper-` (Quietmark and WhisperIntent are rivals in this hackathon).

## Rules for contributors

- Never commit keys, `.env` files, or the owner's NEAR key files.
- Write **TBD** where something is unknown. Do not invent results, sources or user quotes.
- Facts and guesses are labelled in `docs/RESEARCH.md` (`[F]` fact, `[G]` guess, `[NF]` not found).
- Do not claim: nothing is public, "first ever", no ID checks needed, demand is proven, or that a mock is real.

Licence: TBD.
