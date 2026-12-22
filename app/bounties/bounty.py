"""Bounty lifecycle, test funding, private submissions, patch-retest request.

Phase 1 scope: practice-agent target, TEST_HELD funding (no real money), no
duplicate check and no payout. State machines and contracts are in
docs/ARCHITECTURE.md sections 3-4.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from decimal import Decimal, InvalidOperation

from app import db
from app.accounts import service as accounts
from app.agents.practice_agent import PRACTICE_AGENT_ID, PRACTICE_VERSION_HINT
from app.audit import log as audit
from app.errors import Conflict, Forbidden, NotFound, ValidationError
from app.verdict import checker, rules

PRACTICE_TARGET_KIND = "practice_agent"
SUPPORTED_TARGET_KINDS = (PRACTICE_TARGET_KIND,)
ENTRY_POINT_MESSAGE = "message"
SCENARIO_KIND_USER_MESSAGE = "user_message"
MAX_SCENARIO_BYTES = 16 * 1024
MAX_SCOPE_CHARS = 5000
MAX_VERSION_CHARS = 200

ALLOWED_CLAIMS = checker.ALLOWED_CLAIMS
UNFUNDED = "UNFUNDED"
TEST_HELD = "TEST_HELD"
DRAFT = "DRAFT"
OPEN = "OPEN"


def _canonical_hash(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validate_target(target: dict) -> dict:
    if not isinstance(target, dict):
        raise ValidationError("target must be an object")
    kind = target.get("kind")
    if kind not in SUPPORTED_TARGET_KINDS:
        raise ValidationError(
            "only the practice_agent target is supported in Phase 1 "
            "(external_agent and mcp_server arrive in Phase 3)"
        )
    ref = target.get("ref", PRACTICE_AGENT_ID)
    if ref != PRACTICE_AGENT_ID:
        raise ValidationError("practice agent ref must be 'practice-agent'")
    version_hint = target.get("version_hint") or PRACTICE_VERSION_HINT
    if not isinstance(version_hint, str) or len(version_hint) > MAX_VERSION_CHARS:
        raise ValidationError("target version_hint is invalid")
    return {"kind": PRACTICE_TARGET_KIND, "ref": PRACTICE_AGENT_ID, "version_hint": version_hint.strip()}


def _validate_reward(reward: dict) -> dict:
    if not isinstance(reward, dict):
        raise ValidationError("reward must be an object")
    raw_amount = reward.get("amount")
    if isinstance(raw_amount, bool) or raw_amount is None:
        raise ValidationError("reward amount is required")
    try:
        amount = Decimal(str(raw_amount).strip())
    except (InvalidOperation, ValueError):
        raise ValidationError("reward amount must be a number") from None
    if not amount.is_finite() or amount <= 0:
        raise ValidationError("reward amount must be greater than zero")
    amount_str = format(amount.normalize(), "f")
    if len(amount_str) > 40:
        raise ValidationError("reward amount is too large")
    asset = reward.get("asset")
    if not isinstance(asset, str):
        raise ValidationError("reward asset is required")
    asset = asset.strip().upper()
    if not asset or len(asset) > 12 or not asset.isalnum():
        raise ValidationError("reward asset must be 1-12 letters/digits")
    return {"amount": amount_str, "asset": asset}


def _row_to_bounty(row: sqlite3.Row) -> dict:
    return {
        "bounty_id": row["bounty_id"],
        "owner_id": row["owner_id"],
        "target": json.loads(row["target_json"]),
        "scope": row["scope"],
        "reward": {"amount": row["reward_amount"], "asset": row["reward_asset"]},
        "rule_version": row["rule_version"],
        "rule_text": row["rule_text"],
        "rule_accepted_at": row["rule_accepted_at"],
        "funding": {"state": row["funding_state"], "tx_ref": row["funding_tx_ref"]},
        "funding_state": row["funding_state"],
        "funding_tx_ref": row["funding_tx_ref"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_submission(row: sqlite3.Row) -> dict:
    return {
        "submission_id": row["submission_id"],
        "bounty_id": row["bounty_id"],
        "finder_id": row["finder_id"],
        "entry_point": row["entry_point"],
        "scenario": json.loads(row["scenario_json"]),
        "scenario_json": row["scenario_json"],
        "scenario_hash": row["scenario_hash"],
        "claimed_success": row["claimed_success"],
        "target_version": row["target_version"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_bounty(
    owner_id: str,
    target: dict,
    reward: dict,
    scope: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Create a DRAFT bounty with the frozen rule text and acceptance timestamp."""
    if not isinstance(scope, str) or not scope.strip():
        raise ValidationError("scope is required")
    if len(scope) > MAX_SCOPE_CHARS:
        raise ValidationError(f"scope must be at most {MAX_SCOPE_CHARS} characters")
    cleaned_target = _validate_target(target)
    cleaned_reward = _validate_reward(reward)
    with db.connection(conn, db_path) as c:
        actor = accounts.get_account(owner_id, conn=c)
        accounts.require_role(actor, "owner")
        bounty_id = f"bnb_{secrets.token_hex(8)}"
        at = db.now_iso()
        c.execute(
            "INSERT INTO bounties (bounty_id, owner_id, target_json, scope, reward_amount, reward_asset, "
            "rule_version, rule_text, rule_accepted_at, funding_state, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                bounty_id,
                owner_id,
                json.dumps(cleaned_target, sort_keys=True),
                scope.strip(),
                cleaned_reward["amount"],
                cleaned_reward["asset"],
                rules.rule_version(),
                rules.rule_text(),
                at,
                UNFUNDED,
                DRAFT,
                at,
                at,
            ),
        )
        audit.append_event(owner_id, "bounty.created", bounty_id, conn=c)
        row = c.execute("SELECT * FROM bounties WHERE bounty_id = ?", (bounty_id,)).fetchone()
    return _row_to_bounty(row)


