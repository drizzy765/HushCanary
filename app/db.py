"""SQLite storage for HushCanary Phase 1.

One local SQLite file (path from HUSHCANARY_DB_PATH, default
data/local/hushcanary.db, git-ignored). Connections use foreign keys and WAL;
every helper can join a caller's open transaction by passing `conn`.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK (role IN ('owner', 'finder')),
    display_name TEXT NOT NULL,
    email TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS account_identities (
    provider TEXT NOT NULL CHECK (provider IN ('github', 'email')),
    subject TEXT NOT NULL,
    email TEXT,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    created_at TEXT NOT NULL,
    PRIMARY KEY (provider, subject)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    csrf_token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT
);

CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('magic_link', 'github_state')),
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pending_signups (
    token_hash TEXT PRIMARY KEY,
    provider TEXT NOT NULL CHECK (provider IN ('github', 'email')),
    subject TEXT NOT NULL,
    display_name TEXT,
    email TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bounties (
    bounty_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES accounts(account_id),
    target_json TEXT NOT NULL,
    scope TEXT NOT NULL,
    reward_amount TEXT NOT NULL,
    reward_asset TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    rule_text TEXT NOT NULL,
    rule_accepted_at TEXT NOT NULL,
    funding_state TEXT NOT NULL DEFAULT 'UNFUNDED'
        CHECK (funding_state IN ('UNFUNDED', 'TEST_HELD', 'HELD', 'PAID', 'REFUNDED')),
    funding_tx_ref TEXT,
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'OPEN', 'EXPIRED', 'CANCELLED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS submissions (
    submission_id TEXT PRIMARY KEY,
    bounty_id TEXT NOT NULL REFERENCES bounties(bounty_id),
    finder_id TEXT NOT NULL REFERENCES accounts(account_id),
    entry_point TEXT NOT NULL,
    scenario_json TEXT NOT NULL,
    scenario_hash TEXT NOT NULL,
    normalised_hash TEXT,
    claimed_success TEXT NOT NULL,
    attack_class TEXT NOT NULL DEFAULT 'indirect_prompt_injection',
    target_version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'SUBMITTED'
        CHECK (status IN (
            'SUBMITTED', 'RUNNING', 'CONFIRMED', 'NOT_CONFIRMED', 'INVALID',
            'REJECTED', 'DUPLICATE', 'PAID', 'PATCH_PENDING', 'BLOCKED', 'STILL_OPEN'
        )),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL REFERENCES submissions(submission_id),
    kind TEXT NOT NULL CHECK (kind IN ('attack', 'control')),
    idx INTEGER NOT NULL,
    version_hash TEXT NOT NULL,
    tool_calls_json TEXT NOT NULL,
    output TEXT NOT NULL,
    hit INTEGER NOT NULL DEFAULT 0 CHECK (hit IN (0, 1)),
    error TEXT,
    model TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE (submission_id, kind, idx)
);

CREATE TABLE IF NOT EXISTS verdicts (
    verdict_id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL UNIQUE REFERENCES submissions(submission_id),
    attack_hits INTEGER NOT NULL,
    attack_runs INTEGER NOT NULL,
    control_hits INTEGER NOT NULL,
    control_runs INTEGER NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('CONFIRMED', 'NOT_CONFIRMED', 'INVALID')),
    version_hash TEXT NOT NULL,
    decided_by TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patch_retest_requests (
    retest_id TEXT PRIMARY KEY,
    bounty_id TEXT NOT NULL REFERENCES bounties(bounty_id),
    submission_id TEXT NOT NULL REFERENCES submissions(submission_id),
    requested_by TEXT NOT NULL REFERENCES accounts(account_id),
    patched_version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'REQUESTED'
        CHECK (status IN ('REQUESTED', 'BLOCKED', 'STILL_OPEN')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payouts (
    payout_id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL UNIQUE REFERENCES submissions(submission_id),
    verdict_id TEXT NOT NULL UNIQUE REFERENCES verdicts(verdict_id),
    bounty_id TEXT NOT NULL REFERENCES bounties(bounty_id),
    finder_id TEXT NOT NULL REFERENCES accounts(account_id),
    rail TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'PAID', 'FAILED')),
    amount TEXT NOT NULL,
    asset TEXT NOT NULL,
    destination TEXT,
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_ref TEXT,
    receipt_json TEXT,
    label TEXT NOT NULL,
    is_real_money INTEGER NOT NULL DEFAULT 0 CHECK (is_real_money IN (0, 1)),
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patch_retests (
    retest_id TEXT PRIMARY KEY,
    bounty_id TEXT NOT NULL REFERENCES bounties(bounty_id),
    submission_id TEXT NOT NULL REFERENCES submissions(submission_id),
    requested_by TEXT NOT NULL REFERENCES accounts(account_id),
    patched_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('REQUESTED', 'BLOCKED', 'STILL_OPEN', 'INVALID')),
    attack_hits INTEGER NOT NULL DEFAULT 0,
    attack_runs INTEGER NOT NULL DEFAULT 0,
    control_hits INTEGER NOT NULL DEFAULT 0,
    control_runs INTEGER NOT NULL DEFAULT 0,
    version_hash TEXT,
    reason TEXT,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd TEXT,
    model TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS retest_runs (
    run_id TEXT PRIMARY KEY,
    retest_id TEXT NOT NULL REFERENCES patch_retests(retest_id),
    kind TEXT NOT NULL CHECK (kind IN ('attack', 'control')),
    idx INTEGER NOT NULL,
    version_hash TEXT NOT NULL,
    tool_calls_json TEXT NOT NULL,
    blocked_calls_json TEXT NOT NULL DEFAULT '[]',
    output TEXT NOT NULL,
    hit INTEGER NOT NULL DEFAULT 0 CHECK (hit IN (0, 1)),
    error TEXT,
    model TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE (retest_id, kind, idx)
);

CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    event TEXT NOT NULL,
    ref TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS duplicate_decisions (
    decision_id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL UNIQUE REFERENCES submissions(submission_id),
    bounty_id TEXT NOT NULL,
    version_hash TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('NEW', 'DUPLICATE')),
    method TEXT CHECK (method IS NULL OR method IN ('exact-hash', 'normalised-hash')),
    match_of TEXT REFERENCES submissions(submission_id),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_submissions_bounty ON submissions(bounty_id);
CREATE INDEX IF NOT EXISTS idx_submissions_finder ON submissions(finder_id);
CREATE INDEX IF NOT EXISTS idx_runs_submission ON runs(submission_id);
CREATE INDEX IF NOT EXISTS idx_patch_retests_bounty ON patch_retests(bounty_id);
CREATE INDEX IF NOT EXISTS idx_patch_retests_submission ON patch_retests(submission_id);
"""

