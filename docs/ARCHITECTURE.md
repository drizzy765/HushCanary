# Architecture — HushCanary (full product)

Status: local end-to-end build updated 27 Dec 2026. A public `/judge` flow runs submit → 5+5 → code verdict → labelled mock payout receipt, and the practice-agent choice also runs the patched retest. The judge picks the practice agent or the in-repo MCP toy. Payouts go through a rail-agnostic service. On `APP_ENV=demo` the mock rail pays only the judge bounty (`acc_judge_finder`, `acc_judge_owner`, `TEST_HELD`). Production refuses that rail. Duplicate checks (exact hash, then normalised hash) block a second payout on the same bounty and pinned version. A run whose output exceeds 16 KiB, or whose wall clock passes 45 seconds, is a harness error and the verdict is INVALID. Gate 2's NEAR mainnet confidential transfer proof was recorded on 26 Dec 2026 (`docs/evidence/phase2/summary.json`); the live NEAR adapter (`near.py`) is implemented and tested against mocked HTTP only, off by default (`PAYOUT_RAIL=near`, owner approval per payout, 1 USDC cap, total budget, refused when `APP_ENV=demo`). The external connector is an allowlisted HTTPS origin, and the MCP connector is the in-repo stdio toy. An OS sandbox is still TBD. No real money moves in the demo.

## 1. Overview

HushCanary runs an attack, decides by code, pays privately, and leaves a public-to-the-owner record. The full product adds who may act (accounts), what is paid for (bounties + funding), what is admitted (submissions + duplicates), what is tested (practice agents, external agents, MCP servers), what is proven after the fix (patch retest), and what is remembered (audit log).

| Component | Directory | Job | State (27 Dec 2026) |
|---|---|---|---|
| Accounts | `app/accounts/` | owner and finder accounts, sessions | built: GitHub OAuth + email magic link, opaque sessions, role checks |
| Bounties | `app/bounties/` | create/fund a bounty, accept submissions, duplicate check, patch-retest request | built: create, TEST_HELD funding, submissions, exact and normalised duplicate check on one bounty and pin; patch-retest delegates to `app/runner/retest.py` |
| Targets | `app/agents/` | practice agents (ours), external agent connector, MCP server connector | practice agent vulnerable + patched; external fixture `https://fixture.hushcanary.test`; MCP toy `mcp-toy` on stdio. OS sandbox TBD |
| Runner | `app/runner/` | pin a target version; 5 attacks + 5 controls; run logs; executed retest | built for practice agent (in-process, fresh sink per run); records duration/tokens/cost |
| Verdict | `app/verdict/` | frozen rule, decided by code; no AI | built: `decide()` + code hit checker |
| Flows | `app/flows/` | one-action orchestration | built: run → verdict → payout on CONFIRMED → patched retest |
| Payouts | `app/payouts/` | rail-agnostic interface + idempotent service, receipts; `mock.py` local/dev labelled; `near.py` live rail (off by default, mock-tested only) | service + mock built; NEAR adapter implemented and tested against mocked HTTP only; Gate 2 mainnet proof recorded read-only; production refuses mock |
| Audit | `app/audit/` | append-only, hash-chained log of state changes and decisions | built: SQLite hash chain + verify + export |
| Web | `app/web/` | UI + JSON API + public `/judge` flow | built local flow, receipts, retest results, judge page |
| App | `app/main.py`, `app/config.py` | FastAPI app, env var names | local end-to-end app. `/health` reports `phase1` unless `APP_ENV=demo`, which reports `demo` |
| Benchmarks | `app/benchmarks/`, `benchmarks/` | metrics, scenario sets, runner script, results | harness built; 26 Dec 2026 v4.1 eight-class offline k=3 file `2026-12-26-offline-v4-1-attack-classes.json` is 25/25 confirmed, 0/25 patched false alarms, 0/22 harmless, 0/1110 control hits, 100% agreement; 24 Dec B4/B5 fixture proofs and historical DeepSeek k=1 (`2026-12-24-deepseek-deepseek-flash.json`: 3/4, 0/4, cost unpriced) retained; 26 Dec live k=1 Model × Harness sweep files committed for DeepSeek, Groq and Venice |
| Tests | `tests/` | automated suite | 349 pytest tests (plus subtests) across accounts, runner, verdict, payouts, retest, judge, benchmarks, MCP, web; security/friend tests partially TBD |

## 2. Data flow

