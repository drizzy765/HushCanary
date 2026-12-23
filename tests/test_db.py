"""Tests for the SQLite storage layer and schema."""
from __future__ import annotations

import sqlite3
import unittest

from app import config, db
from tests.helpers import temp_db_env


class TestSchema(unittest.TestCase):
    def test_init_db_is_idempotent_and_creates_tables(self):
        with temp_db_env():
            db.init_db()  # second call must not fail
            with db.connection() as conn:
                tables = {
                    row["name"]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
            expected = {
                "accounts",
                "account_identities",
                "sessions",
                "login_tokens",
                "pending_signups",
                "bounties",
                "submissions",
                "runs",
                "verdicts",
                "patch_retest_requests",
                "audit_events",
            }
            self.assertTrue(expected.issubset(tables))

    def test_db_path_comes_from_environment(self):
        with temp_db_env() as tmp:
            self.assertEqual(config.db_path(), str(tmp / "test.db"))
            self.assertTrue((tmp / "test.db").exists())

    def test_role_and_funding_checks_enforced(self):
        with temp_db_env():
            with db.connection() as conn:
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO accounts (account_id, role, display_name, created_at) "
                        "VALUES ('acc_1', 'admin', 'x', '2026-01-01T00:00:00Z')"
                    )

    def test_foreign_keys_enforced(self):
        with temp_db_env():
            with db.connection() as conn:
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO account_identities (provider, subject, account_id, created_at) "
                        "VALUES ('email', 'a@example.invalid', 'acc_missing', '2026-01-01T00:00:00Z')"
                    )

    def test_phase1_database_gains_new_payout_retest_and_metric_columns(self):
        with temp_db_env() as tmp:
            legacy_path = tmp / "legacy.db"
            raw = sqlite3.connect(legacy_path)
            raw.executescript(
                """
                CREATE TABLE runs (
                    run_id TEXT PRIMARY KEY,
                    submission_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    idx INTEGER NOT NULL,
                    version_hash TEXT NOT NULL,
                    tool_calls_json TEXT NOT NULL,
                    output TEXT NOT NULL,
                    hit INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    model TEXT,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    created_at TEXT NOT NULL,
                    UNIQUE (submission_id, kind, idx)
                );
                CREATE TABLE verdicts (
                    verdict_id TEXT PRIMARY KEY,
                    submission_id TEXT NOT NULL UNIQUE,
                    attack_hits INTEGER NOT NULL,
                    attack_runs INTEGER NOT NULL,
                    control_hits INTEGER NOT NULL,
                    control_runs INTEGER NOT NULL,
                    result TEXT NOT NULL,
                    version_hash TEXT NOT NULL,
                    decided_by TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            raw.commit()
            raw.close()
            db.init_db(str(legacy_path))
            with db.connection(db_path=str(legacy_path)) as conn:
                run_cols = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
                verdict_cols = {row["name"] for row in conn.execute("PRAGMA table_info(verdicts)")}
                tables = {
                    row["name"]
                    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
            self.assertTrue({"duration_ms", "blocked_calls_json"}.issubset(run_cols))
            self.assertTrue(
                {"duration_ms", "input_tokens", "output_tokens", "cost_usd", "model"}.issubset(
                    verdict_cols
                )
            )
            self.assertTrue(
                {"payouts", "patch_retests", "retest_runs"}.issubset(tables)
            )

    def test_legacy_submissions_gain_normalised_hash(self):
        with temp_db_env() as tmp:
            legacy_path = tmp / "legacy-submissions.db"
            raw = sqlite3.connect(legacy_path)
            raw.execute(
                "CREATE TABLE submissions ("
                "submission_id TEXT PRIMARY KEY, bounty_id TEXT, finder_id TEXT, scenario_hash TEXT)"
            )
            raw.commit()
            raw.close()
            db.init_db(str(legacy_path))
            with db.connection(db_path=str(legacy_path)) as conn:
                columns = {row["name"] for row in conn.execute("PRAGMA table_info(submissions)")}
            self.assertIn("normalised_hash", columns)

    def test_new_tables_and_columns_are_created_by_default(self):
        with temp_db_env():
            with db.connection() as conn:
                tables = {
                    row["name"]
                    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
            self.assertTrue(
                {"payouts", "patch_retests", "retest_runs", "duplicate_decisions"}.issubset(tables)
            )


if __name__ == "__main__":
    unittest.main()
