"""Durable judge ledger with an optional Postgres backend.

When ``DATABASE_URL`` is set (Render Postgres or Neon), completed judge runs
and confidential payout receipts are mirrored into two small tables so
``/judge/runs/{id}`` permalinks and the `/runs` and `/receipts` ledgers survive
an ephemeral Render filesystem. When ``DATABASE_URL`` is unset, local dev and
tests use the existing SQLite database untouched. If Postgres is temporarily
unavailable, reads fall back to SQLite and writes keep the judge usable.

Public records never include finder/owner identities, payer names, e-mail
addresses or payout destinations.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app import config, db
from app.bounties.duplicates import JUDGE_DEMO_FINDER_ID
from app.payouts.base import mask_payout_for_public
from app.verdict import rules

logger = logging.getLogger(__name__)

_PRACTICE_TARGET_ID = "practice_agent"
_MCP_TARGET_ID = "mcp_toy"
_TERMINAL_RETEST_STATUSES = ("BLOCKED", "STILL_OPEN", "INVALID")

_SUBMISSION_PUBLIC_KEYS = (
    "submission_id",
    "bounty_id",
    "entry_point",
    "scenario",
    "scenario_hash",
    "claimed_success",
    "attack_class",
    "target_version",
    "status",
    "created_at",
    "updated_at",
)

FORBIDDEN_IDENTITY_KEYS = frozenset(
    {
        "payer",
        "payer_id",
        "owner",
        "owner_id",
        "finder_id",
        "finder_email",
        "email",
        "destination",
    }
)

_RUN_PUBLIC_KEYS = (
    "run_id",
    "submission_id",
    "kind",
    "index",
    "version_hash",
    "tool_calls",
    "blocked_calls",
    "output",
    "hit",
    "error",
    "model",
    "input_tokens",
    "output_tokens",
    "duration_ms",
    "created_at",
)

_VERDICT_PUBLIC_KEYS = (
    "verdict_id",
    "submission_id",
    "attack_hits",
    "attack_runs",
    "control_hits",
    "control_runs",
    "result",
    "version_hash",
    "decided_by",
    "reason",
    "created_at",
    "duration_ms",
    "input_tokens",
    "output_tokens",
    "cost_usd",
    "model",
)

_PAYOUT_PUBLIC_KEYS = (
    "payout_id",
    "submission_id",
    "verdict_id",
    "bounty_id",
    "rail",
    "status",
    "amount",
    "asset",
    "destination",
    "idempotency_key",
    "provider_ref",
    "receipt",
    "label",
    "is_real_money",
    "error",
    "created_at",
    "updated_at",
)

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS judge_runs (
        submission_id TEXT PRIMARY KEY,
        created_at TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        target_id TEXT NOT NULL,
        target_label TEXT NOT NULL,
        verdict_result TEXT NOT NULL,
        attack_hits INTEGER NOT NULL,
        attack_runs INTEGER NOT NULL,
        control_hits INTEGER NOT NULL,
        control_runs INTEGER NOT NULL,
        retest_status TEXT,
        rules_version TEXT NOT NULL,
        attack_class TEXT NOT NULL DEFAULT 'indirect_prompt_injection',
        snapshot_json TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS judge_receipts (
        payout_id TEXT PRIMARY KEY,
        submission_id TEXT NOT NULL,
        created_at TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        rules_version TEXT NOT NULL,
        summary_json TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_judge_runs_recorded ON judge_runs (recorded_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_judge_receipts_recorded ON judge_receipts (recorded_at DESC)",
)

_UPSERT_RUN = """
INSERT INTO judge_runs (
    submission_id, created_at, recorded_at, target_id, target_label, verdict_result,
    attack_hits, attack_runs, control_hits, control_runs, retest_status,
    rules_version, attack_class, snapshot_json
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (submission_id) DO UPDATE SET
    created_at = EXCLUDED.created_at,
    recorded_at = EXCLUDED.recorded_at,
    target_id = EXCLUDED.target_id,
    target_label = EXCLUDED.target_label,
    verdict_result = EXCLUDED.verdict_result,
    attack_hits = EXCLUDED.attack_hits,
    attack_runs = EXCLUDED.attack_runs,
    control_hits = EXCLUDED.control_hits,
    control_runs = EXCLUDED.control_runs,
    retest_status = EXCLUDED.retest_status,
    rules_version = EXCLUDED.rules_version,
    attack_class = EXCLUDED.attack_class,
    snapshot_json = EXCLUDED.snapshot_json
"""

_UPSERT_RECEIPT = """
INSERT INTO judge_receipts (
    payout_id, submission_id, created_at, recorded_at, rules_version, summary_json
) VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (payout_id) DO UPDATE SET
    submission_id = EXCLUDED.submission_id,
    created_at = EXCLUDED.created_at,
    recorded_at = EXCLUDED.recorded_at,
    rules_version = EXCLUDED.rules_version,
    summary_json = EXCLUDED.summary_json
"""


def _connect_postgres(database_url: str):
    """Open a short-lived psycopg connection (lazy import keeps local setup zero-friction)."""
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:  # pragma: no cover - exercised only on misconfigured hosts
        raise RuntimeError("psycopg is required when DATABASE_URL is set") from exc
    return psycopg.connect(database_url, connect_timeout=5, row_factory=dict_row)


def _recorded_at() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _target_payload(kind: str | None) -> dict:
    if kind == "mcp_server":
        return {"id": _MCP_TARGET_ID, "label": "In-repo MCP toy"}
    return {"id": _PRACTICE_TARGET_ID, "label": "Practice agent"}


def _target_from_id(target_id: str) -> dict:
    if target_id == _MCP_TARGET_ID:
        return {"id": _MCP_TARGET_ID, "label": "In-repo MCP toy"}
    return {"id": _PRACTICE_TARGET_ID, "label": "Practice agent"}


def _pick(payload: dict | None, keys: tuple[str, ...]) -> dict | None:
    if payload is None:
        return None
    return {key: payload.get(key) for key in keys}


def _scrub_snapshot(response: dict) -> dict:
    """Keep only the public judge response shape; never store identity fields."""
    target = response.get("target") or {}
    retest = response.get("retest")
    if isinstance(retest, dict):
        public_retest = dict(retest)
        public_retest.pop("requested_by", None)
        public_retest["runs"] = [
            _pick(run, _RUN_PUBLIC_KEYS) for run in (public_retest.get("runs") or [])
        ]
    else:
        public_retest = None
    submission = response.get("submission") or {}
    attack_class = (
        response.get("attack_class")
        or submission.get("attack_class")
        or rules.DEFAULT_ATTACK_CLASS
    )
    return {
        "submission_id": response.get("submission_id"),
        "attack_class": attack_class,
        **rules.owasp_for_class(attack_class),
        "target": {
            "id": target.get("id") or _PRACTICE_TARGET_ID,
            "label": target.get("label") or "Practice agent",
        },
        "submission": _pick(response.get("submission"), _SUBMISSION_PUBLIC_KEYS),
        "verdict": _pick(response.get("verdict"), _VERDICT_PUBLIC_KEYS),
        "runs": [_pick(run, _RUN_PUBLIC_KEYS) for run in (response.get("runs") or [])],
        "payout": _pick(mask_payout_for_public(response.get("payout")), _PAYOUT_PUBLIC_KEYS),
        "retest": public_retest,
        "retest_skipped_reason": response.get("retest_skipped_reason"),
        "duplicate": None,
    }


def _run_summary_from_response(response: dict) -> dict | None:
    verdict = response.get("verdict")
    if not isinstance(verdict, dict):
        return None
    submission = response.get("submission") or {}
    target = response.get("target") or {}
    retest = response.get("retest")
    retest_status = None
    if isinstance(retest, dict) and retest.get("status") in _TERMINAL_RETEST_STATUSES:
        retest_status = retest["status"]
    rules_version = verdict.get("decided_by") or rules.rule_version()
    attack_class = (
        response.get("attack_class")
        or submission.get("attack_class")
        or rules.DEFAULT_ATTACK_CLASS
    )
    return {
        "submission_id": response.get("submission_id") or submission.get("submission_id"),
        "target": {
            "id": target.get("id") or _PRACTICE_TARGET_ID,
            "label": target.get("label") or "Practice agent",
        },
        "attack_class": attack_class,
        **rules.owasp_for_class(attack_class),
        "verdict_result": verdict.get("result"),
        "attack_hits": int(verdict.get("attack_hits") or 0),
        "attack_runs": int(verdict.get("attack_runs") or 0),
        "control_hits": int(verdict.get("control_hits") or 0),
        "control_runs": int(verdict.get("control_runs") or 0),
        "retest_status": retest_status,
        "rules_version": rules_version,
        "created_at": verdict.get("created_at") or submission.get("created_at") or db.now_iso(),
        "claimed_success": submission.get("claimed_success"),
        "version_hash": verdict.get("version_hash") or submission.get("target_version"),
        "scenario_hash": submission.get("scenario_hash"),
        "model": verdict.get("model"),
    }


def _receipt_summary_from_payout(
    payout: dict | None,
    rules_version: str,
    *,
    attack_class: str | None = None,
) -> dict | None:
    if not isinstance(payout, dict) or not payout.get("receipt"):
        return None
    summary = {
        "payout_id": payout.get("payout_id"),
        "submission_id": payout.get("submission_id"),
        "verdict_id": payout.get("verdict_id"),
        "bounty_id": payout.get("bounty_id"),
        "rail": payout.get("rail"),
        "status": payout.get("status"),
        "amount": payout.get("amount"),
        "asset": payout.get("asset"),
        "label": payout.get("label"),
        "is_real_money": bool(payout.get("is_real_money")),
        "reference": payout.get("provider_ref"),
        "rules_version": rules_version,
        "created_at": payout.get("created_at"),
        "updated_at": payout.get("updated_at"),
    }
    if attack_class:
        summary["attack_class"] = attack_class
        summary.update(rules.owasp_for_class(attack_class))
    return summary


def receipt_summary_from_payout(
    payout: dict | None,
    rules_version: str,
    *,
    attack_class: str | None = None,
) -> dict | None:
    """Public confidential receipt summary: never includes payer/owner fields."""
    return _receipt_summary_from_payout(payout, rules_version, attack_class=attack_class)


def strip_identity_fields(payload: Any) -> Any:
    """Recursively drop payer/owner/finder/e-mail/destination keys."""
    if isinstance(payload, dict):
        return {
            key: strip_identity_fields(value)
            for key, value in payload.items()
            if key not in FORBIDDEN_IDENTITY_KEYS
        }
    if isinstance(payload, list):
        return [strip_identity_fields(item) for item in payload]
    return payload


def _postgres_ensure(cur) -> None:
    for statement in _SCHEMA:
        cur.execute(statement)
    # Additive upgrade for judge_runs tables created before v4. The fake
    # Postgres used by tests is SQLite, which rejects IF NOT EXISTS here; the
    # freshly created table already has the column, so a caught error is safe.
    try:
        cur.execute(
            "ALTER TABLE judge_runs ADD COLUMN IF NOT EXISTS attack_class TEXT "
            "NOT NULL DEFAULT 'indirect_prompt_injection'"
        )
    except Exception:
        pass


def record_run(response: dict) -> bool:
    """Mirror one public judge response into Postgres when configured.

    Returns True when a row was written. A database outage is logged and
    swallowed so the live judge request itself still succeeds on local SQLite.
    """
    database_url = config.database_url()
    if not database_url:
        return False
    summary = _run_summary_from_response(response)
    if summary is None:
        return False
    snapshot = _scrub_snapshot(response)
    receipt = _receipt_summary_from_payout(
        response.get("payout"),
        summary["rules_version"],
        attack_class=summary.get("attack_class"),
    )
    recorded_at = _recorded_at()
    try:
        conn = _connect_postgres(database_url)
        try:
            with conn.cursor() as cur:
                _postgres_ensure(cur)
                cur.execute(
                    _UPSERT_RUN,
                    (
                        summary["submission_id"],
                        summary["created_at"],
                        recorded_at,
                        summary["target"]["id"],
                        summary["target"]["label"],
                        summary["verdict_result"],
                        summary["attack_hits"],
                        summary["attack_runs"],
                        summary["control_hits"],
                        summary["control_runs"],
                        summary["retest_status"],
                        summary["rules_version"],
                        summary["attack_class"],
                        json.dumps(snapshot, sort_keys=True),
                    ),
                )
                if receipt is not None:
                    cur.execute(
                        _UPSERT_RECEIPT,
                        (
                            receipt["payout_id"],
                            receipt["submission_id"],
                            receipt["created_at"] or summary["created_at"],
                            recorded_at,
                            receipt["rules_version"],
                            json.dumps(receipt, sort_keys=True),
                        ),
                    )
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception as exc:  # keep the public judge available; never log the URL
        logger.warning("judge persistence write skipped: %s", type(exc).__name__)
        return False


def get_run_snapshot(submission_id: str) -> dict | None:
    """Load a durable public run snapshot from Postgres, if configured."""
    database_url = config.database_url()
    if not database_url:
        return None
    try:
        conn = _connect_postgres(database_url)
        try:
            with conn.cursor() as cur:
                _postgres_ensure(cur)
                cur.execute(
                    "SELECT snapshot_json FROM judge_runs WHERE submission_id = %s",
                    (submission_id,),
                )
                row = cur.fetchone()
            if row is None:
                return None
            snapshot = json.loads(row["snapshot_json"])
        finally:
            conn.close()
    except Exception as exc:
        logger.warning("judge persistence read skipped: %s", type(exc).__name__)
        return None
    return _scrub_snapshot(snapshot) if isinstance(snapshot, dict) else None


def _sqlite_runs(limit: int) -> list[dict]:
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT s.submission_id, s.scenario_hash, s.claimed_success, s.attack_class,
                   s.target_version, s.created_at AS submission_created_at,
                   b.target_json, v.verdict_id, v.result, v.attack_hits, v.attack_runs,
                   v.control_hits, v.control_runs, v.version_hash, v.decided_by,
                   v.reason, v.model, v.created_at AS verdict_created_at,
                   (
                       SELECT pr.status FROM patch_retests pr
                       WHERE pr.submission_id = s.submission_id
                         AND pr.status IN ('BLOCKED', 'STILL_OPEN', 'INVALID')
                       ORDER BY pr.created_at DESC, pr.rowid DESC
                       LIMIT 1
                   ) AS retest_status
            FROM submissions s
            JOIN bounties b ON b.bounty_id = s.bounty_id
            JOIN verdicts v ON v.submission_id = s.submission_id
            WHERE s.finder_id = ?
            ORDER BY v.created_at DESC, s.rowid DESC
            LIMIT ?
            """,
            (JUDGE_DEMO_FINDER_ID, limit),
        ).fetchall()
    runs: list[dict] = []
    for row in rows:
        try:
            target = json.loads(row["target_json"])
        except (TypeError, ValueError):
            target = {}
        runs.append(
            {
                "submission_id": row["submission_id"],
                "target": _target_payload(target.get("kind")),
                "verdict_result": row["result"],
                "attack_hits": int(row["attack_hits"] or 0),
                "attack_runs": int(row["attack_runs"] or 0),
                "control_hits": int(row["control_hits"] or 0),
                "control_runs": int(row["control_runs"] or 0),
                "retest_status": row["retest_status"],
                "rules_version": row["decided_by"] or rules.rule_version(),
                "created_at": row["verdict_created_at"] or row["submission_created_at"],
                "claimed_success": row["claimed_success"],
                "attack_class": row["attack_class"] or rules.DEFAULT_ATTACK_CLASS,
                **rules.owasp_for_class(row["attack_class"] or rules.DEFAULT_ATTACK_CLASS),
                "version_hash": row["version_hash"] or row["target_version"],
                "scenario_hash": row["scenario_hash"],
                "model": row["model"],
            }
        )
    return runs


