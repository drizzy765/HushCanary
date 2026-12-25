"""Sign-in routes: GitHub OAuth + email magic link, role selection, logout."""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Request

from app import config, db
from app.accounts import magic_link, oauth
from app.accounts import service as accounts
from app.errors import Conflict, Unauthorized, ValidationError
from app.web.common import (
    OAUTH_COOKIE,
    PENDING_COOKIE,
    SESSION_COOKIE,
    form_data,
    frontend_redirect,
    home_for,
    load_session,
    redirect,
    render,
    set_pending_cookie,
    set_session_cookie,
    verify_csrf,
)

router = APIRouter()

_ERRORS = {
    "github": "GitHub sign-in did not complete. Please try again.",
    "link": "That sign-in link is invalid, used already, or expired.",
    "signup": "Start sign-in again to create your account.",
}


@router.get("/login")
def login_page(request: Request, sent: str | None = None, error: str | None = None):
    bounced = frontend_redirect("/")
    if bounced is not None:
        return bounced
    with db.connection() as conn:
        session = load_session(request, conn)
    if session is not None:
        return redirect(home_for(session["account"]))
    return render(
        request,
        "login.html",
        message="If that email can sign in, a sign-in link has been sent." if sent else None,
        error=_ERRORS.get(error or ""),
    )


@router.get("/auth/github/start")
def github_start(request: Request):
    try:
        started = oauth.start_github_oauth()
    except RuntimeError:
        return render(
            request,
            "login.html",
            error="GitHub sign-in is not configured on this server.",
            status_code=503,
        )
    response = redirect(started["authorize_url"])
    response.set_cookie(
        OAUTH_COOKIE,
        accounts.sign_cookie_value(started["state"]),
        max_age=accounts.OAUTH_STATE_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=config.session_cookie_secure(),
        path="/",
    )
    return response


@router.get("/auth/github/callback")
def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error or not code or not state:
        return redirect("/login?error=github")
    cookie_raw = accounts.verify_cookie_value(request.cookies.get(OAUTH_COOKIE) or "")
    if not cookie_raw or not hmac.compare_digest(cookie_raw, state):
        return redirect("/login?error=github")
    if not oauth.consume_github_state(state):
        return redirect("/login?error=github")
    try:
        identity = oauth.fetch_github_identity(code)
    except (Unauthorized, RuntimeError):
        return redirect("/login?error=github")

    existing = accounts.find_identity("github", identity["subject"])
    if existing is not None:
        session = accounts.create_session(existing["account_id"])
        response = redirect(home_for(existing))
        set_session_cookie(response, session)
        response.delete_cookie(OAUTH_COOKIE, path="/")
        return response

    raw_pending = accounts.create_pending_signup(
        "github", identity["subject"], identity["display_name"], identity["email"]
    )
    response = redirect("/signup/role")
    set_pending_cookie(response, raw_pending)
    response.delete_cookie(OAUTH_COOKIE, path="/")
    return response


@router.post("/auth/email/start")
async def email_start(request: Request):
    with db.connection() as conn:
        session = load_session(request, conn)
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    try:
        normalized = accounts.normalize_email(data.get("email", ""))
    except ValidationError:
        return render(
            request, "login.html", session=session, error="Enter a valid email address.", status_code=400
        )
    try:
        magic_link.request_magic_link(normalized)
    except RuntimeError:
        return render(
            request,
            "login.html",
            session=session,
            error="Email sign-in is not configured on this server.",
            status_code=503,
        )
    return redirect("/login?sent=1")


@router.get("/auth/email/verify")
def email_verify(request: Request, token: str | None = None):
    email = magic_link.verify_magic_link(token or "")
    if email is None:
        return redirect("/login?error=link")
    existing = accounts.find_identity("email", email)
    if existing is not None:
        session = accounts.create_session(existing["account_id"])
        response = redirect(home_for(existing))
        set_session_cookie(response, session)
        return response
    raw_pending = accounts.create_pending_signup("email", email, None, email)
    response = redirect("/signup/role")
    set_pending_cookie(response, raw_pending)
    return response


@router.get("/signup/role")
def signup_role_page(request: Request):
    with db.connection() as conn:
        session = load_session(request, conn)
        raw = accounts.verify_cookie_value(request.cookies.get(PENDING_COOKIE) or "")
        pending = accounts.peek_pending_signup(raw, conn=conn) if raw else None
    if pending is None:
        return redirect("/login?error=signup")
    return render(request, "signup_role.html", session=session, pending=pending)


@router.post("/signup/role")
async def signup_role_submit(request: Request):
    with db.connection() as conn:
        session = load_session(request, conn)
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    raw = accounts.verify_cookie_value(request.cookies.get(PENDING_COOKIE) or "")
    role = data.get("role", "")
    display_name = data.get("display_name", "")

    with db.connection() as conn:
        pending = accounts.peek_pending_signup(raw, conn=conn) if raw else None
    if pending is None:
        return redirect("/login?error=signup")

    try:
        if role not in accounts.ROLES:
            raise ValidationError("Choose owner or finder.")
        cleaned_name = accounts.validate_display_name(display_name)
        with db.connection() as conn:
            consumed = accounts.consume_pending_signup(raw, conn=conn)
            if consumed is None:
                raise ValidationError("Sign-up expired. Request a new link.")
            account = accounts.create_account_with_identity(
                role,
                cleaned_name,
                consumed["provider"],
                consumed["subject"],
                email=consumed["email"],
                conn=conn,
            )
            new_session = accounts.create_session(account["account_id"], conn=conn)
    except ValidationError as exc:
        with db.connection() as conn:
            still_pending = accounts.peek_pending_signup(raw, conn=conn) if raw else None
        if still_pending is None:
            return redirect("/login?error=signup")
        return render(
            request,
            "signup_role.html",
            session=session,
            pending=still_pending,
            error=exc.message,
            status_code=400,
        )
    except Conflict:
        return redirect("/login?error=signup")

    response = redirect(home_for(account))
    set_session_cookie(response, new_session)
    response.delete_cookie(PENDING_COOKIE, path="/")
    return response


@router.post("/logout")
async def logout(request: Request):
    with db.connection() as conn:
        session = load_session(request, conn)
    data = await form_data(request)
    verify_csrf(request, data.get("csrf_token"), session)
    accounts.revoke_session(request.cookies.get(SESSION_COOKIE))
    response = redirect("/login")
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
