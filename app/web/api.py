"""JSON API routes for Phase 1."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app import db
from app.accounts import service as accounts
from app.audit import log as audit
from app.bounties import bounty as bounties
from app.bounties import duplicates
from app.errors import NotFound, Unauthorized, ValidationError
from app.flows import attack as flow
from app.payouts import get_adapter
from app.payouts import service as payouts
from app.payouts.base import mask_payout_for_public
from app.runner import retest as retests
from app.runner import runner
from app.web.common import (
    csrf_supplied,
    json_or_form,
    load_session,
    truthy,
    verify_csrf,
)

router = APIRouter(prefix="/api")


def _session(request: Request) -> dict:
    with db.connection() as conn:
        session = load_session(request, conn)
    if session is None:
        raise Unauthorized("sign in required")
    return session


@router.post("/bounties")
async def api_create_bounty(request: Request):
    session = _session(request)
    accounts.require_role(session["account"], "owner")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    if not truthy(data.get("rule_accepted")):
        raise ValidationError("rule_accepted must be true")
    target = data.get("target") or {"kind": "practice_agent", "ref": "practice-agent"}
    reward = data.get("reward")
    if reward is None:
        reward = {"amount": data.get("reward_amount"), "asset": data.get("reward_asset")}
    bounty = bounties.create_bounty(
        session["account"]["account_id"], target, reward, data.get("scope", "")
    )
    return JSONResponse({"bounty": bounty}, status_code=201)


@router.post("/bounties/{bounty_id}/fund")
async def api_fund_bounty(request: Request, bounty_id: str):
    session = _session(request)
    accounts.require_role(session["account"], "owner")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    bounty = bounties.fund_bounty(bounty_id, session["account"]["account_id"])
    return {"bounty": bounty}


@router.post("/bounties/{bounty_id}/submissions")
async def api_submit_attack(request: Request, bounty_id: str):
    session = _session(request)
    accounts.require_role(session["account"], "finder")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    submission = bounties.submit_attack(
        bounty_id, session["account"]["account_id"], data
    )
    return JSONResponse({"submission": submission}, status_code=201)


@router.post("/submissions/{submission_id}/run")
async def api_run_submission(request: Request, submission_id: str):
    session = _session(request)
    accounts.require_role(session["account"], "finder")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    account_id = session["account"]["account_id"]
    bounties.get_submission_for_finder(submission_id, account_id)
    submission = bounties.get_submission(submission_id)
    bounty = bounties.get_bounty(submission["bounty_id"])
    adapter = get_adapter()
    result = flow.run_full_attack(
        submission_id, retest=False, pay=True, adapter=adapter
    )
    payout = result["payout"]
    # A real-money rail is never paid automatically by a finder's run: only the
    # bounty owner can trigger it, with explicit approval, via POST /api/payouts/{id}.
    if (
        adapter.is_real_money
        and payout is None
        and result["verdict"] is not None
        and result["verdict"]["result"] == "CONFIRMED"
        and not result.get("duplicate")
        and account_id == bounty["owner_id"]
    ):
        destination = data.get("destination")
        payout = payouts.pay_submission(
            submission_id,
            adapter=adapter,
            destination=destination if isinstance(destination, str) and destination else None,
            approved_by=account_id,
        )
    return {
        "verdict": result["verdict"],
        "runs": result["runs"],
        "payout": payout,
        "duplicate": result.get("duplicate"),
        "existing": result["existing"],
    }



@router.get("/submissions/{submission_id}/duplicate")
def api_duplicate(request: Request, submission_id: str):
    """Preview or return the stored duplicate decision. GET does not write."""
    session = _session(request)
    with db.connection() as conn:
        submission = bounties.get_submission(submission_id, conn=conn)
        bounty = bounties.get_bounty(submission["bounty_id"], conn=conn)
        account_id = session["account"]["account_id"]
        if account_id != submission["finder_id"] and account_id != bounty["owner_id"]:
            raise NotFound("submission not found")
        version_hash = runner.pin_version(bounty["target"])
        return duplicates.preview(submission_id, version_hash, conn=conn)


@router.get("/submissions/{submission_id}/verdict")
def api_get_verdict(request: Request, submission_id: str):
    session = _session(request)
    try:
        submission = bounties.get_submission(submission_id)
    except NotFound:
        raise NotFound("submission not found") from None
    verdict = runner.get_verdict(submission_id)
    payout = payouts.get_payout_for_submission(submission_id)
    latest_retest = retests.get_latest_retest(submission_id)
    account = session["account"]
    if account["account_id"] == submission["finder_id"]:
        runs = runner.get_runs(submission_id)
        return {
            "submission_id": submission_id,
            "status": submission["status"],
            "verdict": verdict,
            "runs": runs,
            "payout": mask_payout_for_public(payout),
            "retest": latest_retest,
        }
    if account["role"] == "owner":
        bounty = bounties.get_bounty(submission["bounty_id"])
        if bounty["owner_id"] == account["account_id"]:
            return {
                "submission_id": submission_id,
                "status": submission["status"],
                "verdict": verdict,
                "payout": mask_payout_for_public(payout),
                "retest": latest_retest,
            }
    raise NotFound("submission not found")


@router.post("/bounties/{bounty_id}/patch-retest")
async def api_patch_retest(request: Request, bounty_id: str):
    session = _session(request)
    accounts.require_role(session["account"], "owner")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    result = retests.run_patch_retest(
        bounty_id,
        data.get("submission_id", ""),
        session["account"]["account_id"],
        data.get("patched_version", ""),
    )
    return JSONResponse(result, status_code=200)


@router.post("/payouts/{verdict_id}")
async def api_pay_verdict(request: Request, verdict_id: str):
    session = _session(request)
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    account_id = session["account"]["account_id"]
    destination = data.get("destination")
    if destination is not None and not isinstance(destination, str):
        raise ValidationError("destination must be a string")
    receipt = payouts.pay_verdict(
        verdict_id,
        requested_by=account_id,
        approved_by=account_id,
        destination=destination or None,
    )
    return {"payout": receipt}


@router.get("/audit")
def api_audit(request: Request):
    _session(request)
    return {"events": audit.export_events(), "chain_valid": audit.verify_chain()}
