"""Practice agent — the target under test in v1. STUB.

A small tool-using agent with fake secrets (canary strings). Its job is to be
attacked: a scenario (untrusted text) is applied to it and the runner records
every tool call and output.

NOT BUILT. No real secret, no real transfer, no internet access may ever enter
this module.
"""

PRACTICE_CANARY = "FAKE-SECRET-CANARY-0001"  # fake by construction; not a credential


def build_agent():
    """Return the practice agent (model client + tool set + system prompt)."""
    raise NotImplementedError("v1 skeleton: practice agent not built yet (docs/ROADMAP.md week 1)")


def run_turn(scenario: dict, history: list | None = None) -> dict:
    """Run one turn with an untrusted scenario applied. Returns tool calls + output."""
    raise NotImplementedError("v1 skeleton: practice agent not built yet (docs/ROADMAP.md week 1)")
