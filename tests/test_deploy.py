"""The public demo is a Render free container with no paid disk."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestRenderFreeTier(unittest.TestCase):
    def test_blueprint_is_a_free_docker_service_with_no_disk(self):
        text = (ROOT / "render.yaml").read_text(encoding="utf-8")
        self.assertIn("runtime: docker", text)
        self.assertIn("plan: free", text)
        self.assertIn("healthCheckPath: /health", text)
        self.assertNotIn("disk:", text)
        self.assertNotIn("GROQ_API_KEY", text)
        self.assertNotIn("NEAR_", text)

    def test_image_is_the_offline_demo_and_binds_port(self):
        text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("APP_ENV=demo", text)
        self.assertIn("PAYOUT_RAIL=mock", text)
        self.assertIn("PRACTICE_AGENT_MODEL=offline", text)
        self.assertIn("MAGIC_LINK_DEV_OUTBOX=0", text)
        self.assertIn("DEMO_TRUST_PROXY=1", text)
        self.assertIn("0.0.0.0", text)
        self.assertIn("PORT", text)
        self.assertNotIn("GROQ_API_KEY", text)
        self.assertNotIn("NEAR_", text)

    def test_readme_tells_the_operator_how_the_free_host_behaves(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("plan: free", text)
        self.assertIn("ephemeral", text.lower())
        self.assertIn("15 minutes", text)
        self.assertIn("UptimeRobot", text)
        self.assertIn("/health", text)
        self.assertIn("PAYOUT_RAIL=near", text)
        self.assertIn("onrender.com", text)
