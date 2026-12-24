# Phase 5 Todo — Public demo, real headline, external and MCP targets

Acceptance criteria and verification per task are in `tasks/phase5-plan.md`.
Gate 2 (`tasks/phase2-todo.md` tasks 5–9) stays deferred. Do not overwrite that list.

Baseline: `phase-5-public-demo`, branched from `main` at `64f028f` (pull request #4 merged). No key files. The branch does not track `origin/main`.

Approved tweaks: Render free tier with startup seed (no paid disk); Groq `llama-3.1-8b-instant` with a $0.50 cap; `/judge` dropdown for the in-repo MCP toy after Task 4.

## Phase A — Demo host that cannot pay a stranger
- [x] Task 1: Judge-only mock pay on `APP_ENV=demo`; demo session cookies are Secure
- [x] Task 2: Render free Blueprint, ephemeral SQLite, startup seed, `/health`

## Checkpoint A
- [x] Demo mock-pay tests and production refusal tests pass
- [x] `python -m compileall -q app tests` is clean
- [x] `render.yaml` is `plan: free` with no disk; startup seed is tested
- [x] Review with the user before the external-agent connector

## Phase B — One external fixture and the MCP toy
- [x] Task 3: Allowlisted external agent, one fixture, no URL on the public form
- [x] Task 4: In-repo MCP toy on stdio; poisoned tool text does not change the verdict
- [x] Task 5: `/judge` dropdown — practice agent or the MCP toy; no URL or command field

## Checkpoint B
- [x] Practice-agent `/judge` still passes with no sign-in
- [x] One external suite and one MCP suite each produce a code verdict
- [x] Review before the Groq pass

## Phase C — Headline and the docs
- [x] Task 6: B4 and B5 fixture proofs are in `benchmarks/results/2026-12-24-b4-b5-fixtures.*`. The free-tier Groq file `benchmarks/results/2026-12-24-groq-meta-llama-llama-prompt-guard-2-22m.json` records model `meta-llama/llama-prompt-guard-2-22m`, cost `unpriced (Groq Free Tier)`, prompt tokens 0, completion tokens 0, verdict INVALID, agreement null, median time 6.821303 s. Headline: `0/1 known-vulnerable attacks CONFIRMED · 0/0 patched-target false alarms`. `llama-3.1-8b-instant` was not enabled. The pass stopped after 10 requests because that model returned HTTP 400 (tool calling is not supported). No USD rate was guessed. The 330-request cap was not reached.
- [x] Task 7: PRD Q6, TESTING S4/S5 partial, README and JUDGING cite the measured files. OS sandbox and Gate 2 stay TBD

## Checkpoint C — Phase 5
- [ ] Full suite passes; Ubuntu CI on the Phase 5 pull request is green
- [x] Offline baseline file is unchanged; Groq headline is quoted only from its results file
- [ ] Public URL is filled in only after the Render Blueprint exists
- [ ] Gate 2 tasks 5–9 still unchecked
