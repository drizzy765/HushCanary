# Phase 2 Plan — Prove a tiny real NEAR confidential transfer (Gate 2)

Approved 23 Dec 2026. Full plan text was provided in the approval turn; summary:
- Branch base: `main` after PR #1 merged (`phase-2-gate-2`).
- Decisions: local Node owner-signing helper (full-access key file outside repo);
  second agent wallet as recipient; asset/amount chosen at runtime from `/v1/tokens`
  under a hard `NEAR_PHASE2_MAX_ATOMIC` cap; user sends deposit manually.
- Phase A (offline): near_phase2 client, state store, policy builders, staged CLI,
  Node NEP-366/NEP-413 signer + offline tests, runbook, env scaffolding.
- Phase B (live, needs owner key + funds): preflight → create recipient B + funded A
  → issue grant → deposit + wait → confidential transfer A→B → receipt → answer
  PRIVACY §5 questions (policy plaintext? finder payout path).
- Phase C: update docs/evidence and open PR.

Gate 2: one recorded real confidential transfer, its receipt, amount, and yes/no on
"can a new finder be paid privately". If it fails, stop feature work and fix it.
