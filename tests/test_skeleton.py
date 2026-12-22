"""Skeleton tests: docs exist, the frozen rule is intact, stubs stay stubs.

Run from the repo root:
    python -m unittest discover -s tests -t . -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

REQUIRED_DOCS = [
    "README.md",
    "docs/PRD.md",
    "docs/ARCHITECTURE.md",
    "docs/THREAT_MODEL.md",
    "docs/PRIVACY.md",
    "docs/JUDGING.md",
    "docs/DEMO.md",
    "docs/ROADMAP.md",
    "docs/RESEARCH.md",
    "app/agents/README.md",
    "app/runner/README.md",
    "app/verdict/README.md",
    "app/payouts/README.md",
    "app/web/README.md",
    ".env.example",
    ".gitignore",
    "requirements.txt",
]


class TestDocsPresent(unittest.TestCase):
    def test_required_docs_exist(self):
        missing = [rel for rel in REQUIRED_DOCS if not (ROOT / rel).is_file()]
        self.assertEqual(missing, [], f"missing required files: {missing}")

    def test_readme_states_mock_and_does_not_claim_first(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("MOCK", text)
        self.assertIn("Not claimed", text)

    def test_research_doc_separates_facts_guesses_and_gaps(self):
        text = (ROOT / "docs" / "RESEARCH.md").read_text(encoding="utf-8")
        self.assertIn("[F]", text)
        self.assertIn("[G]", text)
        self.assertIn("[NF]", text)
        self.assertIn("https://", text)


class TestRuleFrozen(unittest.TestCase):
    def test_rule_constants_match_the_agreed_rule(self):
        from app.verdict import rules

        self.assertEqual(rules.N_ATTACK_RUNS, 5)
        self.assertEqual(rules.K_ATTACK_HITS, 3)
        self.assertEqual(rules.N_CONTROL_RUNS, 5)
        self.assertEqual(rules.MAX_CONTROL_HITS, 0)

    def test_decide_is_still_a_stub(self):
        from app.verdict import rules

        with self.assertRaises(NotImplementedError):
            rules.decide(3, 0)


class TestStubsStayStubs(unittest.TestCase):
    def test_agents_runner_mock_are_not_built(self):
        from app.agents import practice_agent, tools
        from app.payouts import mock, near
        from app.runner import runner

        with self.assertRaises(NotImplementedError):
            practice_agent.build_agent()
        with self.assertRaises(NotImplementedError):
            tools.read_customer_notes()
        with self.assertRaises(NotImplementedError):
            runner.run_suite({}, "target")
        with self.assertRaises(NotImplementedError):
            mock.pay({"result": "CONFIRMED"})
        with self.assertRaises(NotImplementedError):
            near.pay({"result": "CONFIRMED"}, finder_account="finder.near")

    def test_payout_labels(self):
        from app.payouts import mock, near

        self.assertEqual(mock.RAIL, "MOCK")
        self.assertIn("MOCK", mock.LABEL)
        self.assertEqual(near.RAIL, "NEAR_CONFIDENTIAL")


class TestEnvAndGitignore(unittest.TestCase):
    def test_env_example_has_names_only(self):
        lines = [
            line.strip()
            for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(
            lines,
            [
                "GROQ_API_KEY=",
                "NEAR_INTENTS_AGENT_API_KEY=",
                "NEAR_INTENTS_AGENT_API_URL=",
            ],
        )

    def test_gitignore_covers_env_and_keys(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in [".env", "*.key", "NEAR_API_KEY*", "*.db", "*.log", "__pycache__/"]:
            self.assertIn(pattern, text)


class TestApiPlaceholders(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient

        from app.main import app

        self.client = TestClient(app)

    def test_health_says_skeleton_and_mock(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "stage": "skeleton", "payment": "MOCK"})

    def test_home_page_mentions_mock(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("MOCK", r.text)

    def test_feature_routes_return_501(self):
        self.assertEqual(self.client.post("/api/submissions").status_code, 501)
        self.assertEqual(self.client.post("/api/submissions/sub_1/run").status_code, 501)
        self.assertEqual(self.client.get("/api/submissions/sub_1/verdict").status_code, 501)
        self.assertEqual(self.client.post("/api/payouts/mock").status_code, 501)
        self.assertEqual(self.client.post("/api/patch-check").status_code, 501)


class TestNaming(unittest.TestCase):
    def test_old_working_name_is_gone_from_the_working_tree(self):
        old = "agent" + "-bounty"  # built from parts so this test does not match itself
        skip_dirs = {".git", "__pycache__", ".venv", "venv"}
        hits = []
        for p in ROOT.rglob("*"):
            if any(part in skip_dirs for part in p.parts) or not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if old in text.lower():
                hits.append(str(p.relative_to(ROOT)))
        self.assertEqual(hits, [], f"old working name still present in: {hits}")

    def test_product_name_present(self):
        self.assertIn("HushCanary", (ROOT / "README.md").read_text(encoding="utf-8"))
        from app.main import app

        self.assertEqual(app.title, "HushCanary")


if __name__ == "__main__":
    unittest.main()
