# Phase 2 Todo — Gate 2

## Phase A — offline build (no network, no money)
- [x] Task 1: branch, runbook, env scaffolding (`.env.example`, `.gitignore`, docs)
- [x] Task 2: Agent API Python client + local state store (`scripts/near_phase2/client.py`, `state.py`)
- [x] Task 3: Node owner-signing helper (`sign_intent.mjs`, offline tests)
- [x] Task 4: staged CLI with safety guards (`flow.py`, policy builders, mocked tests)
- [x] Tests pass offline: 120 tests (104 Phase 1 + 16 Phase 2), node signer tests OK

## Phase B — live Gate 2 (needs owner key + user-funded deposit)
- [ ] Task 5: preflight, owner-signed agent B + A, policy APPLIED, grant issued
- [ ] Task 6: deposit address created; user sends tiny amount; balance confirmed
- [ ] Task 7: confidential transfer A→B SUCCESS; receipt saved; B balance confirmed
- [ ] Task 8: answer PRIVACY §5 (on-chain policy plaintext?; finder payout path)

## Phase C — docs + PR
- [ ] Task 9: update README/PRIVACY/RESEARCH/JUDGING/ROADMAP + evidence; open PR