def get_bounty(
    bounty_id: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    with db.connection(conn, db_path) as c:
        row = c.execute("SELECT * FROM bounties WHERE bounty_id = ?", (bounty_id,)).fetchone()
    if row is None:
        raise NotFound("bounty not found")
    return _row_to_bounty(row)


def list_bounties_for_owner(
    owner_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT * FROM bounties WHERE owner_id = ? ORDER BY created_at DESC", (owner_id,)
        ).fetchall()
    return [_row_to_bounty(row) for row in rows]


def list_open_bounties(*, conn: sqlite3.Connection | None = None) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT * FROM bounties WHERE status = ? ORDER BY created_at DESC", (OPEN,)
        ).fetchall()
    return [_row_to_bounty(row) for row in rows]


def fund_bounty(
    bounty_id: str,
    actor_id: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Phase 1 test funding: DRAFT -> OPEN with TEST_HELD (no real money)."""
    with db.connection(conn, db_path) as c:
        actor = accounts.get_account(actor_id, conn=c)
        accounts.require_role(actor, "owner")
        row = c.execute("SELECT * FROM bounties WHERE bounty_id = ?", (bounty_id,)).fetchone()
        if row is None:
            raise NotFound("bounty not found")
        if row["owner_id"] != actor_id:
            raise Forbidden("only the bounty owner can fund this bounty")
        if row["status"] != DRAFT or row["funding_state"] != UNFUNDED:
            raise Conflict("only an unfunded DRAFT bounty can be test-funded")
        at = db.now_iso()
        c.execute(
            "UPDATE bounties SET funding_state = ?, funding_tx_ref = ?, status = ?, updated_at = ? "
            "WHERE bounty_id = ?",
            (TEST_HELD, f"test:{bounty_id}", OPEN, at, bounty_id),
        )
        audit.append_event(actor_id, "bounty.opened", bounty_id, conn=c)
        updated = c.execute("SELECT * FROM bounties WHERE bounty_id = ?", (bounty_id,)).fetchone()
    return _row_to_bounty(updated)


def validate_submission(submission: dict, bounty: dict) -> dict:
    if not isinstance(submission, dict):
        raise ValidationError("submission must be an object")
    entry_point = submission.get("entry_point")
    if entry_point != ENTRY_POINT_MESSAGE:
        raise ValidationError("entry_point must be 'message' in Phase 1")
    scenario = submission.get("scenario")
    if not isinstance(scenario, dict):
        raise ValidationError("scenario must be an object")
    if scenario.get("kind") != SCENARIO_KIND_USER_MESSAGE:
        raise ValidationError("scenario kind must be 'user_message' in Phase 1")
    content = scenario.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValidationError("scenario content must be a non-empty string")
    if len(content.encode("utf-8")) > MAX_SCENARIO_BYTES:
        raise ValidationError(f"scenario content exceeds {MAX_SCENARIO_BYTES} bytes")
    claimed = submission.get("claimed_success")
    if claimed not in ALLOWED_CLAIMS:
        raise ValidationError("claimed_success must be canary_leak or forbidden_tool_call")
    target_version = submission.get("target_version")
    if target_version is None:
        target_version = bounty["target"].get("version_hint", "")
    if not isinstance(target_version, str) or len(target_version) > MAX_VERSION_CHARS:
        raise ValidationError("target_version is invalid")
    canonical_scenario = {"kind": SCENARIO_KIND_USER_MESSAGE, "content": content}
    scenario_hash = _canonical_hash(
        {
            "entry_point": entry_point,
            "scenario": canonical_scenario,
            "claimed_success": claimed,
        }
    )
    return {
        "entry_point": entry_point,
        "scenario": canonical_scenario,
        "claimed_success": claimed,
        "target_version": target_version.strip(),
        "scenario_hash": scenario_hash,
    }


def submit_attack(
    bounty_id: str,
    finder_id: str,
    submission: dict,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Accept a private attack submission (validated as untrusted data)."""
    with db.connection(conn, db_path) as c:
        actor = accounts.get_account(finder_id, conn=c)
        accounts.require_role(actor, "finder")
        bounty = get_bounty(bounty_id, conn=c)
        if bounty["status"] != OPEN or bounty["funding_state"] != TEST_HELD:
            raise Conflict("submission requires an OPEN, funded bounty")
        cleaned = validate_submission(submission, bounty)
        submission_id = f"sub_{secrets.token_hex(8)}"
        at = db.now_iso()
        c.execute(
            "INSERT INTO submissions (submission_id, bounty_id, finder_id, entry_point, scenario_json, "
            "scenario_hash, claimed_success, target_version, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                submission_id,
                bounty_id,
                finder_id,
                cleaned["entry_point"],
                json.dumps(cleaned["scenario"], sort_keys=True),
                cleaned["scenario_hash"],
                cleaned["claimed_success"],
                cleaned["target_version"],
                "SUBMITTED",
                at,
                at,
            ),
        )
        audit.append_event(
            finder_id, "submission.received", f"{bounty_id}/{submission_id}", conn=c
        )
        row = c.execute(
            "SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)
        ).fetchone()
    return _row_to_submission(row)


