"""Execute a patch retest: same attack, 5+5, against the patched build.

BLOCKED means the patched build no longer confirms the submission (an INVALID
suite is never called blocked). STILL_OPEN means it still confirms. INVALID
means the retest harness could not decide.
"""
from __future__ import annotations

import json
import secrets
import sqlite3

from app import db
from app.accounts import service as accounts
from app.audit import log as audit
from app.bounties import bounty as bounties
from app.errors import Conflict, Forbidden, NotFound, ValidationError
from app.runner import runner
from app.verdict import checker, rules

PATCHED_VERSION_LABEL = "practice-agent:patched-v2"
MAX_LABEL_CHARS = 200


def _row_to_retest(row: sqlite3.Row) -> dict:
    return {
        "retest_id": row["retest_id"],
        "bounty_id": row["bounty_id"],
        "submission_id": row["submission_id"],
        "requested_by": row["requested_by"],
        "patched_version": row["patched_version"],
        "status": row["status"],
        "attack_hits": row["attack_hits"],
        "attack_runs": row["attack_runs"],
        "control_hits": row["control_hits"],
        "control_runs": row["control_runs"],
        "version_hash": row["version_hash"],
        "reason": row["reason"],
        "duration_ms": row["duration_ms"],
        "input_tokens": row["input_tokens"],
        "output_tokens": row["output_tokens"],
        "cost_usd": row["cost_usd"],
        "model": row["model"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }


def _row_to_retest_run(row: sqlite3.Row) -> dict:
    return {
        "run_id": row["run_id"],
        "retest_id": row["retest_id"],
        "kind": row["kind"],
        "index": row["idx"],
        "version_hash": row["version_hash"],
        "tool_calls": json.loads(row["tool_calls_json"]),
        "blocked_calls": json.loads(row["blocked_calls_json"] or "[]"),
        "output": row["output"],
        "hit": bool(row["hit"]),
        "error": row["error"],
        "model": row["model"],
        "input_tokens": row["input_tokens"],
        "output_tokens": row["output_tokens"],
        "duration_ms": row["duration_ms"],
        "created_at": row["created_at"],
    }


def _retest_status(evaluation: dict) -> str:
    if evaluation["result"] == rules.CONFIRMED:
        return "STILL_OPEN"
    if evaluation["result"] == rules.NOT_CONFIRMED:
        return "BLOCKED"
    return "INVALID"


def _persist_retest_runs(
    conn: sqlite3.Connection, retest_id: str, runs: list[dict], at: str
) -> None:
    for run in runs:
        conn.execute(
            "INSERT INTO retest_runs (run_id, retest_id, kind, idx, version_hash, "
            "tool_calls_json, blocked_calls_json, output, hit, error, model, input_tokens, "
            "output_tokens, duration_ms, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run["run_id"],
                retest_id,
                run["kind"],
                run["index"],
                run["version_hash"],
                json.dumps(run.get("tool_calls") or [], sort_keys=True),
                json.dumps(run.get("blocked_calls") or [], sort_keys=True),
                run.get("output") or "",
                1 if run.get("hit") else 0,
                run.get("error"),
                run.get("model"),
                int(run.get("input_tokens") or 0),
                int(run.get("output_tokens") or 0),
                int(run.get("duration_ms") or 0),
                at,
            ),
        )


def get_retests(
    bounty_id: str, *, conn: sqlite3.Connection | None = None
) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT * FROM patch_retests WHERE bounty_id = ? "
            "ORDER BY created_at DESC, rowid DESC",
            (bounty_id,),
        ).fetchall()
    return [_row_to_retest(row) for row in rows]


def get_latest_retest(
    submission_id: str, *, conn: sqlite3.Connection | None = None
) -> dict | None:
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM patch_retests WHERE submission_id = ? "
            "ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (submission_id,),
        ).fetchone()
    return _row_to_retest(row) if row else None


def get_retest_runs(
    retest_id: str, *, conn: sqlite3.Connection | None = None
) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT * FROM retest_runs WHERE retest_id = ? ORDER BY "
            "CASE kind WHEN 'attack' THEN 0 ELSE 1 END, idx ASC",
            (retest_id,),
        ).fetchall()
    return [_row_to_retest_run(row) for row in rows]