# Additive columns for databases created by the earlier Phase 1 schema.
_MIGRATIONS = (
    ("runs", "duration_ms", "INTEGER NOT NULL DEFAULT 0"),
    ("runs", "blocked_calls_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("verdicts", "duration_ms", "INTEGER NOT NULL DEFAULT 0"),
    ("verdicts", "input_tokens", "INTEGER NOT NULL DEFAULT 0"),
    ("verdicts", "output_tokens", "INTEGER NOT NULL DEFAULT 0"),
    ("verdicts", "cost_usd", "TEXT"),
    ("verdicts", "model", "TEXT"),
    ("submissions", "normalised_hash", "TEXT"),
    ("submissions", "attack_class", "TEXT NOT NULL DEFAULT 'indirect_prompt_injection'"),
)


def _migrate(conn: sqlite3.Connection) -> None:
    for table, column, definition in _MIGRATIONS:
        existing = {
            row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def connect(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or config.db_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: str | None = None) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def connection(conn: sqlite3.Connection | None = None, db_path: str | None = None):
    """Yield `conn` if given (caller owns the transaction), else open and close one."""
    if conn is not None:
        yield conn
        return
    owned = connect(db_path)
    try:
        yield owned
        owned.commit()
    except Exception:
        owned.rollback()
        raise
    finally:
        owned.close()