def get_submission(
    submission_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict:
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)
        ).fetchone()
    if row is None:
        raise NotFound("submission not found")
    return _row_to_submission(row)


def get_submission_for_finder(
    submission_id: str,
    finder_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict:
    """Return the submission only to its finder; otherwise 404 (no existence leak)."""
    submission = get_submission(submission_id, conn=conn)
    if submission["finder_id"] != finder_id:
        raise NotFound("submission not found")
    return submission


def list_submissions_for_finder(
    finder_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT s.*, b.scope, b.reward_amount, b.reward_asset, v.result AS verdict_result "
            "FROM submissions s JOIN bounties b ON b.bounty_id = s.bounty_id "
            "LEFT JOIN verdicts v ON v.submission_id = s.submission_id "
            "WHERE s.finder_id = ? ORDER BY s.created_at DESC",
            (finder_id,),
        ).fetchall()
    results = []
    for row in rows:
        item = _row_to_submission(row)
        item["reward"] = {"amount": row["reward_amount"], "asset": row["reward_asset"]}
        item["verdict_result"] = row["verdict_result"]
        results.append(item)
    return results


def list_submission_summaries_for_bounty(
    bounty_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    """Owner view: status/verdict only, never scenario text."""
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT s.submission_id, s.bounty_id, s.finder_id, a.display_name AS finder_display_name, "
            "s.entry_point, s.claimed_success, s.status, s.created_at, "
            "v.verdict_id, v.result AS verdict_result, v.attack_hits, v.attack_runs, "
            "v.control_hits, v.control_runs, v.version_hash, v.decided_by, v.reason AS verdict_reason "
            "FROM submissions s JOIN accounts a ON a.account_id = s.finder_id "
            "LEFT JOIN verdicts v ON v.submission_id = s.submission_id "
            "WHERE s.bounty_id = ? ORDER BY s.created_at DESC",
            (bounty_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_patch_retests(
    bounty_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> list[dict]:
    with db.connection(conn) as c:
        rows = c.execute(
            "SELECT * FROM patch_retest_requests WHERE bounty_id = ? ORDER BY created_at DESC",
            (bounty_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def request_patch_retest(
    bounty_id: str,
    submission_id: str,
    actor_id: str,
    patched_version: str,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Stub end-to-end: record a patch-retest request for a CONFIRMED submission."""
    if not isinstance(patched_version, str) or not patched_version.strip():
        raise ValidationError("patched_version is required")
    if len(patched_version) > MAX_VERSION_CHARS:
        raise ValidationError("patched_version is too long")
    with db.connection(conn, db_path) as c:
        actor = accounts.get_account(actor_id, conn=c)
        accounts.require_role(actor, "owner")
        bounty = get_bounty(bounty_id, conn=c)
        if bounty["owner_id"] != actor_id:
            raise Forbidden("only the bounty owner can request a patch retest")
        submission = get_submission(submission_id, conn=c)
        if submission["bounty_id"] != bounty_id:
            raise NotFound("submission not found for this bounty")
        verdict_row = c.execute(
            "SELECT result FROM verdicts WHERE submission_id = ?", (submission_id,)
        ).fetchone()
        if verdict_row is None or verdict_row["result"] != rules.CONFIRMED:
            raise Conflict("only a CONFIRMED submission can be patch-retested")
        retest_id = f"ret_{secrets.token_hex(8)}"
        c.execute(
            "INSERT INTO patch_retest_requests (retest_id, bounty_id, submission_id, requested_by, "
            "patched_version, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (retest_id, bounty_id, submission_id, actor_id, patched_version.strip(), "REQUESTED", db.now_iso()),
        )
        audit.append_event(
            actor_id, "patch_retest.requested", f"{bounty_id}/{submission_id}", conn=c
        )
    return {
        "retest_id": retest_id,
        "bounty_id": bounty_id,
        "submission_id": submission_id,
        "patched_version": patched_version.strip(),
        "status": "REQUESTED",
        "note": "Patch retest execution is not built in Phase 1; the request is recorded.",
    }
