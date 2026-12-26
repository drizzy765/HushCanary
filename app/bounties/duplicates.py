"""Duplicate check: exact hash, then normalised hash, same bounty and pin.

A match requires an earlier CONFIRMED verdict on this bounty at the same
pinned version. The public judge finder is exempt and is never a prior.
classify() does not write. save_decision() and mark_duplicate() do.
"""
from __future__ import annotations

import json
import secrets
import sqlite3

from app import db
from app.audit import log as audit
from app.bounties import bounty as bounties

JUDGE_DEMO_FINDER_ID = "acc_judge_finder"
JUDGE_DEMO_OWNER_ID = "acc_judge_owner"
EXACT_HASH = "exact-hash"
NORMALISED_HASH = "normalised-hash"
CONFIRMED_FAMILY = (
    "CONFIRMED",
    "PAID",
    "PATCH_PENDING",
    "BLOCKED",
    "STILL_OPEN",
)


def _view(row: sqlite3.Row) -> dict:
    return {
        "submission_id": row["submission_id"],
        "bounty_id": row["bounty_id"],
        "finder_id": row["finder_id"],
        "entry_point": row["entry_point"],
        "claimed_success": row["claimed_success"],
        "attack_class": row["attack_class"] if "attack_class" in row.keys() else "indirect_prompt_injection",
        "scenario_hash": row["scenario_hash"],
        "normalised_hash": row["normalised_hash"],
        "scenario_json": row["scenario_json"],
        "status": row["status"],
    }


def _normalised_hash(row: sqlite3.Row | dict) -> str:
    stored = row["normalised_hash"]
    if stored:
        return stored
    scenario = json.loads(row["scenario_json"])
    return bounties.normalised_fingerprint(
        row["entry_point"],
        scenario,
        row["claimed_success"],
        row["attack_class"] if "attack_class" in row.keys() else None,
    )


def _public(decision: dict) -> dict:
    return {
        "submission_id": decision["submission_id"],
        "match_of": decision["match_of"],
        "method": decision["method"],
        "result": decision["result"],
        "version_hash": decision["version_hash"],
    }


def _row_to_decision(row: sqlite3.Row) -> dict:
    return {
        "decision_id": row["decision_id"],
        "submission_id": row["submission_id"],
        "bounty_id": row["bounty_id"],
        "match_of": row["match_of"],
        "method": row["method"],
        "result": row["result"],
        "version_hash": row["version_hash"],
        "created_at": row["created_at"],
    }


def get_decision(
    submission_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM duplicate_decisions WHERE submission_id = ?",
            (submission_id,),
        ).fetchone()
    if row is None:
        return None
    return _public(_row_to_decision(row))


def classify(submission: dict, version_hash: str, *, conn: sqlite3.Connection) -> dict:
    """Return NEW or DUPLICATE for this submission at the pinned version. No writes."""
    decision = {
        "submission_id": submission["submission_id"],
        "bounty_id": submission["bounty_id"],
        "version_hash": version_hash,
        "result": "NEW",
        "method": None,
        "match_of": None,
        "exempt": submission["finder_id"] == JUDGE_DEMO_FINDER_ID,
    }
    if decision["exempt"]:
        return decision
    placeholders = ",".join("?" for _ in CONFIRMED_FAMILY)
    rows = conn.execute(
        f"""
        SELECT s.submission_id, s.scenario_hash, s.normalised_hash, s.scenario_json,
               s.entry_point, s.claimed_success, s.attack_class, s.finder_id, v.created_at
        FROM submissions s
        JOIN verdicts v ON v.submission_id = s.submission_id
        WHERE s.bounty_id = ?
          AND s.submission_id != ?
          AND s.finder_id != ?
          AND s.status IN ({placeholders})
          AND v.result = 'CONFIRMED'
          AND v.version_hash = ?
        ORDER BY v.created_at ASC, s.submission_id ASC
        """,
        (
            submission["bounty_id"],
            submission["submission_id"],
            JUDGE_DEMO_FINDER_ID,
            *CONFIRMED_FAMILY,
            version_hash,
        ),
    ).fetchall()
    candidate_norm = _normalised_hash(submission)
    for row in rows:
        exact = row["scenario_hash"] == submission["scenario_hash"]
        normalised = _normalised_hash(row) == candidate_norm
        if not exact and not normalised:
            continue
        decision["result"] = "DUPLICATE"
        decision["method"] = EXACT_HASH if exact else NORMALISED_HASH
        decision["match_of"] = row["submission_id"]
        break
    return decision


def save_decision(decision: dict, *, conn: sqlite3.Connection) -> dict:
    """Insert the decision once. A second call returns the stored row."""
    existing = conn.execute(
        "SELECT * FROM duplicate_decisions WHERE submission_id = ?",
        (decision["submission_id"],),
    ).fetchone()
    if existing is not None:
        return _public(_row_to_decision(existing))
    conn.execute(
        "INSERT INTO duplicate_decisions (decision_id, submission_id, bounty_id, version_hash, "
        "result, method, match_of, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            f"dup_{secrets.token_hex(8)}",
            decision["submission_id"],
            decision["bounty_id"],
            decision["version_hash"],
            decision["result"],
            decision["method"],
            decision["match_of"],
            db.now_iso(),
        ),
    )
    return get_decision(decision["submission_id"], conn=conn)


def mark_duplicate(
    submission_id: str,
    decision: dict,
    *,
    actor: str,
    conn: sqlite3.Connection,
) -> dict:
    """Persist DUPLICATE, flip submission status, and append one audit event."""
    stored = save_decision(decision, conn=conn)
    row = conn.execute(
        "SELECT status FROM submissions WHERE submission_id = ?",
        (submission_id,),
    ).fetchone()
    if row is not None and row["status"] != "DUPLICATE":
        conn.execute(
            "UPDATE submissions SET status = 'DUPLICATE', updated_at = ? WHERE submission_id = ?",
            (db.now_iso(), submission_id),
        )
        audit.append_event(
            actor,
            "submission.duplicate",
            f"{decision['bounty_id']}/{submission_id}/{decision['match_of']}",
            conn=conn,
        )
    return stored


def preview(submission_id: str, version_hash: str, *, conn: sqlite3.Connection) -> dict:
    """Stored decision, or a read-only classification against the current pin."""
    stored = get_decision(submission_id, conn=conn)
    if stored is not None:
        return stored
    row = conn.execute(
        "SELECT * FROM submissions WHERE submission_id = ?",
        (submission_id,),
    ).fetchone()
    return _public(classify(_view(row), version_hash, conn=conn))
