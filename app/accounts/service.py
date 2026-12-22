"""Owner and finder accounts, sessions, role checks. STUB.

Sign-in method is TBD (docs/PRD.md Q1). Never store plaintext passwords; never
log session tokens.
"""


def create_account(role: str, display_name: str) -> dict:
    """Create an owner or finder account. STUB."""
    raise NotImplementedError("skeleton: accounts not built yet (docs/ROADMAP.md Step 1)")


def authenticate(credentials: dict) -> dict:
    """Sign in and return a session. STUB."""
    raise NotImplementedError("skeleton: accounts not built yet (docs/ROADMAP.md Step 1)")


def require_role(account: dict, role: str) -> None:
    """Raise if the account does not hold the required role. STUB."""
    raise NotImplementedError("skeleton: accounts not built yet (docs/ROADMAP.md Step 1)")
