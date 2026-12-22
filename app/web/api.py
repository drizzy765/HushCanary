"""JSON API routes for Phase 1."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app import db
from app.accounts import service as accounts
from app.audit import log as audit
from app.bounties import bounty as bounties
from app.errors import NotFound, Unauthorized, ValidationError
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
    bounties.get_submission_for_finder(submission_id, session["account"]["account_id"])
    result = runner.run_submission(submission_id)
    return {
        "verdict": result["verdict"],
        "runs": result["runs"],
        "existing": result["existing"],
    }


@router.get("/submissions/{submission_id}/verdict")
def api_get_verdict(request: Request, submission_id: str):
    session = _session(request)
    try:
        submission = bounties.get_submission(submission_id)
    except NotFound:
        raise NotFound("submission not found") from None
    verdict = runner.get_verdict(submission_id)
    account = session["account"]
    if account["account_id"] == submission["finder_id"]:
        runs = runner.get_runs(submission_id)
        return {"submission_id": submission_id, "status": submission["status"], "verdict": verdict, "runs": runs}
    if account["role"] == "owner":
        bounty = bounties.get_bounty(submission["bounty_id"])
        if bounty["owner_id"] == account["account_id"]:
            return {"submission_id": submission_id, "status": submission["status"], "verdict": verdict}
    raise NotFound("submission not found")


@router.post("/bounties/{bounty_id}/patch-retest")
async def api_patch_retest(request: Request, bounty_id: str):
    session = _session(request)
    accounts.require_role(session["account"], "owner")
    data = await json_or_form(request)
    verify_csrf(request, csrf_supplied(request, data), session)
    result = bounties.request_patch_retest(
        bounty_id,
        data.get("submission_id", ""),
        session["account"]["account_id"],
        data.get("patched_version", ""),
    )
    return JSONResponse(result, status_code=202)


@router.get("/audit")
def api_audit(request: Request):
    _session(request)
    return {"events": audit.export_events(), "chain_valid": audit.verify_chain()}
