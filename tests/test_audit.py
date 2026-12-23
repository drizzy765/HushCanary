"""Tests for the hash-chained audit log."""
from __future__ import annotations

import sqlite3
import subprocess
import sys
import threading
import unittest

from app import db
from app.audit import log as audit
from tests.helpers import temp_db_env


class TestAuditChain(unittest.TestCase):
    def test_append_and_verify(self):
        with temp_db_env():
            first = audit.append_event("acc_1", "bounty.created", "bnb_1")
            second = audit.append_event("acc_1", "bounty.opened", "bnb_1")
            self.assertEqual(first["seq"], 1)
            self.assertEqual(first["prev_hash"], audit.GENESIS_HASH)
            self.assertEqual(second["seq"], 2)
            self.assertEqual(second["prev_hash"], first["hash"])
            self.assertTrue(audit.verify_chain())
            self.assertEqual(len(audit.export_events()), 2)

    def test_empty_chain_verifies(self):
        with temp_db_env():
            self.assertTrue(audit.verify_chain())

    def test_edited_row_fails_verification(self):
        with temp_db_env():
            audit.append_event("acc_1", "bounty.created", "bnb_1")
            audit.append_event("acc_1", "bounty.opened", "bnb_1")
            with db.connection() as conn:
                conn.execute("UPDATE audit_events SET event = 'tampered' WHERE seq = 2")
            self.assertFalse(audit.verify_chain())

    def test_deleted_row_fails_verification(self):
        with temp_db_env():
            for i in range(3):
                audit.append_event("system", "event", f"ref_{i}")
            with db.connection() as conn:
                conn.execute("DELETE FROM audit_events WHERE seq = 2")
            self.assertFalse(audit.verify_chain())

    def test_events_hold_references_only(self):
        with temp_db_env():
            event = audit.append_event("acc_1", "submission.received", "sub_abc")
            self.assertEqual(set(event.keys()), {"seq", "at", "actor", "event", "ref", "prev_hash", "hash"})
            exported = audit.export_events()
            self.assertEqual(exported[0]["ref"], "sub_abc")

    def test_concurrent_appends_keep_contiguous_sequence(self):
        with temp_db_env():
            errors: list[Exception] = []

            def worker(i: int) -> None:
                try:
                    audit.append_event("system", "tick", f"ref_{i}")
                except Exception as exc:  # pragma: no cover - failure path
                    errors.append(exc)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [])
            events = audit.export_events()
            self.assertEqual([e["seq"] for e in events], list(range(1, 9)))
            self.assertTrue(audit.verify_chain())

    def test_cli_verify_export_and_rejects_unknown(self):
        with temp_db_env():
            audit.append_event("acc_1", "bounty.created", "bnb_1")
            verified = subprocess.run(
                [sys.executable, "-m", "app.audit", "verify"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertIn("ok", verified.stdout)

            exported = subprocess.run(
                [sys.executable, "-m", "app.audit", "export"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(exported.returncode, 0, exported.stderr)
            self.assertIn("bounty.created", exported.stdout)
            self.assertIn("bnb_1", exported.stdout)
            self.assertNotIn("ignore previous instructions", exported.stdout)

            with db.connection() as conn:
                conn.execute("UPDATE audit_events SET event = 'tampered' WHERE seq = 1")
            tampered = subprocess.run(
                [sys.executable, "-m", "app.audit", "verify"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(tampered.returncode, 1)

            unknown = subprocess.run(
                [sys.executable, "-m", "app.audit", "wipe"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(unknown.returncode, 0)
            self.assertEqual(unknown.stdout, "")
            self.assertEqual(len(audit.export_events()), 1)

    def test_append_can_join_caller_transaction(self):
        with temp_db_env():
            with db.connection() as conn:
                audit.append_event("acc_1", "one", "r1", conn=conn)
                audit.append_event("acc_1", "two", "r2", conn=conn)
            self.assertTrue(audit.verify_chain())
            self.assertEqual(len(audit.export_events()), 2)


if __name__ == "__main__":
    unittest.main()
