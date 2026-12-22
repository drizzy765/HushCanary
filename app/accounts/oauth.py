"""GitHub OAuth sign-in (authorization-code flow).

State is server-side, single-use and short-lived. The token exchange and user
fetch use httpx; tests replace `_make_client` with an httpx MockTransport, so
no test makes a real network call.
"""
from __future__ import annotations

from urllib.parse import urlencode

import httpx

from app import config
from app.accounts import service
from app.errors import Unauthorized

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
USER_URL = "https://api.github.com/user"
EMAILS_URL = "https://api.github.com/user/emails"
OAUTH_STATE_TTL_SECONDS = service.OAUTH_STATE_TTL_SECONDS
SCOPE = "read:user user:email"


def _make_client() -> httpx.Client:
    return httpx.Client(timeout=10)


def start_github_oauth(*, conn=None) -> dict:
    client_id = config.github_client_id()
    if not client_id:
        raise RuntimeError("GITHUB_CLIENT_ID is not configured")
    state = service.issue_login_token(
        "github_state", "github", ttl_seconds=OAUTH_STATE_TTL_SECONDS, conn=conn
    )
    redirect_uri = f"{config.app_base_url()}/auth/github/callback"
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": SCOPE,
            "state": state,
        }
    )
    return {"state": state, "authorize_url": f"{AUTHORIZE_URL}?{query}"}


def consume_github_state(state: str, *, conn=None) -> bool:
    return service.consume_login_token(state, "github_state", conn=conn) is not None


def _pick_email(emails: list, fallback: str | None) -> str | None:
    if isinstance(emails, list):
        for item in emails:
            if isinstance(item, dict) and item.get("primary") and item.get("verified"):
                email = item.get("email")
                if isinstance(email, str) and email:
                    return email
        for item in emails:
            if isinstance(item, dict) and item.get("verified"):
                email = item.get("email")
                if isinstance(email, str) and email:
                    return email
    if isinstance(fallback, str) and fallback:
        return fallback
    return None


def fetch_github_identity(code: str, *, http_client: httpx.Client | None = None) -> dict:
    client_id = config.github_client_id()
    client_secret = config.github_client_secret()
    if not client_id or not client_secret:
        raise RuntimeError("GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET must be configured")
    if not code:
        raise Unauthorized("GitHub sign-in failed")

    owned_client = http_client is None
    client = http_client if http_client is not None else _make_client()
    try:
        try:
            token_resp = client.post(
                TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                },
                headers={"Accept": "application/json"},
            )
        except httpx.HTTPError as exc:
            raise Unauthorized("GitHub sign-in failed") from exc
        if token_resp.status_code >= 400:
            raise Unauthorized("GitHub sign-in failed")
        try:
            token_data = token_resp.json()
        except ValueError as exc:
            raise Unauthorized("GitHub sign-in failed") from exc
        access_token = token_data.get("access_token") if isinstance(token_data, dict) else None
        if not isinstance(access_token, str) or not access_token:
            raise Unauthorized("GitHub sign-in failed")

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
        }
        try:
            user_resp = client.get(USER_URL, headers=headers)
            if user_resp.status_code >= 400:
                raise Unauthorized("GitHub sign-in failed")
            user_data = user_resp.json()
            emails_resp = client.get(EMAILS_URL, headers=headers)
            emails = emails_resp.json() if emails_resp.status_code < 400 else []
        except (httpx.HTTPError, ValueError) as exc:
            raise Unauthorized("GitHub sign-in failed") from exc
    finally:
        if owned_client:
            client.close()

    if not isinstance(user_data, dict):
        raise Unauthorized("GitHub sign-in failed")
    github_id = user_data.get("id")
    if github_id is None:
        raise Unauthorized("GitHub sign-in failed")
    login = user_data.get("login") if isinstance(user_data.get("login"), str) else None
    name = user_data.get("name") if isinstance(user_data.get("name"), str) else None
    fallback_email = user_data.get("email") if isinstance(user_data.get("email"), str) else None
    email = _pick_email(emails, fallback_email)
    try:
        if email:
            email = service.normalize_email(email)
    except Exception:
        email = None
    return {
        "provider": "github",
        "subject": str(github_id),
        "display_name": name or login or f"github-{github_id}",
        "email": email,
        "login": login,
    }
