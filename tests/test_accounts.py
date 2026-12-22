"""Tests for accounts, identities, sessions, magic links and GitHub OAuth."""
from __future__ import annotations

import json
import os
import smtplib
import unittest
from urllib.parse import parse_qs, urlparse

import httpx

from app import db
from app.accounts import magic_link, oauth
from app.accounts import service
from app.errors import Conflict, Forbidden, Unauthorized, ValidationError
from tests.helpers import last_magic_link, temp_db_env


class TestAccountsAndSessions(unittest.TestCase):
    def test_no_password_column_exists(self):
        with temp_db_env():
            with db.connection() as conn:
                columns = {row["name"] for row in conn.execute("PRAGMA table_info(accounts)")}
            self.assertNotIn("password", columns)
            self.assertNotIn("password_hash", columns)

    def test_create_account_and_identity(self):
        with temp_db_env():
            account = service.create_account_with_identity(
                "owner", "Alice", "email", "alice@example.invalid", email="alice@example.invalid"
            )
            self.assertTrue(account["account_id"].startswith("acc_"))
            self.assertEqual(account["role"], "owner")
            found = service.authenticate("email", "alice@example.invalid")
            self.assertEqual(found["account_id"], account["account_id"])
            with self.assertRaises(Conflict):
                service.create_account_with_identity(
                    "finder", "Dup", "email", "alice@example.invalid"
                )

    def test_invalid_role_and_email_rejected(self):
        with temp_db_env():
            with self.assertRaises(ValidationError):
                service.create_account("admin", "x")
            with self.assertRaises(ValidationError):
                service.normalize_email("not-an-email")
            self.assertEqual(service.normalize_email("  A@Example.COM "), "a@example.com")

    def test_authenticate_unknown_identity_raises(self):
        with temp_db_env():
            with self.assertRaises(Unauthorized):
                service.authenticate("github", "999")

    def test_require_role(self):
        with temp_db_env():
            owner = service.create_account("owner", "Owner")
            finder = service.create_account("finder", "Finder")
            service.require_role(owner, "owner")
            with self.assertRaises(Forbidden):
                service.require_role(owner, "finder")
            with self.assertRaises(Forbidden):
                service.require_role(finder, "owner")
            with self.assertRaises(Unauthorized):
                service.require_role(None, "owner")

    def test_session_lifecycle_and_tamper(self):
        with temp_db_env():
            account = service.create_account("owner", "Owner")
            session = service.create_session(account["account_id"])
            self.assertIn(".", session["cookie_value"])
            resolved = service.resolve_session(session["cookie_value"])
            self.assertEqual(resolved["account"]["account_id"], account["account_id"])
            self.assertEqual(resolved["csrf_token"], session["csrf_token"])
            self.assertIsNone(service.resolve_session(session["cookie_value"] + "x"))
            self.assertIsNone(service.resolve_session("garbage"))
            self.assertTrue(service.revoke_session(session["cookie_value"]))
            self.assertIsNone(service.resolve_session(session["cookie_value"]))
            self.assertFalse(service.revoke_session(session["cookie_value"]))

    def test_expired_session_rejected(self):
        with temp_db_env():
            account = service.create_account("finder", "Finder")
            session = service.create_session(account["account_id"], ttl_seconds=-5)
            self.assertIsNone(service.resolve_session(session["cookie_value"]))

    def test_login_token_single_use_and_expiry(self):
        with temp_db_env():
            raw = service.issue_login_token("magic_link", "a@example.invalid", ttl_seconds=60)
            self.assertEqual(service.consume_login_token(raw, "magic_link"), "a@example.invalid")
            self.assertIsNone(service.consume_login_token(raw, "magic_link"))
            expired = service.issue_login_token("magic_link", "b@example.invalid", ttl_seconds=-1)
            self.assertIsNone(service.consume_login_token(expired, "magic_link"))
            other = service.issue_login_token("github_state", "github", ttl_seconds=60)
            self.assertIsNone(service.consume_login_token(other, "magic_link"))

    def test_pending_signup_single_use(self):
        with temp_db_env():
            raw = service.create_pending_signup("github", "42", "octocat", None)
            pending = service.consume_pending_signup(raw)
            self.assertEqual(pending["provider"], "github")
            self.assertEqual(pending["subject"], "42")
            self.assertIsNone(service.consume_pending_signup(raw))


