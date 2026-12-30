"""Shared test helpers: isolated temp SQLite DB and environment per test."""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
from pathlib import Path

from app import db

_ENV_KEYS = (
    "HUSHCANARY_DB_PATH",
    "MAGIC_LINK_DEV_OUTBOX",
    "APP_BASE_URL",
    "PRACTICE_AGENT_MODEL",
    "GROQ_MODEL",
    "GROQ_API_KEY",
    "GROQ_INPUT_USD_PER_MTOK",
    "GROQ_OUTPUT_USD_PER_MTOK",
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_INPUT_USD_PER_MTOK",
    "DEEPSEEK_OUTPUT_USD_PER_MTOK",
    "APP_ENV",
    "PAYOUT_RAIL",
    "DEMO_TRUST_PROXY",
    "RENDER_EXTERNAL_URL",
    "SESSION_SECRET",
    "DATABASE_URL",
    "EXTERNAL_AGENT_ALLOWLIST",
    "EXTERNAL_AGENT_ALLOW_LOCAL_HTTP",
    "SESSION_COOKIE_SECURE",
    "CORS_ORIGINS",
    "FRONTEND_URL",
    "GITHUB_CLIENT_ID",
    "GITHUB_CLIENT_SECRET",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "SMTP_FROM",
    "NEAR_INTENTS_AGENT_API_KEY",
    "NEAR_INTENTS_AGENT_API_URL",
    "NEAR_PAYOUT_AGENT_ID",
    "NEAR_PAYOUT_GRANT_TOKEN",
    "NEAR_PAYOUT_ASSET_ID",
    "NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC",
    "NEAR_PAYOUT_MAX_ATOMIC",
    "NEAR_PAYOUT_POLL_TIMEOUT_S",
    "NEAR_OWNER_ACCOUNT_ID",
    "NEAR_OWNER_KEY_PATH",
    "NEAR_RPC_URL",
    "NEAR_PHASE2_MAX_ATOMIC",
    "NEAR_PHASE2_STATE_DIR",
)


@contextlib.contextmanager
def temp_db_env(prefix: str = "hushcanary-test-"):
    saved = {key: os.environ.get(key) for key in _ENV_KEYS}
    with tempfile.TemporaryDirectory(prefix=prefix) as tmp:
        os.environ["HUSHCANARY_DB_PATH"] = os.path.join(tmp, "test.db")
        os.environ["MAGIC_LINK_DEV_OUTBOX"] = "1"
        os.environ["PRACTICE_AGENT_MODEL"] = "offline"
        os.environ["APP_BASE_URL"] = "http://testserver"
        os.environ["SESSION_SECRET"] = "test-session-secret"
        db.init_db()
        try:
            yield Path(tmp)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def read_outbox(tmp: Path) -> list[dict]:
    path = tmp / "dev_outbox.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def last_magic_link(tmp: Path) -> str:
    entries = read_outbox(tmp)
    assert entries, "no magic link in dev outbox"
    return entries[-1]["link"]
