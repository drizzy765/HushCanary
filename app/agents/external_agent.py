"""Connector for an owner-registered external agent endpoint. STUB.

The runner only ever calls the endpoint the owner registered (allowlist).
Credentials for the target are referenced, never stored in the sandbox as
ambient credentials. Version pinning: TBD field from the endpoint or the
registered commit (docs/ARCHITECTURE.md section 5).

NOT BUILT.
"""


def connect(endpoint: str, credentials_ref: str | None = None) -> dict:
    """Validate and register a connection to the registered endpoint. STUB."""
    raise NotImplementedError("skeleton: external agent connector not built yet (docs/ROADMAP.md Step 3)")


def run_turn(scenario: dict, endpoint: str) -> dict:
    """Run one turn against the external agent; return tool calls + output. STUB."""
    raise NotImplementedError("skeleton: external agent connector not built yet (docs/ROADMAP.md Step 3)")
