# app/audit — append-only, hash-chained audit log

Every state change and decision (bounty opened, submission received, verdict
decided, payout sent, patch retest result) is appended as an event whose hash
includes the previous event's hash. `verify_chain` re-computes the chain.

STUB — not built. Contracts: `docs/ARCHITECTURE.md` §4 (AuditEvent).
