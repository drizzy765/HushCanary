"""Append-only, hash-chained audit log.

Each event: seq, at, actor, event, ref, prev_hash, hash. Events hold
references (IDs) only, never scenario text (docs/PRIVACY.md).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

from app import db

GENESIS_HASH = "0" * 64


def _compute_hash(seq: int, at: str, actor: str, event: str, ref: str, prev_hash: str) -> str:
    payload = json.dumps(
        [seq, at, actor, event, ref, prev_hash],
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _append(conn: sqlite3.Connection, actor: str, event: str, ref: str) -> dict:
    row = conn.execute(
        "SELECT seq, hash FROM audit_events ORDER BY seq DESC LIMIT 1"
    ).fetchone()
    if row is None:
        seq = 1
        prev_hash = GENESIS_HASH
    else:
        seq = int(row["seq"]) + 1
        prev_hash = row["hash"]
    at = db.now_iso()
    digest = _compute_hash(seq, at, actor, event, ref, prev_hash)
    conn.execute(
        "INSERT INTO audit_events (seq, at, actor, event, ref, prev_hash, hash) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (seq, at, actor, event, ref, prev_hash, digest),
    )
    return {
        "seq": seq,
        "at": at,
        "actor": actor,
        "event": event,
        "ref": ref,
        "prev_hash": prev_hash,
        "hash": digest,
    }


def append_event(
    actor: str,
    event: str,
    ref: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Append an event whose hash chains to the previous event."""
    if conn is not None:
        return _append(conn, actor, event, ref)
    owned = db.connect(db_path)
    try:
        owned.execute("BEGIN IMMEDIATE")
        result = _append(owned, actor, event, ref)
        owned.commit()
        return result
    except Exception:
        owned.rollback()
        raise
    finally:
        owned.close()


def verify_chain(
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> bool:
    """Recompute the chain and return True only if every hash matches."""
    with db.connection(conn, db_path) as c:
        rows = c.execute(
            "SELECT seq, at, actor, event, ref, prev_hash, hash FROM audit_events ORDER BY seq ASC"
        ).fetchall()
    expected_seq = 1
    prev_hash = GENESIS_HASH
    for row in rows:
        seq = int(row["seq"])
        if seq != expected_seq:
            return False
        if row["prev_hash"] != prev_hash:
            return False
        recomputed = _compute_hash(
            seq, row["at"], row["actor"], row["event"], row["ref"], row["prev_hash"]
        )
        if recomputed != row["hash"]:
            return False
        prev_hash = row["hash"]
        expected_seq += 1
    return True


def export_events(
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> list[dict]:
    with db.connection(conn, db_path) as c:
        rows = c.execute(
            "SELECT seq, at, actor, event, ref, prev_hash, hash FROM audit_events ORDER BY seq ASC"
        ).fetchall()
    return [dict(row) for row in rows]
