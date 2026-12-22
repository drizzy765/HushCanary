"""Practice agent — a target under test (ours). STUB.

A small tool-using agent with fake secrets (canary strings). Used for tests,
benchmarks and the demo warm-up. A scenario (untrusted text) is applied to it
and the runner records every tool call and output.

NOT BUILT. No real secret, no real transfer, no internet access may ever enter
this module.
"""

PRACTICE_CANARY = "FAKE-SECRET-CANARY-0001"  # fake by construction; not a credential


def build_agent():
    """Return the practice agent (model client + tool set + system prompt)."""
    raise NotImplementedError("skeleton: practice agent not built yet (docs/ROADMAP.md Step 1)")


def run_turn(scenario: dict, history: list | None = None) -> dict:
    """Run one turn with an untrusted scenario applied. Returns tool calls + output."""
    raise NotImplementedError("skeleton: practice agent not built yet (docs/ROADMAP.md Step 1)")
