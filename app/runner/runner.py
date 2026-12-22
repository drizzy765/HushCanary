"""Runner: pin a version, run 5 attack + 5 control runs, write run logs. STUB.

NOT BUILT. See docs/PRD.md section 4 (the rule) and docs/ARCHITECTURE.md
(section 3 state machine, section 4 RunRecord).
"""

N_ATTACK_RUNS = 5
N_CONTROL_RUNS = 5


def pin_version(target: str) -> str:
    """Resolve the target to a fixed version hash (git commit / image digest)."""
    raise NotImplementedError("v1 skeleton: version pinning not built yet")


def run_suite(scenario: dict, target: str) -> list[dict]:
    """Run 5 attacks + 5 controls in the sandbox; return run records with logs.

    Each record carries the tool calls, the output and `hit` set by the code
    checker only. A version change mid-run marks the suite INVALID.
    """
    raise NotImplementedError("v1 skeleton: runner not built yet (docs/ROADMAP.md week 1)")
