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


if __name__ == "__main__":
    unittest.main()