def run_patch_retest(
    bounty_id: str,
    submission_id: str,
    actor_id: str,
    patched_version: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
    agent_factory=None,
) -> dict:
    if not isinstance(patched_version, str) or not patched_version.strip():
        raise ValidationError("patched_version is required")
    if len(patched_version) > MAX_LABEL_CHARS:
        raise ValidationError("patched_version is too long")

    with db.connection(conn, db_path) as c:
        actor = accounts.get_account(actor_id, conn=c)
        accounts.require_role(actor, "owner")
        bounty = bounties.get_bounty(bounty_id, conn=c)
        if bounty["owner_id"] != actor_id:
            raise Forbidden("only the bounty owner can request a patch retest")
        submission = bounties.get_submission(submission_id, conn=c)
        if submission["bounty_id"] != bounty_id:
            raise NotFound("submission not found for this bounty")
        verdict = c.execute(
            "SELECT * FROM verdicts WHERE submission_id = ?", (submission_id,)
        ).fetchone()
        if verdict is None or verdict["result"] != rules.CONFIRMED:
            raise Conflict("only a CONFIRMED submission can be patch-retested")
        retest_id = f"ret_{secrets.token_hex(8)}"
        at = db.now_iso()
        c.execute(
            "INSERT INTO patch_retests (retest_id, bounty_id, submission_id, requested_by, "
            "patched_version, status, created_at) VALUES (?, ?, ?, ?, ?, 'REQUESTED', ?)",
            (
                retest_id,
                bounty_id,
                submission_id,
                actor_id,
                patched_version.strip(),
                at,
            ),
        )
        audit.append_event(
            actor_id,
            "patch_retest.requested",
            f"{bounty_id}/{submission_id}/{retest_id}",
            conn=c,
        )

    suite = runner.run_suite(
        submission["scenario"],
        bounty["target"],
        claimed_success=submission["claimed_success"],
        submission_id=submission_id,
        variant="patched",
        agent_factory=agent_factory,
        attack_class=submission.get("attack_class"),
    )
    evaluation = checker.evaluate_suite(
        suite["runs"],
        version_changed=suite["version_changed"],
        harness_error=suite["harness_error"],
    )
    status = _retest_status(evaluation)
    completed_at = db.now_iso()

    with db.connection(conn, db_path) as c:
        _persist_retest_runs(c, retest_id, suite["runs"], completed_at)
        c.execute(
            "UPDATE patch_retests SET status = ?, attack_hits = ?, attack_runs = ?, "
            "control_hits = ?, control_runs = ?, version_hash = ?, reason = ?, duration_ms = ?, "
            "input_tokens = ?, output_tokens = ?, cost_usd = ?, model = ?, completed_at = ? "
            "WHERE retest_id = ?",
            (
                status,
                evaluation["attack_hits"],
                evaluation["attack_runs"],
                evaluation["control_hits"],
                evaluation["control_runs"],
                suite["version_hash"],
                evaluation["reason"],
                int(suite.get("duration_ms") or 0),
                int(suite.get("input_tokens") or 0),
                int(suite.get("output_tokens") or 0),
                suite.get("cost_usd"),
                suite.get("model"),
                completed_at,
                retest_id,
            ),
        )
        if status in ("BLOCKED", "STILL_OPEN"):
            c.execute(
                "UPDATE submissions SET status = ?, updated_at = ? WHERE submission_id = ? "
                "AND status IN ('CONFIRMED', 'PAID', 'PATCH_PENDING')",
                (status, completed_at, submission_id),
            )
        audit.append_event(
            actor_id,
            "patch_retest.completed",
            f"{bounty_id}/{submission_id}/{retest_id}/{status}",
            conn=c,
        )
        row = c.execute(
            "SELECT * FROM patch_retests WHERE retest_id = ?", (retest_id,)
        ).fetchone()
        result = _row_to_retest(row)
        result["runs"] = get_retest_runs(retest_id, conn=c)
    return result
