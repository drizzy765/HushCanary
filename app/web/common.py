"""Shared web helpers: templates, session cookies, CSRF, form parsing."""
from __future__ import annotations

import hmac
import secrets
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app import config
from app.accounts import service as accounts
from app.errors import Forbidden

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)
templates = Jinja2Templates(env=_env)

SESSION_COOKIE = "hc_session"
CSRF_COOKIE = "hc_csrf"
PENDING_COOKIE = "hc_pending"
OAUTH_COOKIE = "hc_oauth_state"


def load_session(request: Request, conn=None) -> dict | None:
    return accounts.resolve_session(request.cookies.get(SESSION_COOKIE), conn=conn)


def home_for(account: dict) -> str:
    return "/owner" if account["role"] == "owner" else "/finder"


def render(
    request: Request,
    name: str,
    *,
    session: dict | None = None,
    status_code: int = 200,
    **context,
) -> HTMLResponse:
    new_csrf = False
    if session is not None:
        token = session["csrf_token"]
    else:
        token = request.cookies.get(CSRF_COOKIE)
        if not token:
            token = secrets.token_urlsafe(24)
            new_csrf = True
    ctx = {
        "request": request,
        "account": session["account"] if session else None,
        "csrf_token": token,
    }
    ctx.update(context)
    response = templates.TemplateResponse(request, name, ctx, status_code=status_code)
    if new_csrf:
        response.set_cookie(
            CSRF_COOKIE,
            token,
            httponly=True,
            samesite="lax",
            secure=config.session_cookie_secure(),
            path="/",
        )
    return response


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def frontend_redirect(path: str = "/") -> RedirectResponse | None:
    """302 to the Vercel UI when the public demo (or FRONTEND_URL) is active."""
    if not config.frontend_redirect_enabled():
        return None
    base = config.frontend_url()
    suffix = path if path.startswith("/") else f"/{path}"
    location = base if suffix == "/" else f"{base}{suffix}"
    return RedirectResponse(location, status_code=302)


def set_session_cookie(response, session: dict) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session["cookie_value"],
        max_age=accounts.SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=config.session_cookie_secure(),
        path="/",
    )


def set_pending_cookie(response, raw_token: str) -> None:
    response.set_cookie(
        PENDING_COOKIE,
        accounts.sign_cookie_value(raw_token),
        max_age=accounts.PENDING_SIGNUP_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=config.session_cookie_secure(),
        path="/",
    )


def verify_csrf(request: Request, supplied: str | None, session: dict | None) -> None:
    expected = session["csrf_token"] if session else request.cookies.get(CSRF_COOKIE)
    if not supplied or not expected or not hmac.compare_digest(str(supplied), expected):
        raise Forbidden("Invalid CSRF token")


async def form_data(request: Request) -> dict:
    form = await request.form()
    return {key: str(value) for key, value in form.items()}


async def json_or_form(request: Request) -> dict:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            data = await request.json()
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}
    return await form_data(request)


def csrf_supplied(request: Request, data: dict | None = None) -> str | None:
    header = request.headers.get("x-csrf-token")
    if header:
        return header
    if data:
        value = data.get("csrf_token")
        if isinstance(value, str):
            return value
    return None


def truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return False
