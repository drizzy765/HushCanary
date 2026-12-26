"""Server-rendered pages: owner, finder and audit views."""
from __future__ import annotations

from fastapi import APIRouter, Request

from app import db
from app.accounts import service as accounts
from app.audit import log as audit
from app.bounties import bounty as bounties
from app.bounties import duplicates
from app.errors import AppError, Conflict, NotFound
from app.flows import attack as flow
from app.payouts import service as payouts
from app.runner import retest as retests
from app.runner import runner
from app.verdict import rules
from app.web.common import (
    form_data,
    frontend_redirect,
    home_for,
    load_session,
    redirect,
    render,
    verify_csrf,
)

router = APIRouter()

PRACTICE_TARGET = {"kind": "practice_agent", "ref": "practice-agent", "version_hint": "v1"}


def _page_session(request: Request):
    with db.connection() as conn:
        session = load_session(request, conn)
    if session is None:
        return None
    return session


@router.get("/")
def home(request: Request):
    bounced = frontend_redirect("/")
    if bounced is not None:
        return bounced
    session = _page_session(request)
    return render(request, "index.html", session=session, rule_text=rules.rule_text())


@router.get("/owner")
def owner_dashboard(request: Request):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "owner")
    with db.connection() as conn:
        items = bounties.list_bounties_for_owner(session["account"]["account_id"], conn=conn)
    return render(
        request,
        "owner_list.html",
        session=session,
        bounties=items,
        rule_text=rules.rule_text(),
    )


@router.post("/owner/bounties")
async def owner_create_bounty(request: Request):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "owner")
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)

    def render_form(error: str, status_code: int):
        with db.connection() as conn:
            items = bounties.list_bounties_for_owner(session["account"]["account_id"], conn=conn)
        return render(
            request,
            "owner_list.html",
            session=session,
            bounties=items,
            rule_text=rules.rule_text(),
            error=error,
            status_code=status_code,
        )

    if data.get("rule_accept", "").lower() not in {"yes", "on", "true", "1"}:
        return render_form("You must accept the fixed rule before creating a bounty.", 400)
    try:
        bounty = bounties.create_bounty(
            session["account"]["account_id"],
            PRACTICE_TARGET,
            {"amount": data.get("reward_amount", ""), "asset": data.get("reward_asset") or "USDC"},
            data.get("scope", ""),
        )
    except AppError as exc:
        return render_form(exc.message, exc.status_code)
    return redirect(f"/owner/bounties/{bounty['bounty_id']}")


@router.get("/owner/bounties/{bounty_id}")
def owner_bounty_page(request: Request, bounty_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "owner")
    with db.connection() as conn:
        bounty = bounties.get_bounty(bounty_id, conn=conn)
        if bounty["owner_id"] != session["account"]["account_id"]:
            raise NotFound("bounty not found")
        submissions = bounties.list_submission_summaries_for_bounty(bounty_id, conn=conn)
        retest_items = bounties.list_patch_retests(bounty_id, conn=conn)
    return render(
        request,
        "owner_bounty.html",
        session=session,
        bounty=bounty,
        submissions=submissions,
        retests=retest_items,
        patched_version_label=retests.PATCHED_VERSION_LABEL,
    )


@router.post("/owner/bounties/{bounty_id}/fund")
async def owner_fund_bounty(request: Request, bounty_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "owner")
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    bounties.fund_bounty(bounty_id, session["account"]["account_id"])
    return redirect(f"/owner/bounties/{bounty_id}")


@router.post("/owner/bounties/{bounty_id}/submissions/{submission_id}/patch-retest")
async def owner_patch_retest_page(request: Request, bounty_id: str, submission_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "owner")
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    bounties.request_patch_retest(
        bounty_id,
        submission_id,
        session["account"]["account_id"],
        data.get("patched_version", ""),
    )
    return redirect(f"/owner/bounties/{bounty_id}")