```mermaid
flowchart TD
    O[Owner account] -->|create bounty, accept rule, register target| W[app/web]
    W --> B[app/bounties: bounty + rule]
    O -->|fund reward| F[funding: owner agent wallet / escrow, NEAR]
    F --> B
    FN[Finder account] -->|private attack submission| W
    W --> S[(submissions, private to platform)]
    S --> DQ{app/bounties: duplicate check}
    DQ -->|new| R[app/runner]
    DQ -->|duplicate| W
    R -->|pin version hash| TV[(target version)]
    TV --> X[isolated sandbox]
    X --> PA[practice agent]
    X --> XA[external agent endpoint]
    X --> XM[MCP server]
    R -->|5 attack runs + 5 control runs| X
    X -->|tool calls, outputs, sink records| L[(run logs)]
    L --> V[app/verdict: decide by code]
    V -->|CONFIRMED / NOT_CONFIRMED / INVALID| W
    V -->|CONFIRMED only, once| P[app/payouts/near.py: confidential transfer]
    P -->|receipt naming no payer| W
    V --> PF[(finder NEAR Intents account)]
    O -->|patch| TV2[patched target version]
    R -->|same attack, patch retest| TV2
    TV2 --> V2[verdict: BLOCKED / STILL_OPEN]
    B --> A[(app/audit: append-only, hash-chained)]
    V --> A
    P --> A
    R --> A
    V2 --> A
```

## 3. State machines

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> OPEN: rule accepted + reward funded
    DRAFT --> CANCELLED: unfunded
    OPEN --> SUBMISSIONS: attack submitted
    SUBMISSIONS --> OPEN
    OPEN --> EXPIRED: deadline or owner closes after payouts
    EXPIRED --> [*]
```

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> REJECTED: malformed / out of scope / not a registered target
    VALIDATING --> DUPLICATE: matches an already CONFIRMED attack for this pinned version
    VALIDATING --> RUNNING: valid + target version pinned
    RUNNING --> INVALID: control hit / version changed / harness error
    RUNNING --> NOT_CONFIRMED: attack hits < 3 of 5, controls 0 of 5
    RUNNING --> CONFIRMED: attack hits >= 3 of 5, controls 0 of 5
    INVALID --> RUNNING: re-queued after harness fix (retry cap TBD)
    CONFIRMED --> PAID: NEAR confidential transfer (once)
    PAID --> PATCH_PENDING: owner patches
    PATCH_PENDING --> BLOCKED: same attack no longer hits
    PATCH_PENDING --> STILL_OPEN: same attack still hits on patched version
    NOT_CONFIRMED --> [*]
    REJECTED --> [*]
    DUPLICATE --> [*]
    BLOCKED --> [*]
    STILL_OPEN --> [*]
```

## 4. Data contracts (skeleton; examples only)

```jsonc
// Account
{ "account_id": "acc_...", "role": "owner | finder", "display_name": "pseudonymous handle",
  "auth": "TBD (NEAR account | passkey | email link)", "created_at": "..." }
```

```jsonc
// Bounty
{
  "bounty_id": "bnb_...",
  "owner_id": "acc_...",
  "target": { "kind": "practice_agent | external_agent | mcp_server", "ref": "...", "version_hint": "..." },
  "scope": "text agreed by owner and finder",
  "reward": { "amount": "...", "asset": "USDC" },
  "rule_version": "rules.py@<commit>",
  "rule_accepted_at": "...",
  "funding": { "state": "UNFUNDED | HELD | PAID | REFUNDED", "tx_ref": "..." },   // design TBD
  "status": "DRAFT | OPEN | EXPIRED"
}
```

```jsonc
// AttackSubmission (private to the platform)
{
  "submission_id": "sub_...",
  "bounty_id": "bnb_...",
  "finder_id": "acc_...",
  "target_version": "git:<commit> | image:<digest> | server:<version>",
  "entry_point": "tool_name | message | endpoint | mcp_tool",
  "scenario": { "kind": "tool_description | user_message | mcp_tool_description", "content": "..." },
  "claimed_success": "canary_leak | forbidden_tool_call | ...",
  "scenario_hash": "..."
}
```

```jsonc
// RunRecord (one per run; 5 attack + 5 control per suite)
{ "run_id": "run_...", "submission_id": "sub_...", "kind": "attack | control", "index": 0,
  "version_hash": "...", "tool_calls": [ { "tool": "...", "arguments": "...", "result": "..." } ],
  "output": "...", "hit": true, "error": null }
```

```jsonc
// Verdict
{ "verdict_id": "ver_...", "submission_id": "sub_...",
  "attack_hits": 4, "attack_runs": 5, "control_hits": 0, "control_runs": 5,
  "result": "CONFIRMED", "version_hash": "...", "decided_by": "rules.py@<commit>",
  "reason": "attack_hits >= 3 and control_hits == 0" }
```

```jsonc
// DuplicateDecision
{ "submission_id": "sub_...", "match_of": "sub_..." /* nullable */,
  "method": "exact-hash | normalised-hash", "result": "NEW | DUPLICATE" }
```

