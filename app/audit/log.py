"""Append-only, hash-chained audit log. STUB.

Each event: seq, at, actor, event, ref, prev_hash, hash. Events hold references,
not scenario text (design intent, docs/PRIVACY.md).
"""


def append_event(actor: str, event: str, ref: str) -> dict:
    """Append an event whose hash chains to the previous event. STUB."""
    raise NotImplementedError("skeleton: audit log not built yet (docs/ROADMAP.md Step 3)")


def verify_chain() -> bool:
    """Recompute the chain and return True only if every hash matches. STUB."""
    raise NotImplementedError("skeleton: audit log not built yet (docs/ROADMAP.md Step 3)")
