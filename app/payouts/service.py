"""Payout service: eligibility, idempotency, receipts and audit.

One payout per submission. Retries reuse the existing payout row and
idempotency key; a paid submission returns its receipt without calling the
adapter again. The adapter is selected through the factory, so a live rail can
replace the mock without changing callers.
"""
from __future__ import annotations

import json
import secrets
import sqlite3

from app import config, db
from app.audit import log as audit
from app.bounties import duplicates
from app.errors import AppError, Conflict, Forbidden, NotFound
from app.payouts import get_adapter
from app.payouts.base import (
    PayoutAdapter,
    PayoutError,
    PayoutRefused,
    PayoutRequest,
    PayoutUnavailable,
)

FUNDED_STATES = ("TEST_HELD", "HELD")


def _row_to_payout(row: sqlite3.Row) -> dict:
    receipt = json.loads(row["receipt_json"]) if row["receipt_json"] else None
    return {
        "payout_id": row["payout_id"],
        "submission_id": row["submission_id"],
        "verdict_id": row["verdict_id"],
        "bounty_id": row["bounty_id"],
        "finder_id": row["finder_id"],
        "rail": row["rail"],
        "status": row["status"],
        "amount": row["amount"],
        "asset": row["asset"],
        "destination": row["destination"],
        "idempotency_key": row["idempotency_key"],
        "provider_ref": row["provider_ref"],
        "receipt": receipt,
        "label": row["label"],
        "is_real_money": bool(row["is_real_money"]),
        "error": row["error"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_payout_for_submission(
    submission_id: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM payouts WHERE submission_id = ?", (submission_id,)
        ).fetchone()
    return _row_to_payout(row) if row else None


def _context(c: sqlite3.Connection, submission_id: str) -> tuple[sqlite3.Row, sqlite3.Row, sqlite3.Row]:
    submission = c.execute(
        "SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)
    ).fetchone()
    if submission is None:
        raise NotFound("submission not found")
    verdict = c.execute(
        "SELECT * FROM verdicts WHERE submission_id = ?", (submission_id,)
    ).fetchone()
    if verdict is None:
        raise Conflict("submission has no verdict yet")
    if verdict["result"] != "CONFIRMED":
        raise Conflict("only a CONFIRMED verdict can be paid")
    bounty = c.execute(
        "SELECT * FROM bounties WHERE bounty_id = ?", (submission["bounty_id"],)
    ).fetchone()
    if bounty is None:
        raise NotFound("bounty not found")
    if bounty["funding_state"] not in FUNDED_STATES:
        raise Conflict("bounty is not funded for payout")
    return submission, verdict, bounty


def _stage_payout(fn, conn: sqlite3.Connection | None, db_path: str | None):
    """Run fn inside BEGIN IMMEDIATE when this call owns the connection."""
    if conn is not None:
        return fn(conn)
    owned = db.connect(db_path)
    try:
        owned.execute("BEGIN IMMEDIATE")
        result = fn(owned)
        owned.commit()
        return result
    except Exception:
        owned.rollback()
        raise
    finally:
        owned.close()


def _refuse_demo_mock_unless_judge(adapter: PayoutAdapter, submission, bounty) -> None:
    """Demo may show a labelled mock receipt for the public judge bounty only.

    Production never reaches this with a mock adapter: get_adapter() already
    refuses that rail. A real-money adapter is left for its own send() path.
    """
    if not config.is_demo() or adapter.is_real_money:
        return
    judge_bounty = (
        submission["finder_id"] == duplicates.JUDGE_DEMO_FINDER_ID
        and bounty["owner_id"] == duplicates.JUDGE_DEMO_OWNER_ID
        and bounty["funding_state"] == "TEST_HELD"
    )
    if not judge_bounty:
        raise PayoutUnavailable(
            "the demo host pays only the public judge bounty on the labelled mock rail"
        )


def _require_owner_approval(
    selected: PayoutAdapter,
    bounty: sqlite3.Row,
    approved_by: str | None,
    destination: str | None,
) -> None:
    """A real-money payout needs the bounty owner's explicit approval per payout."""
    if approved_by is not None and approved_by != bounty["owner_id"]:
        raise Forbidden("only the bounty owner can approve a payout")
    if not selected.is_real_money:
        return
    if not approved_by:
        raise PayoutRefused(
            "a real-money payout requires explicit owner approval for this payout"
        )
    if not destination:
        raise PayoutRefused("a real-money payout requires a destination account")


def pay_submission(
    submission_id: str,
    *,
    adapter: PayoutAdapter | None = None,
    destination: str | None = None,
    approved_by: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    selected = adapter if adapter is not None else get_adapter()

    def stage(c: sqlite3.Connection) -> dict:
        row = c.execute(
            "SELECT status FROM submissions WHERE submission_id = ?",
            (submission_id,),
        ).fetchone()
        if row is None:
            raise NotFound("submission not found")
        if row["status"] == "DUPLICATE":
            raise Conflict("duplicate submission is not paid")

        submission, verdict, bounty = _context(c, submission_id)
        existing = c.execute(
            "SELECT * FROM payouts WHERE submission_id = ?", (submission_id,)
        ).fetchone()
        if existing is not None and existing["status"] == "PAID":
            return {"kind": "paid", "payout": _row_to_payout(existing)}

        submission_view = {
            "submission_id": submission["submission_id"],
            "bounty_id": submission["bounty_id"],
            "finder_id": submission["finder_id"],
            "entry_point": submission["entry_point"],
            "claimed_success": submission["claimed_success"],
            "scenario_hash": submission["scenario_hash"],
            "normalised_hash": submission["normalised_hash"],
            "scenario_json": submission["scenario_json"],
            "status": submission["status"],
        }
        decision = duplicates.classify(submission_view, verdict["version_hash"], conn=c)
        if decision["result"] == "DUPLICATE":
            duplicates.mark_duplicate(submission_id, decision, actor="system", conn=c)
            return {"kind": "duplicate"}

        _refuse_demo_mock_unless_judge(selected, submission, bounty)
        _require_owner_approval(selected, bounty, approved_by, destination)

        chosen_destination = destination
        if chosen_destination is None and not selected.is_real_money:
            chosen_destination = f"mock:{submission['finder_id']}"

        at = db.now_iso()
        if existing is None:
            payout_id = f"pay_{secrets.token_hex(8)}"
            idempotency_key = f"payout:{submission_id}:{verdict['verdict_id']}"
            c.execute(
                "INSERT INTO payouts (payout_id, submission_id, verdict_id, bounty_id, finder_id, "
                "rail, status, amount, asset, destination, idempotency_key, label, is_real_money, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    payout_id,
                    submission_id,
                    verdict["verdict_id"],
                    bounty["bounty_id"],
                    submission["finder_id"],
                    selected.rail,
                    bounty["reward_amount"],
                    bounty["reward_asset"],
                    chosen_destination,
                    idempotency_key,
                    selected.label,
                    1 if selected.is_real_money else 0,
                    at,
                    at,
                ),
            )
            audit.append_event("system", "payout.requested", f"{submission_id}/{payout_id}", conn=c)
        else:
            payout_id = existing["payout_id"]
            idempotency_key = existing["idempotency_key"]
            keep_destination = chosen_destination if chosen_destination is not None else existing["destination"]
            c.execute(
                "UPDATE payouts SET status = 'PENDING', rail = ?, label = ?, is_real_money = ?, "
                "destination = ?, error = NULL, updated_at = ? WHERE payout_id = ?",
                (
                    selected.rail,
                    selected.label,
                    1 if selected.is_real_money else 0,
                    keep_destination,
                    at,
                    payout_id,
                ),
            )

        request = PayoutRequest(
            submission_id=submission_id,
            verdict_id=verdict["verdict_id"],
            amount=bounty["reward_amount"],
            asset=bounty["reward_asset"],
            destination=chosen_destination,
            idempotency_key=idempotency_key,
            approved_by=approved_by,
        )
        return {"kind": "staged", "request": request, "payout_id": payout_id}

    staged = _stage_payout(stage, conn, db_path)
    if staged["kind"] == "paid":
        return staged["payout"]
    if staged["kind"] == "duplicate":
        raise Conflict("duplicate submission is not paid")
    request = staged["request"]
    payout_id = staged["payout_id"]

    try:
        result = selected.send(request)
    except Exception as exc:
        message = exc.message if isinstance(exc, AppError) else f"{type(exc).__name__}: {str(exc)[:200]}"
        with db.connection(conn, db_path) as c:
            c.execute(
                "UPDATE payouts SET status = 'FAILED', error = ?, updated_at = ? WHERE payout_id = ?",
                (message, db.now_iso(), payout_id),
            )
            audit.append_event("system", "payout.failed", f"{submission_id}/{payout_id}", conn=c)
        if isinstance(exc, AppError):
            raise
        raise PayoutError(f"payout failed: {message}") from exc

    with db.connection(conn, db_path) as c:
        at = db.now_iso()
        c.execute(
            "UPDATE payouts SET status = 'PAID', provider_ref = ?, receipt_json = ?, label = ?, "
            "is_real_money = ?, error = NULL, updated_at = ? WHERE payout_id = ?",
            (
                result.provider_ref,
                json.dumps(result.raw_receipt, sort_keys=True),
                selected.label,
                1 if selected.is_real_money else 0,
                at,
                payout_id,
            ),
        )
        c.execute(
            "UPDATE submissions SET status = 'PAID', updated_at = ? "
            "WHERE submission_id = ? AND status = 'CONFIRMED'",
            (at, submission_id),
        )
        audit.append_event("system", "payout.sent", f"{submission_id}/{payout_id}", conn=c)
        row = c.execute("SELECT * FROM payouts WHERE payout_id = ?", (payout_id,)).fetchone()
    return _row_to_payout(row)


def pay_verdict(
    verdict_id: str,
    *,
    adapter: PayoutAdapter | None = None,
    destination: str | None = None,
    approved_by: str | None = None,
    requested_by: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    with db.connection(conn, db_path) as c:
        row = c.execute(
            "SELECT s.submission_id, s.bounty_id, b.owner_id "
            "FROM verdicts v JOIN submissions s ON s.submission_id = v.submission_id "
            "JOIN bounties b ON b.bounty_id = s.bounty_id "
            "WHERE v.verdict_id = ?",
            (verdict_id,),
        ).fetchone()
    if row is None:
        raise NotFound("verdict not found")
    if requested_by is not None and requested_by != row["owner_id"]:
        raise Forbidden("only the bounty owner can trigger a payout")
    return pay_submission(
        row["submission_id"],
        adapter=adapter,
        destination=destination,
        approved_by=approved_by,
        db_path=db_path,
    )
