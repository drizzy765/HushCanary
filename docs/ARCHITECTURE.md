# Architecture — HushCanary (full product)

Status: Phase 1 built 22 Dec 2026 on the practice agent (test funds only). Duplicate checks, real funding/payout (`near.py`), patch-retest execution, external agent and MCP connectors remain stubs. No real money is moved.

## 1. Overview

HushCanary runs an attack, decides by code, pays privately, and leaves a public-to-the-owner record. The full product adds who may act (accounts), what is paid for (bounties + funding), what is admitted (submissions + duplicates), what is tested (practice agents, external agents, MCP servers), what is proven after the fix (patch retest), and what is remembered (audit log).

| Component | Directory | Job | State (22 Dec 2026) |
|---|---|---|---|
| Accounts | `app/accounts/` | owner and finder accounts, sessions | built: GitHub OAuth + email magic link, opaque sessions, role checks |
| Bounties | `app/bounties/` | create/fund a bounty, accept submissions, duplicate check, patch-retest request | built Phase 1: create, TEST_HELD funding, submissions, patch-retest request stub; duplicate check Phase 3 |
| Targets | `app/agents/` | practice agents (ours), external agent connector, MCP server connector | practice agent built; external/MCP stubs |
| Runner | `app/runner/` | pin a target version; 5 attacks + 5 controls in a sandbox; run logs | built for practice agent (in-process, fresh sink per run) |
| Verdict | `app/verdict/` | frozen rule, decided by code; no AI | built: `decide()` + code hit checker |
| Payouts | `app/payouts/` | `near.py` = product payout (NEAR Confidential Intents); `mock.py` = automated tests only | stubs |
| Audit | `app/audit/` | append-only, hash-chained log of state changes and decisions | built: SQLite hash chain + verify + export |
| Web | `app/web/` | minimal UI + API routes | built Phase 1 UI + JSON API |
| App | `app/main.py`, `app/config.py` | FastAPI app, env var names | Phase 1 app (`/health` reports `phase1`) |
| Benchmarks | `benchmarks/` | scenario sets + results template; measured by `docs/BENCHMARKS.md` | method only; results TBD |
| Tests | `tests/` | skeleton tests now; feature, security and friend tests TBD | one test file, runs |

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
// PayoutReceipt (product rail; a separate MOCK receipt exists for tests only)
{ "payout_id": "pay_...", "verdict_id": "ver_...", "rail": "NEAR_CONFIDENTIAL",
  "amount": "...", "asset": "...", "finder_account": "...", "receipt": { "...": "as returned by NEAR Agent API" },
  "idempotency_key": "...", "status": "PAID | FAILED" }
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
| `app/payouts/near.py` | confidential transfer to the finder, receipt, idempotency | run without a CONFIRMED verdict; pay twice for one submission |
| `app/payouts/mock.py` | test double for automated tests only | be imported by product routes |
| `app/audit` | append-only hash chain; export | allow edits or deletes |
| `app/web` | routes and UI | hold the NEAR key in a browser |

Target version pinning: practice agent → image digest; external agent → version returned by the owner-registered endpoint (TBD field) or the registered git commit of the agent; MCP server → package version / git commit / server-reported version (TBD). A change mid-run → INVALID (`PRD.md` §4).

## 6. Trust boundaries

- **Runner operator (us)** — runs the target, makes the verdict, moves the reward. Users trust us; stated in `PRIVACY.md`.
- **Sandbox** — untrusted scenario content and untrusted MCP servers run here, not on the host; no egress except the canary sink and the registered endpoint.
- **Payment** — NEAR Agent API partner key lives server-side only; owner signs the policy and the grant; key alone cannot move funds (`RESEARCH.md` §2). Deposits and withdrawals on public chains stay public.
- **Model provider (GROQ)** — only the target under test calls a model; the runner, verdict, duplicates and payout do not send case data to a model.

## 7. Tech stack and storage

- Python 3.13 (present on the machine), FastAPI 0.168.2, Pydantic 2.14.4, httpx, uvicorn (versions seen 22 Dec 2026).
- Storage: one local SQLite file under `data/local/` (git-ignored) for accounts, bounties, submissions, runs, verdicts, duplicates, payouts, audit — table design TBD.
- No queues, no Docker required for the skeleton. Sandbox mechanism for the product: TBD (container/VM or process isolation with network denial).
- Configuration names only: see `.env.example`.

## 8. Not built

Everything listed above as stub or TBD. The only executable path is `/health`, the placeholder home page, and 501 responses.
