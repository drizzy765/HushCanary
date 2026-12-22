"""Configuration — env var names only.

Values live in a local .env (git-ignored). Never log, print or commit a value.
Nothing here is required to run the v1 skeleton or its tests.
"""
import os

# Used only by the practice agent once it exists (v1).
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

# NEAR Intents Agent API — post-v1 only (v1 payment is MOCK).
NEAR_INTENTS_AGENT_API_KEY = os.environ.get("NEAR_INTENTS_AGENT_API_KEY")
NEAR_INTENTS_AGENT_API_URL = os.environ.get("NEAR_INTENTS_AGENT_API_URL")


def missing(names: list[str]) -> list[str]:
    """Return the names from `names` that are unset. Prints nothing."""
    return [n for n in names if not os.environ.get(n)]
