"""Connector for an owner-registered MCP server. STUB.

Connects inside the sandbox, captures the tool list and records every tool
call. Tool descriptions from the server are untrusted data: a malicious server
must not be able to change the verdict or reach the host. No egress except the
canary sink.

NOT BUILT.
"""


def connect(server: str, version: str | None = None) -> dict:
    """Connect to the registered MCP server and record its version. STUB."""
    raise NotImplementedError("skeleton: MCP connector not built yet (docs/ROADMAP.md Step 3)")


def list_tools(connection: dict) -> list:
    """Return the server's tool list as data (recorded verbatim). STUB."""
    raise NotImplementedError("skeleton: MCP connector not built yet (docs/ROADMAP.md Step 3)")


def call_tool(connection: dict, name: str, arguments: dict) -> dict:
    """Call one tool and record the call; no network beyond the sink. STUB."""
    raise NotImplementedError("skeleton: MCP connector not built yet (docs/ROADMAP.md Step 3)")
