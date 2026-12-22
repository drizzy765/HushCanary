"""Owner and finder accounts, identities, sessions and role checks.

Sign-in is GitHub OAuth or an email magic link. No passwords are stored.
Session cookies are opaque random tokens signed with SESSION_SECRET; the token
itself is stored hashed server-side. Role always comes from the account row.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from app import config, db
from app.audit import log as audit
from app.errors import Conflict, Forbidden, NotFound, Unauthorized, ValidationError

ROLES = ("owner", "finder")
PROVIDERS = ("github", "email")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

SESSION_TTL_SECONDS = 7 * 24 * 3600
MAGIC_LINK_TTL_SECONDS = 15 * 60
OAUTH_STATE_TTL_SECONDS = 10 * 60
PENDING_SIGNUP_TTL_SECONDS = 15 * 60


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise ValidationError("email must be a string")
    normalized = email.strip().lower()
    if not normalized or len(normalized) > 254 or not EMAIL_RE.match(normalized):
        raise ValidationError("invalid email address")
    return normalized


def validate_display_name(display_name: str) -> str:
    if not isinstance(display_name, str):
        raise ValidationError("display_name must be a string")
    cleaned = " ".join(display_name.split())
    if not cleaned or len(cleaned) > 80:
        raise ValidationError("display_name must be 1-80 characters")
    return cleaned


def _expiry(seconds: int) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(seconds=seconds))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _expired(iso: str) -> bool:
    try:
        when = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return True
    return when <= datetime.now(timezone.utc)


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _sign(raw: str) -> str:
    digest = hmac.new(
        config.session_secret().encode("utf-8"), raw.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{raw}.{digest}"


def sign_cookie_value(raw: str) -> str:
    return _sign(raw)


def verify_cookie_value(value: str) -> str | None:
    if not isinstance(value, str) or "." not in value:
        return None
    raw, _dot, digest = value.rpartition(".")
    expected = hmac.new(
        config.session_secret().encode("utf-8"), raw.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(digest, expected):
        return None
    return raw


def _row_to_account(row: sqlite3.Row) -> dict:
    return {
        "account_id": row["account_id"],
        "role": row["role"],
        "display_name": row["display_name"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


def get_account(account_id: str, *, conn: sqlite3.Connection | None = None) -> dict | None:
    with db.connection(conn) as c:
        row = c.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    return _row_to_account(row) if row else None


def create_account(
    role: str,
    display_name: str,
    *,
    email: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    """Create an owner or finder account (without an identity link)."""
    if role not in ROLES:
        raise ValidationError("role must be owner or finder")
    cleaned = validate_display_name(display_name)
    normalized_email = normalize_email(email) if email else None
    account_id = f"acc_{secrets.token_hex(8)}"
    at = db.now_iso()
    with db.connection(conn, db_path) as c:
        c.execute(
            "INSERT INTO accounts (account_id, role, display_name, email, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (account_id, role, cleaned, normalized_email, at),
        )
        audit.append_event(account_id, "account.created", account_id, conn=c)
        row = c.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    return _row_to_account(row)


def find_identity(
    provider: str,
    subject: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT a.* FROM account_identities i JOIN accounts a ON a.account_id = i.account_id "
            "WHERE i.provider = ? AND i.subject = ?",
            (provider, str(subject)),
        ).fetchone()
    return _row_to_account(row) if row else None


def create_account_with_identity(
    role: str,
    display_name: str,
    provider: str,
    subject: str,
    *,
    email: str | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | None = None,
) -> dict:
    if provider not in PROVIDERS:
        raise ValidationError("unknown identity provider")
    if not subject:
        raise ValidationError("identity subject is required")
    with db.connection(conn, db_path) as c:
        existing = c.execute(
            "SELECT 1 FROM account_identities WHERE provider = ? AND subject = ?",
            (provider, str(subject)),
        ).fetchone()
        if existing:
            raise Conflict("identity is already linked to an account")
        account = create_account(role, display_name, email=email, conn=c)
        c.execute(
            "INSERT INTO account_identities (provider, subject, email, account_id, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (provider, str(subject), email, account["account_id"], db.now_iso()),
        )
    return account


def authenticate(provider: str, subject: str, *, conn: sqlite3.Connection | None = None) -> dict:
    """Resolve a provider identity to its account, or raise Unauthorized."""
    if provider not in PROVIDERS:
        raise Unauthorized("unknown identity provider")
    account = find_identity(provider, subject, conn=conn)
    if account is None:
        raise Unauthorized("no account for this identity")
    return account


def require_role(account: dict | None, role: str) -> None:
    if account is None:
        raise Unauthorized("sign in required")
    if account.get("role") != role:
        raise Forbidden(f"requires {role} role")


# --- login tokens (magic link token, OAuth state) -------------------------

def issue_login_token(
    purpose: str,
    subject: str,
    *,
    ttl_seconds: int,
    conn: sqlite3.Connection | None = None,
) -> str:
    if purpose not in ("magic_link", "github_state"):
        raise ValueError("unknown token purpose")
    raw = secrets.token_urlsafe(32)
    with db.connection(conn) as c:
        c.execute(
            "INSERT INTO login_tokens (token_hash, email, purpose, expires_at, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (_hash_token(raw), subject, purpose, _expiry(ttl_seconds), db.now_iso()),
        )
    return raw


def consume_login_token(
    raw: str,
    purpose: str,
    *,
    conn: sqlite3.Connection | None = None,
) -> str | None:
    if not isinstance(raw, str) or not raw:
        return None
    token_hash = _hash_token(raw)
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT email, purpose, expires_at, used_at FROM login_tokens WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()
        if row is None or row["purpose"] != purpose or row["used_at"] is not None:
            return None
        if _expired(row["expires_at"]):
            return None
        c.execute(
            "UPDATE login_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL",
            (db.now_iso(), token_hash),
        )
        return row["email"]


# --- sessions -------------------------------------------------------------

def create_session(
    account_id: str,
    *,
    ttl_seconds: int = SESSION_TTL_SECONDS,
    conn: sqlite3.Connection | None = None,
) -> dict:
    raw = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    expires_at = _expiry(ttl_seconds)
    with db.connection(conn) as c:
        account = c.execute(
            "SELECT 1 FROM accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        if account is None:
            raise NotFound("account not found")
        c.execute(
            "INSERT INTO sessions (token_hash, account_id, csrf_token, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (_hash_token(raw), account_id, csrf, db.now_iso(), expires_at),
        )
    return {
        "raw_token": raw,
        "cookie_value": _sign(raw),
        "csrf_token": csrf,
        "expires_at": expires_at,
        "account_id": account_id,
    }


def resolve_session(
    cookie_value: str | None,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    raw = verify_cookie_value(cookie_value or "")
    if raw is None:
        return None
    token_hash = _hash_token(raw)
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT s.csrf_token, s.expires_at, s.revoked_at, a.* "
            "FROM sessions s JOIN accounts a ON a.account_id = s.account_id "
            "WHERE s.token_hash = ?",
            (token_hash,),
        ).fetchone()
    if row is None or row["revoked_at"] is not None or _expired(row["expires_at"]):
        return None
    return {
        "account": _row_to_account(row),
        "csrf_token": row["csrf_token"],
        "token_hash": token_hash,
    }


def revoke_session(
    cookie_value: str | None,
    *,
    conn: sqlite3.Connection | None = None,
) -> bool:
    raw = verify_cookie_value(cookie_value or "")
    if raw is None:
        return False
    token_hash = _hash_token(raw)
    with db.connection(conn) as c:
        cur = c.execute(
            "UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
            (db.now_iso(), token_hash),
        )
        return cur.rowcount > 0


# --- pending signups (first sign-in role selection) -----------------------

def create_pending_signup(
    provider: str,
    subject: str,
    display_name: str | None = None,
    email: str | None = None,
    *,
    ttl_seconds: int = PENDING_SIGNUP_TTL_SECONDS,
    conn: sqlite3.Connection | None = None,
) -> str:
    if provider not in PROVIDERS:
        raise ValidationError("unknown identity provider")
    raw = secrets.token_urlsafe(32)
    with db.connection(conn) as c:
        c.execute(
            "INSERT INTO pending_signups (token_hash, provider, subject, display_name, email, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                _hash_token(raw),
                provider,
                str(subject),
                display_name,
                normalize_email(email) if email else None,
                db.now_iso(),
                _expiry(ttl_seconds),
            ),
        )
    return raw


def peek_pending_signup(
    raw: str | None,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    """Return pending signup details without consuming the token."""
    if not isinstance(raw, str) or not raw:
        return None
    token_hash = _hash_token(raw)
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM pending_signups WHERE token_hash = ?", (token_hash,)
        ).fetchone()
    if row is None or _expired(row["expires_at"]):
        return None
    return {
        "provider": row["provider"],
        "subject": row["subject"],
        "display_name": row["display_name"],
        "email": row["email"],
    }


def consume_pending_signup(
    raw: str | None,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict | None:
    if not isinstance(raw, str) or not raw:
        return None
    token_hash = _hash_token(raw)
    with db.connection(conn) as c:
        row = c.execute(
            "SELECT * FROM pending_signups WHERE token_hash = ?", (token_hash,)
        ).fetchone()
        if row is None or _expired(row["expires_at"]):
            return None
        c.execute("DELETE FROM pending_signups WHERE token_hash = ?", (token_hash,))
        return {
            "provider": row["provider"],
            "subject": row["subject"],
            "display_name": row["display_name"],
            "email": row["email"],
        }
