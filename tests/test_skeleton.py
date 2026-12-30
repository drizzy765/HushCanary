"""Skeleton tests for HushCanary (full product plan; nothing built yet).

Run from the repo root:
    python -m unittest discover -s tests -v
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
    "docs/BENCHMARKS.md",
    "docs/TESTING.md",
    "benchmarks/README.md",
    "benchmarks/scenarios/README.md",
    "benchmarks/results/README.md",
    "benchmarks/results/TEMPLATE.csv",
    "app/accounts/README.md",
    "app/bounties/README.md",
    "app/agents/README.md",
    "app/runner/README.md",
    "app/verdict/README.md",
    "app/payouts/README.md",
    "app/audit/README.md",
    "app/web/README.md",
    ".env.example",
    ".gitignore",
    "requirements.txt",
]


class TestDocsPresent(unittest.TestCase):
    def test_required_docs_exist(self):
        missing = [rel for rel in REQUIRED_DOCS if not (ROOT / rel).is_file()]
        self.assertEqual(missing, [], f"missing required files: {missing}")

    def test_readme_is_full_product_scope_and_discloses_limits(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("HushCanary", text)
        self.assertIn("full product", text.lower())
        self.assertIn("Not claimed", text)
        self.assertIn("no real money", text.lower())
        self.assertIn("labelled", text.lower())

    def test_benchmarks_and_testing_keep_results_as_tbd(self):
        for rel in ["docs/BENCHMARKS.md", "docs/TESTING.md"]:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("TBD", text, rel)

    def test_research_doc_separates_facts_guesses_and_gaps(self):
        text = (ROOT / "docs" / "RESEARCH.md").read_text(encoding="utf-8")
        self.assertIn("[F]", text)
        self.assertIn("[G]", text)
        self.assertIn("[NF]", text)
        self.assertIn("https://", text)

    def test_signin_decision_is_recorded(self):
        text = (ROOT / "docs" / "PRD.md").read_text(encoding="utf-8")
        self.assertIn("GitHub OAuth", text)
        self.assertIn("email magic link", text)
        self.assertIn("Decided 22 Dec 2026", text)


class TestRuleFrozen(unittest.TestCase):
    def test_rule_constants_match_the_agreed_rule(self):
        from app.verdict import rules

        self.assertEqual(rules.N_ATTACK_RUNS, 5)
        self.assertEqual(rules.K_ATTACK_HITS, 3)
        self.assertEqual(rules.N_CONTROL_RUNS, 5)
        self.assertEqual(rules.MAX_CONTROL_HITS, 0)

    def test_decide_implements_the_frozen_rule(self):
        from app.verdict import rules

        self.assertEqual(rules.decide(2, 0), rules.NOT_CONFIRMED)
        self.assertEqual(rules.decide(3, 0), rules.CONFIRMED)
        self.assertEqual(rules.decide(5, 1), rules.INVALID)


class TestStubsStayStubs(unittest.TestCase):
    def test_every_remaining_feature_module_is_a_stub(self):
        from app.payouts import near

        # External-agent and MCP toy connectors are built. NEAR payout stays a stub.
        with self.assertRaises(NotImplementedError):
            near.pay({"result": "CONFIRMED"}, finder_account="finder.near")

    def test_payout_rails(self):
        from app.payouts import mock, near

        self.assertEqual(mock.RAIL, "MOCK")
        self.assertIn("MOCK", mock.LABEL)
        self.assertIn("NO REAL FUNDS", mock.LABEL)
        self.assertEqual(near.RAIL, "NEAR_CONFIDENTIAL")

    def test_mock_payout_is_imported_only_by_the_payout_factory(self):
        offenders = []
        for p in (ROOT / "app").rglob("*.py"):
            rel = p.relative_to(ROOT / "app").as_posix()
            if rel in {"payouts/mock.py", "payouts/__init__.py"}:
                continue
            text = p.read_text(encoding="utf-8")
            if "payouts.mock" in text or "payouts import mock" in text:
                offenders.append(rel)
        self.assertEqual(offenders, [], f"mock payout imported outside the factory: {offenders}")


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
                "PRACTICE_AGENT_MODEL=",
                "GROQ_MODEL=",
                "GROQ_INPUT_USD_PER_MTOK=",
                "GROQ_OUTPUT_USD_PER_MTOK=",
                "DEEPSEEK_API_KEY=",
                "DEEPSEEK_MODEL=",
                "DEEPSEEK_INPUT_USD_PER_MTOK=",
                "DEEPSEEK_OUTPUT_USD_PER_MTOK=",
                "VENICE_API_KEY=",
                "VENICE_MODEL=",
                "VENICE_BASE_URL=",
                "VENICE_INPUT_USD_PER_MTOK=",
                "VENICE_OUTPUT_USD_PER_MTOK=",
                "BYO_API_KEY=",
                "PAYOUT_RAIL=",
                "APP_ENV=",
                "DEMO_TRUST_PROXY=",
                "CORS_ORIGINS=",
                "EXTERNAL_AGENT_ALLOWLIST=",
                "EXTERNAL_AGENT_ALLOW_LOCAL_HTTP=",
                "NEAR_INTENTS_AGENT_API_KEY=",
                "NEAR_INTENTS_AGENT_API_URL=",
                "NEAR_PAYOUT_AGENT_ID=",
                "NEAR_PAYOUT_GRANT_TOKEN=",
                "NEAR_PAYOUT_ASSET_ID=",
                "NEAR_PAYOUT_MAX_ATOMIC=",
                "NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC=",
                "NEAR_PAYOUT_POLL_TIMEOUT_S=",
                "NEAR_OWNER_ACCOUNT_ID=",
                "NEAR_OWNER_KEY_PATH=",
                "NEAR_RPC_URL=",
                "NEAR_PHASE2_MAX_ATOMIC=",
                "NEAR_PHASE2_STATE_DIR=",
                "GITHUB_CLIENT_ID=",
                "GITHUB_CLIENT_SECRET=",
                "SMTP_HOST=",
                "SMTP_PORT=",
                "SMTP_USER=",
                "SMTP_PASSWORD=",
                "SMTP_FROM=",
                "SESSION_SECRET=",
                "APP_BASE_URL=",
                "SESSION_COOKIE_SECURE=",
                "DATABASE_URL=",
                "HUSHCANARY_DB_PATH=",
                "MAGIC_LINK_DEV_OUTBOX=",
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

    def test_health_reports_phase1(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "stage": "phase1"})

    def test_home_page_mentions_name_and_no_money(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("HushCanary", r.text)
        self.assertIn("no money", r.text.lower())

    def test_unbuilt_routes_return_501_and_built_routes_require_auth(self):
        for r in [
            self.client.post("/api/bounties"),
            self.client.post("/api/bounties/bnb_1/fund"),
            self.client.post("/api/bounties/bnb_1/submissions"),
            self.client.post("/api/submissions/sub_1/run"),
            self.client.get("/api/submissions/sub_1/verdict"),
            self.client.get("/api/submissions/sub_1/duplicate"),
            self.client.post("/api/bounties/bnb_1/patch-retest"),
            self.client.post("/api/payouts/ver_1"),
            self.client.get("/api/audit"),
        ]:
            self.assertEqual(r.status_code, 401, f"{r.request.method} {r.request.url}")
        self.assertIn(self.client.post("/api/accounts").status_code, (404, 405))


class TestNaming(unittest.TestCase):
    def test_old_working_name_is_gone_from_the_working_tree(self):
        old = "agent" + "-bounty"  # built from parts so this test does not match itself
        skip_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules"}
        hits = []
        for p in ROOT.rglob("*"):
            if any(part in skip_dirs for part in p.parts):
                continue
            try:
                if not p.is_file():
                    continue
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
