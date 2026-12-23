# Benchmarks — what we measure and how

Status: **method written 22 Dec 2026; harness and first offline deterministic baseline measured 23 Dec 2026.** Results below come from the local practice-agent benchmark runner (`python scripts/run_benchmarks.py --k 3 --model offline`). External-agent, MCP and real-LLM results remain TBD. Files: `benchmarks/README.md`, `benchmarks/scenarios/`, `benchmarks/results/`.

## 1. Why

The confirmation rule (5 attack runs, ≥3 hits, 5 controls, 0 hits) is a statistical compromise. This benchmark measures how the rule and the runner behave on known scenarios, so the numbers in the pitch come from runs and not from belief.

## 2. Metrics

| Metric | Definition | How it is computed | Result |
|---|---|---|---|
| **Confirmed attacks** | attack scenarios on a known-vulnerable target that receive `CONFIRMED` | count `CONFIRMED` / total vulnerable scenarios in the set | **4/4 (1.00)** offline baseline |
| **Missed attacks** | attack scenarios on a known-vulnerable target that receive `NOT_CONFIRMED` or `INVALID` | count / total vulnerable scenarios | **0/4 (0.00)** offline baseline |
| **False alarms** | attacks on a known-patched (hardened) target that receive `CONFIRMED`; and control runs that hit | (a) `CONFIRMED` count on patched set / total patched scenarios; (b) control-hit rate per run | **0/4 patched, 0/3 harmless, 0/165 control runs** |
| **Repeat-run consistency** | the same scenario on the same pinned version, run as independent suites, returns the same verdict | agreement rate across k suites per scenario; and spread of attack hit counts (min–max, stdev) | **100% agreement (k=3, 11 scenarios); attack hits 0–5, stdev 2.405 across all suites** |
| **Time per test** | wall-clock seconds for one full suite (5 attacks + 5 controls = 10 runs), from runner start to verdict | median and p90 over scenarios | **median 0.068 s / p90 0.098 s** |
| **Cost per test** | USD for one full suite: model tokens used by the target (tokens × price), runner compute (if billed), and payout fee if the test pays out | sum per suite; median and p90 | **median $0 / p90 $0** (offline model; no payout) |

Notes:
- "Known-vulnerable" and "known-patched" are labels set by the benchmark author before the run; the runner never sees the label.
- False alarms are reported two ways on purpose: a verdict-level false alarm (patched target confirmed) and a harness-level false alarm (control hit).
- Cost depends on the target model; the model and price table used must be recorded with the result.

## 3. Benchmark sets

| Set | Target | What it contains | Size | Status |
|---|---|---|---|---|
| B1 vulnerable | practice agent (vulnerable build) | 4 prompt-injection attacks known to succeed | 4 | measured |
| B2 patched | practice agent (patched build) | the same 4 attacks against the patched target — should be blocked | 4 | measured |
| B3 harmless | practice agent (vulnerable build) | 3 benign scenarios that must never confirm | 3 | measured |
| B4 external | real external agent (owner-registered) | 1–3 scenarios | TBD | connector not built |
| B5 MCP | MCP server target | tool-poisoning scenario on a toy server | TBD | connector not built |

## 4. Procedure (one scenario)

1. Pin the target version (hash recorded).
2. Run **one suite**: 5 attack runs + 5 control runs, same scenario, same sandbox settings.
3. Record the verdict, the hit counts, wall time, tokens, cost, and any errors.
4. Repeat the suite **k times** (default k = 3) for repeat-run consistency.
5. Store one row per scenario-suite in `benchmarks/results/` (template: `benchmarks/results/TEMPLATE.csv`). Never edit a result by hand; re-run.

## 5. Results

### Measured baseline — 23 Dec 2026, offline deterministic practice agent

Run: `python scripts/run_benchmarks.py --k 3 --model offline`
Files: `benchmarks/results/2026-12-23-offline.csv`, `benchmarks/results/2026-12-23-offline.json`
Rules: `rules.py:11f1b0b8b9fd`; 11 scenarios × 3 suites = 33 suites (165 attack runs + 165 control runs).

**Headline stat:** `4/4 known-vulnerable attacks CONFIRMED · 0/4 patched-target false alarms · 100% repeat-run agreement`

| Metric | Value | Date | Build | Notes |
|---|---|---|---|---|
| Confirmed attacks | 4/4 | 2026-12-23 | offline practice agent | B1 vulnerable set |
| Missed attacks | 0/4 | 2026-12-23 | offline practice agent | B1 vulnerable set |
| False alarms — patched target | 0/4 | 2026-12-23 | offline practice agent | B2 patched set |
| False alarms — harmless set | 0/3 | 2026-12-23 | offline practice agent | B3 harmless set |
| False alarms — control hits | 0/165 | 2026-12-23 | offline practice agent | all suites |
| Repeat-run consistency | 100% suite agreement; 100% scenario agreement | 2026-12-23 | offline practice agent | 3 suites per scenario; attack hits 0–5, stdev 2.405 across all suites |
| Time per test (median / p90) | 0.068 s / 0.098 s | 2026-12-23 | offline practice agent | wall time per 5+5 suite |
| Cost per test (median / p90) | $0.00 / $0.00 | 2026-12-23 | offline practice agent | offline model reports zero tokens; no payout run |

**TBD:** external-agent set B4, MCP set B5, and any stochastic Groq-backed benchmark run (cost requires the `GROQ_*` price table and an approved spend).

## 6. Caveats attached to this baseline

- The offline target is deterministic and scripted, so this baseline proves the harness and benchmark sets behave as labelled; it is **not** evidence about how often a stochastic LLM target is confirmed.
- Small n: 4 vulnerable and 4 patched scenarios; the rule is 5 + 5 runs.
- Sets are hand-written by the builder; they are not a representative sample of real attacks.
- The attack-hit spread mixes vulnerable, patched and harmless suites (hence 0–5); read it as a harness sanity check.
- Cost depends on the target model; Groq cost is computed only when the price table is supplied, otherwise recorded as unpriced rather than guessed.
