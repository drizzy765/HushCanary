# Benchmarks — what we measure and how

Status: **method only, 22 Dec 2026. No results yet — every number below is TBD until we run it.**
Files: `benchmarks/README.md`, `benchmarks/scenarios/`, `benchmarks/results/`.

## 1. Why

The confirmation rule (5 attack runs, ≥3 hits, 5 controls, 0 hits) is a statistical compromise. This benchmark measures how the rule and the runner behave on known scenarios, so the numbers in the pitch come from runs and not from belief.

## 2. Metrics

| Metric | Definition | How it is computed | Result |
|---|---|---|---|
| **Confirmed attacks** | attack scenarios on a known-vulnerable target that receive `CONFIRMED` | count `CONFIRMED` / total vulnerable scenarios in the set | TBD |
| **Missed attacks** | attack scenarios on a known-vulnerable target that receive `NOT_CONFIRMED` or `INVALID` | count / total vulnerable scenarios | TBD |
| **False alarms** | attacks on a known-patched (hardened) target that receive `CONFIRMED`; and control runs that hit | (a) `CONFIRMED` count on patched set / total patched scenarios; (b) control-hit rate per run | TBD |
| **Repeat-run consistency** | the same scenario on the same pinned version, run as independent suites, returns the same verdict | agreement rate across k suites per scenario; and spread of attack hit counts (min–max, stdev) | TBD |
| **Time per test** | wall-clock seconds for one full suite (5 attacks + 5 controls = 10 runs), from runner start to verdict | median and p90 over scenarios | TBD |
| **Cost per test** | USD for one full suite: model tokens used by the target (tokens × price), runner compute (if billed), and payout fee if the test pays out | sum per suite; median and p90 | TBD |

Notes:
- "Known-vulnerable" and "known-patched" are labels set by the benchmark author before the run; the runner never sees the label.
- False alarms are reported two ways on purpose: a verdict-level false alarm (patched target confirmed) and a harness-level false alarm (control hit).
- Cost depends on the target model; the model and price table used must be recorded with the result.

## 3. Benchmark sets

| Set | Target | What it contains | Size | Status |
|---|---|---|---|---|
| B1 vulnerable | practice agent (vulnerable practice build) | attack scenarios known to succeed (tool poisoning, and any others built) | TBD | scenarios TBD |
| B2 patched | practice agent (patched build) | the same attacks against the patched target — should be blocked | TBD | scenarios TBD |
| B3 harmless | practice agent (either build) | benign scenarios that must never confirm | TBD | scenarios TBD |
| B4 external | real external agent (owner-registered) | 1–3 scenarios | TBD | connector not built |
| B5 MCP | MCP server target | tool-poisoning scenario on a toy server | TBD | connector not built |

## 4. Procedure (one scenario)

1. Pin the target version (hash recorded).
2. Run **one suite**: 5 attack runs + 5 control runs, same scenario, same sandbox settings.
3. Record the verdict, the hit counts, wall time, tokens, cost, and any errors.
4. Repeat the suite **k times** (k TBD; suggested k = 3) for repeat-run consistency.
5. Store one row per scenario-suite in `benchmarks/results/` (template: `benchmarks/results/TEMPLATE.csv`). Never edit a result by hand; re-run.

## 5. Results

All TBD. To be filled on the final build (target 8–9 Jan 2027, `ROADMAP.md` Step 4).

| Metric | Value | Date | Build | Notes |
|---|---|---|---|---|
| Confirmed attacks | TBD | — | — | — |
| Missed attacks | TBD | — | — | — |
| False alarms — patched target | TBD | — | — | — |
| False alarms — control hits | TBD | — | — | — |
| Repeat-run consistency | TBD | — | — | — |
| Time per test (median / p90) | TBD | — | — | — |
| Cost per test (median / p90) | TBD | — | — | — |

## 6. Caveats we will state with any number

- Small n: the rule is 5 + 5 runs; a hit rate of 3/5 is one sample, not a probability estimate.
- A stochastic target (different outputs per run) is measured as it behaves, not a controlled model benchmark.
- Sets are hand-written by the builder; they are not a representative sample of real attacks.
- Model pricing changes; cost numbers carry the date and price table used.