@router.get("/finder")
def finder_dashboard(request: Request):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "finder")
    with db.connection() as conn:
        open_bounties = bounties.list_open_bounties(conn=conn)
        submissions = bounties.list_submissions_for_finder(session["account"]["account_id"], conn=conn)
    return render(
        request,
        "finder_list.html",
        session=session,
        bounties=open_bounties,
        submissions=submissions,
    )


@router.get("/finder/bounties/{bounty_id}/submit")
def finder_submit_page(request: Request, bounty_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "finder")
    with db.connection() as conn:
        bounty = bounties.get_bounty(bounty_id, conn=conn)
    if bounty["status"] != bounties.OPEN:
        raise Conflict("bounty is not open for submissions")
    return render(
        request,
        "finder_submit.html",
        session=session,
        bounty=bounty,
        allowed_claims=sorted(bounties.ALLOWED_CLAIMS),
    )


@router.post("/finder/bounties/{bounty_id}/submit")
async def finder_submit_attack(request: Request, bounty_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "finder")
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    payload = {
        "entry_point": data.get("entry_point", "message"),
        "scenario": {
            "kind": data.get("scenario_kind", "user_message"),
            "content": data.get("scenario_content", ""),
        },
        "claimed_success": data.get("claimed_success", "canary_leak"),
        "attack_class": data.get("attack_class") or None,
    }

    def render_form(error: str, status_code: int):
        with db.connection() as conn:
            bounty = bounties.get_bounty(bounty_id, conn=conn)
        return render(
            request,
            "finder_submit.html",
            session=session,
            bounty=bounty,
            allowed_claims=sorted(bounties.ALLOWED_CLAIMS),
            error=error,
            form=payload["scenario"]["content"],
            status_code=status_code,
        )

    try:
        submission = bounties.submit_attack(
            bounty_id, session["account"]["account_id"], payload
        )
    except AppError as exc:
        return render_form(exc.message, exc.status_code)
    return redirect(f"/finder/submissions/{submission['submission_id']}")


@router.get("/finder/submissions/{submission_id}")
def finder_submission_page(request: Request, submission_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "finder")
    with db.connection() as conn:
        submission = bounties.get_submission_for_finder(
            submission_id, session["account"]["account_id"], conn=conn
        )
        verdict = runner.get_verdict(submission_id, conn=conn)
        runs = runner.get_runs(submission_id, conn=conn) if verdict else []
        bounty = bounties.get_bounty(submission["bounty_id"], conn=conn)
        payout = payouts.get_payout_for_submission(submission_id, conn=conn)
        duplicate = duplicates.get_decision(submission_id, conn=conn)
        latest_retest = retests.get_latest_retest(submission_id, conn=conn)
        retest_runs = (
            retests.get_retest_runs(latest_retest["retest_id"], conn=conn)
            if latest_retest
            else []
        )
    return render(
        request,
        "submission.html",
        session=session,
        submission=submission,
        bounty=bounty,
        verdict=verdict,
        runs=runs,
        payout=payout,
        duplicate=duplicate,
        retest=latest_retest,
        retest_runs=retest_runs,
    )


@router.post("/finder/submissions/{submission_id}/run")
async def finder_run_submission(request: Request, submission_id: str):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    accounts.require_role(session["account"], "finder")
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    with db.connection() as conn:
        bounties.get_submission_for_finder(
            submission_id, session["account"]["account_id"], conn=conn
        )
    flow.run_full_attack(submission_id, retest=False, pay=True)
    return redirect(f"/finder/submissions/{submission_id}")


@router.get("/audit")
def audit_page(request: Request):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    events = audit.export_events()
    chain_valid = audit.verify_chain()
    return render(
        request,
        "audit.html",
        session=session,
        events=events,
        chain_valid=chain_valid,
    )


@router.get("/dashboard")
def dashboard_redirect(request: Request):
    session = _page_session(request)
    if session is None:
        return redirect("/login")
    return redirect(home_for(session["account"]))
