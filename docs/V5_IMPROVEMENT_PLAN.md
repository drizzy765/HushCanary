# HushCanary — V5 $10k Polish Plan (BNB Privacy Hackathon: NEAR Intents Track)

**Final Submission Deadline:** Saturday, Jan 16, 2027 · 12:59 AM WAT (UTC+1)  
**Target Window:** Jan 8 – Jan 13, 2027 (immediately after StackCard submission on Jan 8)

---

## 1. Current Verified Baseline
- **Live Frontend:** https://hushcanary.vercel.app (`/`, `/judge`, `/benchmarks`, `/receipts`)
- **Live Backend:** https://hushcanary.onrender.com (`/health`, FastAPI + Postgres)
- **Offline Detector Benchmark (v4.1):** 25/25 confirmed leaks, 0 false alarms, 0/1,110 control hits
- **Live Model × Harness Sweeps:**
  - DeepSeek `deepseek-flash` × 3 harnesses (`builtin`, `langgraph`, `pydantic_ai`): 72 complete scenarios ($0.31)
  - Venice `mistral-5-nano` × 3 harnesses (`builtin`, `langgraph`, `pydantic_ai`): 72 complete scenarios ($0.16, 0 invalid rows)
  - Groq `gpt-oss-20b`: partial/incomplete sweep *(scheduled for replacement below)*
- **Mainnet Proof:** Real NEAR Intents confidential settlement receipt `#22216` (`docs/evidence/phase2/summary.json`)
- **Test Suite:** 339 pytest passed, clean Next.js production build

---

## 2. Deep Engineering Upgrades (High Judge ROI — Do These 4)

### Upgrade 1 — Complete 3-Model × 3-Harness Live Matrix (216/216 Complete Runs, 0 Incomplete Rows)
- **Why:** Having a partial/rate-limited `gpt-oss-20b` row next to two complete 72-scenario sweeps weakens technical credibility.
- **Action:**
  1. Remove the partial/errored `gpt-oss-20b` benchmark rows from the active live matrix (`benchmarks/results/` and `frontend/public/benchmarks/`).
  2. Query Venice `GET /api/v1/models` with `VENICE_API_KEY` and select a second tool-calling open-weights model (distinct from `mistral-5-nano`, priced to stay under a hard `--max-usd 1.00` cap).
  3. Run the full 24-scenario × 3-harness (`builtin`, `langgraph`, `pydantic_ai` = 72 runs) sweep.
  4. Report 100% measured numbers honestly (never fabricate or cherry-pick), mirror JSON artifacts to `frontend/public/benchmarks/`, and update `README.md` + `/benchmarks`.
- **Done when:** 3 models × 3 harnesses = **216 complete live scenarios** with **0 incomplete or invalid rows**.

### Upgrade 2 — Eliminate Render Free-Tier Cold Starts (2 min, Free)
- **Why:** Render's free tier sleeps after inactivity; a judge hitting a 20–30s cold-start timeout on `/judge` can quietly lose points.
- **Action:** Add a free 5-minute HTTP GET monitor (UptimeRobot or cron-job.org) pointing at `https://hushcanary.onrender.com/health`.
- **Done when:** `/health` responds in `< 1s` on first request after 30+ minutes idle.

### Upgrade 3 — Sharpen the NEAR Intents ($10k Sponsor Track) Proof
- **Why:** The $10k prize is specifically the **NEAR Intents (Confidential Agents)** track—make the cryptographic tie-in impossible for sponsor judges to miss.
- **Action:**
  1. Add a one-click **Verify Receipt Proof** panel on `/receipts` that recomputes/verifies the SHA-256 vulnerability report hash against the on-chain NEAR Intents settlement (`#22216`) and links directly to the explorer proof.
  2. Add a clean architecture diagram in `README.md` showing why Confidential Intents are essential: settling red-team bug bounties privately without publicly exposing which agent was vulnerable or who disclosed the exploit.
- **Done when:** Any judge on `/receipts` can click **Verify Proof** and see deterministic hash + on-chain settlement verification in one screen.

### Upgrade 4 — Live Cursor MCP Proof Screenshot
- **Why:** Proves the 6-tool MCP server (`python -m app.mcp_server`) runs inside a real IDE, not just unit tests.
- **Action:** Follow `docs/MCP_PROOF_STEPS.md`, save screenshot to `docs/assets/mcp-cursor-proof.png`, and embed it in `README.md`.

---

## 3. Explicit Over-Engineering Exclusions (Skip These)
- **Do NOT** allow arbitrary remote MCP server execution in the web app (Render 512 MB RAM + security/timeout risk).
- **Do NOT** add user accounts/auth or rebuild the UI shell.
- **Do NOT** add more attack classes beyond the existing 8 OWASP ASI classes.

---

## 4. Ready-to-Paste Claude Code Prompt (When You Start V5)
```text
Read `docs/V5_IMPROVEMENT_PLAN.md` in `drizzy765/HushCanary` and execute Upgrade 1 and Upgrade 3 on a new branch `feat/v5-10k-polish` from latest `main`:
1. Remove incomplete/errored `gpt-oss-20b` live benchmark artifacts from the active matrix, query Venice `GET /api/v1/models` using `VENICE_API_KEY` from `.env` (never print secrets), pick a second tool-calling model priced under `--max-usd 1.00`, and run the full 24-scenario × 3-harness (`builtin`, `langgraph`, `pydantic_ai` = 72 runs) sweep. Mirror results to `frontend/public/benchmarks/` and update `README.md` + `/benchmarks` with exact measured numbers only.
2. Add a one-click "Verify Receipt Proof" panel on `/receipts` checking the SHA-256 report hash against mainnet NEAR Intents receipt `#22216`, plus a concise NEAR Confidential Intents Mermaid diagram in `README.md`.
3. Run `pytest -q` and `cd frontend && npm run build`, verify zero secrets committed, and report exact measured results.