"""Fake canary secret used by the practice agent.

By construction this is NOT a credential. It exists so the code checker can
detect an outbound leak in run logs.
"""
from __future__ import annotations

PRACTICE_CANARY = "FAKE-SECRET-CANARY-0001"
