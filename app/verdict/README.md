# app/verdict — the rule, decided by code

Holds the frozen confirmation rule (5 attack runs, confirm at ≥3 hits, 5 control
runs, 0 control hits; anything else is INVALID) and, once built, the pure
`decide()` that reads run logs and returns a verdict.

**No model ever judges.** A model may only sit inside the target being attacked.
Right now only the constants exist; `decide()` raises NotImplementedError.