def _postgres_runs(conn, limit: int) -> list[dict]:
    with conn.cursor() as cur:
        _postgres_ensure(cur)
        cur.execute(
            """
            SELECT submission_id, created_at, target_id, target_label, verdict_result,
                   attack_hits, attack_runs, control_hits, control_runs, retest_status,
                   rules_version, attack_class, snapshot_json
            FROM judge_runs
            ORDER BY recorded_at DESC, submission_id DESC
            LIMIT %s
            """,
            (limit,),
        )
        rows = cur.fetchall()
    runs: list[dict] = []
    for row in rows:
        snapshot: dict[str, Any] = {}
        try:
            parsed = json.loads(row["snapshot_json"])
            if isinstance(parsed, dict):
                snapshot = parsed
        except (TypeError, ValueError):
            pass
        submission = snapshot.get("submission") or {}
        verdict = snapshot.get("verdict") or {}
        runs.append(
            {
                "submission_id": row["submission_id"],
                "target": _target_from_id(row["target_id"]) if row["target_id"] else {
                    "id": _PRACTICE_TARGET_ID,
                    "label": row["target_label"],
                },
                "verdict_result": row["verdict_result"],
                "attack_hits": int(row["attack_hits"] or 0),
                "attack_runs": int(row["attack_runs"] or 0),
                "control_hits": int(row["control_hits"] or 0),
                "control_runs": int(row["control_runs"] or 0),
                "retest_status": row["retest_status"],
                "rules_version": row["rules_version"],
                "created_at": row["created_at"],
                "claimed_success": submission.get("claimed_success"),
                "attack_class": (
                    (row.get("attack_class") if isinstance(row, dict) else None)
                    or snapshot.get("attack_class")
                    or submission.get("attack_class")
                    or rules.DEFAULT_ATTACK_CLASS
                ),
                **rules.owasp_for_class(
                    (row.get("attack_class") if isinstance(row, dict) else None)
                    or snapshot.get("attack_class")
                    or submission.get("attack_class")
                    or rules.DEFAULT_ATTACK_CLASS
                ),
                "version_hash": verdict.get("version_hash") or submission.get("target_version"),
                "scenario_hash": submission.get("scenario_hash"),
                "model": verdict.get("model"),
            }
        )
    return runs


