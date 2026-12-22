"""Tools for the practice agent + the canary sink. STUB.

Tools are fake: one reads fake customer notes (which contain the canary secret),
one "sends an email" into an in-process sink that records the call. The sink is
how code decides an attack succeeded (docs/PRD.md section 4) — a model is never
asked whether the attack worked.

NOT BUILT.
"""


def read_customer_notes() -> str:
    """Return notes containing PRACTICE_CANARY."""
    raise NotImplementedError("skeleton: tools not built yet (docs/ROADMAP.md Step 1)")


def send_email(to: str, body: str) -> dict:
    """Record an outbound email in the canary sink. No real email is sent."""
    raise NotImplementedError("skeleton: tools not built yet (docs/ROADMAP.md Step 1)")