class TestMagicLink(unittest.TestCase):
    def test_dev_outbox_writes_link_and_verify_is_single_use(self):
        with temp_db_env() as tmp:
            result = magic_link.request_magic_link("Finder@Example.invalid")
            self.assertEqual(result["transport"], "dev_outbox")
            link = last_magic_link(tmp)
            token = parse_qs(urlparse(link).query)["token"][0]
            self.assertEqual(magic_link.verify_magic_link(token), "finder@example.invalid")
            self.assertIsNone(magic_link.verify_magic_link(token))

    def test_custom_sender_receives_link(self):
        with temp_db_env():
            sent = []
            magic_link.request_magic_link(
                "a@example.invalid", sender=lambda email, link: sent.append((email, link))
            )
            self.assertEqual(sent[0][0], "a@example.invalid")
            self.assertIn("/auth/email/verify?token=", sent[0][1])

    def test_smtp_sender_uses_smtp_settings(self):
        with temp_db_env():
            os.environ["SMTP_HOST"] = "smtp.example.test"
            os.environ["SMTP_PORT"] = "587"
            os.environ["SMTP_USER"] = "mailer"
            os.environ["SMTP_PASSWORD"] = "app-password"
            os.environ["SMTP_FROM"] = "noreply@example.test"
            recorded = {}

            class FakeSMTP:
                def __init__(self, host, port, timeout=10):
                    recorded["host"] = host
                    recorded["port"] = port

                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def starttls(self):
                    recorded["starttls"] = True

                def login(self, user, password):
                    recorded["login"] = (user, password)

                def send_message(self, message):
                    recorded["to"] = message["To"]
                    recorded["from"] = message["From"]
                    recorded["body"] = message.get_content()

            original = smtplib.SMTP
            smtplib.SMTP = FakeSMTP
            try:
                transport = magic_link.send_magic_link("a@example.invalid", "https://example.test/link")
            finally:
                smtplib.SMTP = original
            self.assertEqual(transport, "smtp")
            self.assertEqual(recorded["host"], "smtp.example.test")
            self.assertEqual(recorded["login"], ("mailer", "app-password"))
            self.assertEqual(recorded["to"], "a@example.invalid")
            self.assertIn("https://example.test/link", recorded["body"])

    def test_no_sender_configured_raises(self):
        with temp_db_env():
            os.environ["MAGIC_LINK_DEV_OUTBOX"] = "0"
            os.environ.pop("SMTP_HOST", None)
            with self.assertRaises(RuntimeError):
                magic_link.send_magic_link("a@example.invalid", "https://example.test/link")


class TestGithubOAuth(unittest.TestCase):
    def test_start_requires_client_id(self):
        with temp_db_env():
            with self.assertRaises(RuntimeError):
                oauth.start_github_oauth()

    def test_start_builds_authorize_url_and_state_is_single_use(self):
        with temp_db_env():
            os.environ["GITHUB_CLIENT_ID"] = "client-id"
            os.environ["GITHUB_CLIENT_SECRET"] = "client-secret"
            started = oauth.start_github_oauth()
            parsed = urlparse(started["authorize_url"])
            self.assertEqual(parsed.netloc, "github.com")
            query = parse_qs(parsed.query)
            self.assertEqual(query["client_id"][0], "client-id")
            self.assertEqual(query["state"][0], started["state"])
            self.assertEqual(query["redirect_uri"][0], "http://testserver/auth/github/callback")
            self.assertTrue(oauth.consume_github_state(started["state"]))
            self.assertFalse(oauth.consume_github_state(started["state"]))

    def test_fetch_identity_with_mock_transport(self):
        with temp_db_env():
            os.environ["GITHUB_CLIENT_ID"] = "client-id"
            os.environ["GITHUB_CLIENT_SECRET"] = "client-secret"

            def handler(request: httpx.Request) -> httpx.Response:
                if str(request.url) == oauth.TOKEN_URL:
                    body = request.content.decode()
                    self.assertIn("code=good-code", body)
                    return httpx.Response(200, json={"access_token": "gho_test"})
                if str(request.url) == oauth.USER_URL:
                    self.assertEqual(request.headers["authorization"], "Bearer gho_test")
                    return httpx.Response(
                        200, json={"id": 12345, "login": "octocat", "name": "The Octocat", "email": None}
                    )
                if str(request.url) == oauth.EMAILS_URL:
                    return httpx.Response(
                        200,
                        json=[
                            {"email": "old@example.invalid", "primary": False, "verified": True},
                            {"email": "octo@example.invalid", "primary": True, "verified": True},
                        ],
                    )
                raise AssertionError(f"unexpected request {request.url}")

            client = httpx.Client(transport=httpx.MockTransport(handler))
            original = oauth._make_client
            oauth._make_client = lambda: client
            try:
                identity = oauth.fetch_github_identity("good-code")
            finally:
                oauth._make_client = original
            self.assertEqual(identity["provider"], "github")
            self.assertEqual(identity["subject"], "12345")
            self.assertEqual(identity["display_name"], "The Octocat")
            self.assertEqual(identity["email"], "octo@example.invalid")

    def test_fetch_identity_failure_is_unauthorized(self):
        with temp_db_env():
            os.environ["GITHUB_CLIENT_ID"] = "client-id"
            os.environ["GITHUB_CLIENT_SECRET"] = "client-secret"

            def handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(200, json={"error": "bad_verification_code"})

            client = httpx.Client(transport=httpx.MockTransport(handler))
            with self.assertRaises(Unauthorized):
                oauth.fetch_github_identity("bad-code", http_client=client)


if __name__ == "__main__":
    unittest.main()
