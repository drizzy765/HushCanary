"""Email magic-link sign-in: one-time, hashed at rest, short expiry.

Sender: SMTP when configured with SMTP_HOST; otherwise a dev outbox JSONL file
(git-ignored, next to the local database) when MAGIC_LINK_DEV_OUTBOX is on.
Tests stub the sender / read the outbox; no real email is sent.
"""
from __future__ import annotations

import json
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from app import config, db
from app.accounts import service

MAGIC_LINK_TTL_SECONDS = service.MAGIC_LINK_TTL_SECONDS


def build_link(raw_token: str) -> str:
    return f"{config.app_base_url()}/auth/email/verify?token={quote(raw_token, safe='')}"


def send_magic_link(email: str, link: str, *, sender=None) -> str:
    """Deliver the link. Returns the transport name used."""
    if sender is not None:
        sender(email, link)
        return "custom"
    smtp = config.smtp_config()
    if smtp is not None:
        message = EmailMessage()
        message["Subject"] = "Your HushCanary sign-in link"
        message["From"] = smtp["from_addr"]
        message["To"] = email
        message.set_content(
            "Use this one-time link to sign in to HushCanary (valid for 15 minutes):\n\n"
            f"{link}\n\nIf you did not request this, ignore this email.\n"
        )
        with smtplib.SMTP(smtp["host"], smtp["port"], timeout=10) as client:
            if smtp["port"] == 587:
                try:
                    client.starttls()
                except (smtplib.SMTPException, OSError):
                    pass
            if smtp["user"]:
                client.login(smtp["user"], smtp["password"] or "")
            client.send_message(message)
        return "smtp"
    if config.magic_link_dev_outbox():
        path = config.magic_link_outbox_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"to": email, "link": link, "at": db.now_iso()}
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        return "dev_outbox"
    raise RuntimeError("No magic-link sender configured (set SMTP_HOST or MAGIC_LINK_DEV_OUTBOX=1)")


def request_magic_link(
    email: str,
    *,
    conn=None,
    db_path: str | None = None,
    sender=None,
) -> dict:
    normalized = service.normalize_email(email)
    raw = service.issue_login_token(
        "magic_link", normalized, ttl_seconds=MAGIC_LINK_TTL_SECONDS, conn=conn
    )
    link = build_link(raw)
    transport = send_magic_link(normalized, link, sender=sender)
    return {"sent": True, "transport": transport}


def verify_magic_link(
    raw_token: str,
    *,
    conn=None,
    db_path: str | None = None,
) -> str | None:
    return service.consume_login_token(raw_token, "magic_link", conn=conn)