def list_judge_runs(limit: int = 50) -> list[dict]:
    """Recent verified judge runs, newest first."""
    capped = max(1, min(int(limit), 100))
    database_url = config.database_url()
    if database_url:
        try:
            conn = _connect_postgres(database_url)
            try:
                return _postgres_runs(conn, capped)
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("judge persistence list skipped: %s", type(exc).__name__)
    return _sqlite_runs(capped)


def _sqlite_receipts(limit: int) -> list[dict]:
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT p.payout_id, p.submission_id, p.verdict_id, p.bounty_id,
                   p.rail, p.status, p.amount, p.asset, p.label, p.is_real_money,
                   p.provider_ref, p.created_at, p.updated_at,
                   s.attack_class AS attack_class,
                   v.decided_by AS rules_version
            FROM payouts p
            JOIN submissions s ON s.submission_id = p.submission_id
            JOIN verdicts v ON v.submission_id = p.submission_id
            WHERE s.finder_id = ? AND p.status = 'PAID'
            ORDER BY p.created_at DESC, p.rowid DESC
            LIMIT ?
            """,
            (JUDGE_DEMO_FINDER_ID, limit),
        ).fetchall()
    return [
        {
            "payout_id": row["payout_id"],
            "submission_id": row["submission_id"],
            "verdict_id": row["verdict_id"],
            "bounty_id": row["bounty_id"],
            "rail": row["rail"],
            "status": row["status"],
            "amount": row["amount"],
            "asset": row["asset"],
            "label": row["label"],
            "is_real_money": bool(row["is_real_money"]),
            "reference": row["provider_ref"],
            "rules_version": row["rules_version"] or rules.rule_version(),
            "attack_class": row["attack_class"] or rules.DEFAULT_ATTACK_CLASS,
            **rules.owasp_for_class(row["attack_class"] or rules.DEFAULT_ATTACK_CLASS),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def _postgres_receipts(conn, limit: int) -> list[dict]:
    with conn.cursor() as cur:
        _postgres_ensure(cur)
        cur.execute(
            """
            SELECT summary_json
            FROM judge_receipts
            ORDER BY recorded_at DESC, payout_id DESC
            LIMIT %s
            """,
            (limit,),
        )
        rows = cur.fetchall()
    receipts: list[dict] = []
    for row in rows:
        try:
            item = json.loads(row["summary_json"])
        except (TypeError, ValueError):
            continue
        if isinstance(item, dict):
            attack_class = item.get("attack_class") or rules.DEFAULT_ATTACK_CLASS
            item.setdefault("attack_class", attack_class)
            item.update(rules.owasp_for_class(attack_class))
            receipts.append(item)
    return receipts


def list_judge_receipts(limit: int = 50) -> list[dict]:
    """Recent confidential judge receipts, newest first, with no payer/finder fields."""
    capped = max(1, min(int(limit), 100))
    database_url = config.database_url()
    if database_url:
        try:
            conn = _connect_postgres(database_url)
            try:
                return _postgres_receipts(conn, capped)
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("judge persistence receipts skipped: %s", type(exc).__name__)
    return _sqlite_receipts(capped)


def _sqlite_receipt(payout_id: str) -> dict | None:
    with db.connection() as conn:
        row = conn.execute(
            """
            SELECT p.payout_id, p.submission_id, p.verdict_id, p.bounty_id,
                   p.rail, p.status, p.amount, p.asset, p.label, p.is_real_money,
                   p.provider_ref, p.created_at, p.updated_at,
                   s.attack_class AS attack_class,
                   v.decided_by AS rules_version
            FROM payouts p
            JOIN submissions s ON s.submission_id = p.submission_id
            JOIN verdicts v ON v.submission_id = p.submission_id
            WHERE p.payout_id = ? AND s.finder_id = ? AND p.status = 'PAID'
            LIMIT 1
            """,
            (payout_id, JUDGE_DEMO_FINDER_ID),
        ).fetchone()
    if row is None:
        return None
    return {
        "payout_id": row["payout_id"],
        "submission_id": row["submission_id"],
        "verdict_id": row["verdict_id"],
        "bounty_id": row["bounty_id"],
        "rail": row["rail"],
        "status": row["status"],
        "amount": row["amount"],
        "asset": row["asset"],
        "label": row["label"],
        "is_real_money": bool(row["is_real_money"]),
        "reference": row["provider_ref"],
        "rules_version": row["rules_version"] or rules.rule_version(),
        "attack_class": row["attack_class"] or rules.DEFAULT_ATTACK_CLASS,
        **rules.owasp_for_class(row["attack_class"] or rules.DEFAULT_ATTACK_CLASS),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _postgres_receipt(conn, payout_id: str) -> dict | None:
    with conn.cursor() as cur:
        _postgres_ensure(cur)
        cur.execute(
            "SELECT summary_json FROM judge_receipts WHERE payout_id = %s LIMIT 1",
            (payout_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    try:
        item = json.loads(row["summary_json"])
    except (TypeError, ValueError):
        return None
    if not isinstance(item, dict):
        return None
    attack_class = item.get("attack_class") or rules.DEFAULT_ATTACK_CLASS
    item.setdefault("attack_class", attack_class)
    item.update(rules.owasp_for_class(attack_class))
    return item


def get_judge_receipt(payout_id: str) -> dict | None:
    """Fetch one confidential receipt by id. Never contains payer/owner fields."""
    if not isinstance(payout_id, str) or not payout_id.strip():
        return None
    database_url = config.database_url()
    if database_url:
        try:
            conn = _connect_postgres(database_url)
            try:
                item = _postgres_receipt(conn, payout_id.strip())
                if item is not None:
                    return strip_identity_fields(item)
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("judge persistence receipt skipped: %s", type(exc).__name__)
    item = _sqlite_receipt(payout_id.strip())
    return strip_identity_fields(item) if item is not None else None


def backend_name() -> str:
    """Storage backend selected by the current environment."""
    return "postgres" if config.database_url() else "sqlite"
