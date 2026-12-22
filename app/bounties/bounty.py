"""Bounty lifecycle, funding record, submissions, duplicate checks, patch retest. STUB.

States are in docs/ARCHITECTURE.md section 3. The owner pre-funds and accepts
the fixed rule before any submission exists (docs/PRD.md section 3-4).
"""


def create_bounty(owner_id: str, target: dict, reward: dict, scope: str) -> dict:
    """Create a DRAFT bounty with the accepted rule text. STUB."""
    raise NotImplementedError("skeleton: bounties not built yet (docs/ROADMAP.md Step 1)")


def fund_bounty(bounty_id: str) -> dict:
    """Mark the reward funded/held and move the bounty to OPEN. STUB."""
    raise NotImplementedError("skeleton: bounty funding not built yet (docs/ROADMAP.md Step 3)")


def submit_attack(bounty_id: str, finder_id: str, scenario: dict) -> dict:
    """Accept a private attack submission (validated as untrusted data). STUB."""
    raise NotImplementedError("skeleton: submissions not built yet (docs/ROADMAP.md Step 1)")


def check_duplicate(submission_id: str) -> dict:
    """Exact hash, then normalised hash; first CONFIRMED per pinned version wins. STUB."""
    raise NotImplementedError("skeleton: duplicate checks not built yet (docs/ROADMAP.md Step 3)")


def request_patch_retest(bounty_id: str, patched_version: str) -> dict:
    """Queue the same attack against the patched target version. STUB."""
    raise NotImplementedError("skeleton: patch retest not built yet (docs/ROADMAP.md Step 3)")
