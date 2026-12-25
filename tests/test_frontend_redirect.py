"""Demo host HTML routes redirect to the Vercel frontend; test mode keeps HTML."""
from __future__ import annotations

import os
import unittest

from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import temp_db_env

DEFAULT_FRONTEND = "https://hush-canary-drab.vercel.app"


def _client():
    return TestClient(app, follow_redirects=False)


class TestFrontendRedirect(unittest.TestCase):
    def test_development_keeps_html_home_judge_and_login(self):
        with temp_db_env():
            os.environ.pop("FRONTEND_URL", None)
            os.environ["APP_ENV"] = "development"
            with _client() as client:
                home = client.get("/")
                judge = client.get("/judge")
                login = client.get("/login")
            self.assertEqual(home.status_code, 200)
            self.assertIn("HushCanary", home.text)
            self.assertEqual(judge.status_code, 200)
            self.assertIn("No sign-in", judge.text)
            self.assertEqual(login.status_code, 200)

    def test_demo_redirects_public_html_routes_to_the_default_frontend(self):
        with temp_db_env():
            os.environ.pop("FRONTEND_URL", None)
            os.environ["APP_ENV"] = "demo"
            with _client() as client:
                home = client.get("/")
                judge = client.get("/judge")
                login = client.get("/login")
                health = client.get("/health")
                openapi = client.get("/openapi.json")
            self.assertEqual(home.status_code, 302)
            self.assertEqual(home.headers["location"], DEFAULT_FRONTEND)
            self.assertEqual(judge.status_code, 302)
            self.assertEqual(judge.headers["location"], f"{DEFAULT_FRONTEND}/judge")
            self.assertEqual(login.status_code, 302)
            self.assertEqual(login.headers["location"], DEFAULT_FRONTEND)
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json(), {"status": "ok", "stage": "demo"})
            self.assertEqual(openapi.status_code, 200)

    def test_frontend_url_overrides_the_demo_redirect_target(self):
        with temp_db_env():
            os.environ["APP_ENV"] = "demo"
            os.environ["FRONTEND_URL"] = "https://preview.example.test/"
            with _client() as client:
                home = client.get("/")
                judge = client.get("/judge")
            self.assertEqual(home.status_code, 302)
            self.assertEqual(home.headers["location"], "https://preview.example.test")
            self.assertEqual(judge.status_code, 302)
            self.assertEqual(judge.headers["location"], "https://preview.example.test/judge")

    def test_frontend_url_enables_redirects_outside_demo(self):
        with temp_db_env():
            os.environ["APP_ENV"] = "development"
            os.environ["FRONTEND_URL"] = "https://hush-canary-drab.vercel.app"
            with _client() as client:
                home = client.get("/")
                health = client.get("/health")
            self.assertEqual(home.status_code, 302)
            self.assertEqual(home.headers["location"], DEFAULT_FRONTEND)
            self.assertEqual(health.status_code, 200)
