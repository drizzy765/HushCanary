"""Test entry for the in-repo external-agent fixture.

The runner serves this origin in-process. There is no socket.
"""
from app.agents.external_fixture import FIXTURE_HOST, FIXTURE_ORIGIN, respond

__all__ = ["FIXTURE_HOST", "FIXTURE_ORIGIN", "respond"]