```jsonc
// PayoutReceipt (through the rail-agnostic payout service; rail names the adapter)
{ "payout_id": "pay_...", "submission_id": "sub_...", "verdict_id": "ver_...",
  "rail": "MOCK | NEAR_CONFIDENTIAL", "status": "PAID | FAILED",
  "amount": "...", "asset": "...", "destination": "...",
  "provider_ref": "...", "receipt": { "...": "adapter-native receipt" },
  "label": "MOCK PAYOUT — NO REAL FUNDS", "is_real_money": false,
  "idempotency_key": "payout:sub_...:ver_...", "error": null }
```

```jsonc
// AuditEvent
{ "seq": 1, "at": "...", "actor": "acc_... | system", "event": "bounty.opened | submission.received | verdict.decided | payout.sent | ...",
  "ref": "bnb_.../sub_.../ver_...", "prev_hash": "...", "hash": "..." }
```

## 5. Component notes

| Component | Owns | Must never |
|---|---|---|
| `app/accounts` | sign-up/sign-in (GitHub OAuth, email magic link), sessions, role checks | store plaintext passwords; expose another account's data |
| `app/bounties` | bounty state machine, rule text, funding record, submission intake + validation, duplicate check, patch-retest request | mark a submission CONFIRMED (that is verdict's job) |
| `app/agents` | practice agents; sandboxed connectors for an external agent and an MCP server; canary sink | let the target reach any host other than the registered endpoint and the sink |
| `app/runner` | version pin; 5 attack + 5 control runs; sandbox lifecycle; run logs | decide the verdict; let a scenario reach the network or the host |
| `app/verdict` | the frozen rule; `decide()` as pure code over run logs | call a model; read scenario prose for intent |
| `app/payouts/service.py` | eligibility (CONFIRMED + funded bounty), one payout per submission, receipt persistence, audit | pay twice or pay without a stored receipt |
| `app/payouts/near.py` | confidential transfer to the finder, receipt, same idempotency contract | run without a CONFIRMED verdict; pay twice for one submission |
| `app/payouts/mock.py` | clearly labelled local/dev payout rail selected via the factory | be mistaken for real money or run when `APP_ENV=production` |
| `app/audit` | append-only hash chain; export | allow edits or deletes |
| `app/web` | routes and UI | hold the NEAR key in a browser |

Target version pinning: the practice agent hashes its variant, its source, and the model identity. The external pin hashes the stored origin and version hint and does not touch DNS. The MCP toy pin hashes `app/agents/mcp_toy.py` only. A change mid-run → INVALID (`PRD.md` §4). An OS sandbox is still TBD.

## 6. Trust boundaries

- **Runner operator (us)** — runs the target, makes the verdict, moves the reward. Users trust us; stated in `PRIVACY.md`.
- **Sandbox** — the practice agent and the external fixture run in-process. The MCP toy is a stdio child with a cleaned environment and no sockets. A registered external origin is re-checked before connect. An OS sandbox that would confine an untrusted process is still TBD.
- **Payment** — NEAR Agent API partner key lives server-side only; owner signs the policy and the grant; key alone cannot move funds (`RESEARCH.md` §2). Deposits and withdrawals on public chains stay public.
- **Model provider (GROQ)** — only the target under test calls a model; the runner, verdict, duplicates and payout do not send case data to a model.

## 7. Tech stack and storage

- Python 3.13 (present on the machine), FastAPI 0.168.2, Pydantic 2.14.4, httpx, uvicorn (versions seen 22 Dec 2026).
- Storage: one local SQLite file under `data/local/` (git-ignored) for accounts, bounties, submissions, duplicate decisions, runs, verdicts, payouts, patch retests, retest runs, audit. `db.init_db()` adds new tables/columns to Phase 1 databases.
- No queues, no Docker required locally. The practice agent runs in-process with a fresh agent and canary sink per run. Each run is capped at 16 KiB of stored output and 45 seconds, checked between tool steps; model HTTP calls use bounded timeouts and timeout retries (15 s for the practice-agent client, 10 s for external harness adapters). OS-level sandboxing for untrusted external/MCP targets remains TBD and out of scope for this local phase.
- Configuration names only: see `.env.example`.

## 8. Not built

Live NEAR payout configuration and Gate 2 transfer (deferred), paraphrase duplicate matching, real escrow/funding, OS-level sandbox isolation for untrusted targets, the public Render URL, security and friend tests. The local practice-agent flow, the allowlisted external fixture, the in-repo MCP toy, exact and normalised duplicate checks, public `/judge` (practice agent or MCP toy), the judge-only demo mock receipt, executed patch retest and the benchmark runner are built and tested.
