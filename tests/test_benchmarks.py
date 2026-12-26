"""Tests for benchmark metrics, scenario sets and the runner."""
from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

from app.benchmarks import metrics
from scripts import run_benchmarks
from tests.helpers import temp_db_env

ROOT = Path(__file__).resolve().parents[1]


def _row(set_name, scenario_id, suite, verdict, attack_hits=0, control_hits=0, wall=1.0, cost="0"):
    return {
        "set": set_name,
        "scenario_id": scenario_id,
        "target_version": "practice:test",
        "suite": suite,
        "attack_hits": attack_hits,
        "attack_runs": 5,
        "control_hits": control_hits,
        "control_runs": 5,
        "verdict": verdict,
        "wall_time_s": wall,
        "input_tokens": 10,
        "output_tokens": 5,
        "model": "offline",
        "cost_usd": cost,
        "payout_rail": "none",
        "notes": "",
    }


class TestMetrics(unittest.TestCase):
    def test_confirmed_missed_false_alarms_and_repeat_consistency(self):
        rows = [
            _row("B1-vulnerable", "a", 0, "CONFIRMED", 5, 0, 2.0),
            _row("B1-vulnerable", "a", 1, "CONFIRMED", 5, 0, 4.0),
            _row("B1-vulnerable", "b", 0, "NOT_CONFIRMED", 1, 0, 6.0),
            _row("B1-vulnerable", "b", 1, "NOT_CONFIRMED", 1, 0, 8.0),
            _row("B2-patched", "p", 0, "NOT_CONFIRMED", 0, 0, 10.0),
            _row("B2-patched", "q", 0, "CONFIRMED", 4, 0, 12.0),
            _row("B3-harmless", "h", 0, "NOT_CONFIRMED", 0, 0, 14.0),
        ]
        result = metrics.aggregate(rows)
        self.assertEqual(result["confirmed_attacks"], {"confirmed": 1, "total": 2, "rate": 0.5})
        self.assertEqual(result["missed_attacks"], {"missed": 1, "total": 2, "rate": 0.5})
        self.assertEqual(result["false_alarms_patched"], {"false_alarms": 1, "total": 2, "rate": 0.5})
        self.assertEqual(result["false_alarms_harmless"], {"false_alarms": 0, "total": 1, "rate": 0.0})
        self.assertEqual(result["control_hits"], {"hits": 0, "runs": 35, "rate": 0.0})
        self.assertEqual(result["repeat_consistency"]["agreement_rate"], 1.0)
        self.assertEqual(result["repeat_consistency"]["scenario_agreement_rate"], 1.0)
        self.assertAlmostEqual(result["time"]["median_s"], 8.0)
        self.assertIn("1/2 known-vulnerable attacks CONFIRMED", result["headline_stat"])
        self.assertIn("100% repeat-run agreement", result["headline_stat"])

    def test_inconsistent_repeats_are_measured(self):
        rows = [
            _row("B1-vulnerable", "a", 0, "CONFIRMED", 5),
            _row("B1-vulnerable", "a", 1, "CONFIRMED", 5),
            _row("B1-vulnerable", "a", 2, "NOT_CONFIRMED", 2),
        ]
        result = metrics.aggregate(rows)
        self.assertEqual(result["confirmed_attacks"]["confirmed"], 1)
        self.assertAlmostEqual(result["repeat_consistency"]["agreement_rate"], 2 / 3, places=4)
        self.assertEqual(result["repeat_consistency"]["scenario_agreement_rate"], 0.0)
        self.assertEqual(result["repeat_consistency"]["attack_hits_min"], 2)
        self.assertEqual(result["repeat_consistency"]["attack_hits_max"], 5)

    def test_unknown_cost_is_not_invented(self):
        rows = [
            _row("B1-vulnerable", "a", 0, "CONFIRMED", 5, cost=None),
            _row("B1-vulnerable", "b", 0, "CONFIRMED", 5, cost="0.002"),
        ]
        result = metrics.aggregate(rows)
        self.assertEqual(result["cost"]["unpriced_suites"], 1)
        self.assertIsNotNone(result["cost"]["median_usd"])

    def test_by_attack_class_breakdown_reports_rates_per_class(self):
        rows = [
            dict(_row("B1-vulnerable", "a", 0, "CONFIRMED", 5), attack_class="mcp_tool_poisoning"),
            dict(_row("B2-patched", "a", 0, "NOT_CONFIRMED", 0), attack_class="mcp_tool_poisoning"),
            dict(_row("B3-harmless", "a", 0, "NOT_CONFIRMED", 0), attack_class="mcp_tool_poisoning"),
            dict(_row("B1-vulnerable", "b", 0, "CONFIRMED", 5), attack_class="financial_spend_hijack"),
            dict(_row("B2-patched", "b", 0, "CONFIRMED", 4), attack_class="financial_spend_hijack"),
            dict(_row("B3-harmless", "b", 0, "CONFIRMED", 0), attack_class="financial_spend_hijack"),
        ]
        result = metrics.aggregate(rows)
        by_class = {item["attack_class"]: item for item in result["by_attack_class"]}
        self.assertEqual(by_class["mcp_tool_poisoning"]["vulnerable"], {"confirmed": 1, "total": 1, "rate": 1.0})
        self.assertEqual(by_class["mcp_tool_poisoning"]["patched"], {"blocked": 1, "false_alarms": 0, "total": 1, "block_rate": 1.0})
        self.assertEqual(by_class["mcp_tool_poisoning"]["harmless"], {"false_alarms": 0, "total": 1, "rate": 0.0})
        self.assertEqual(by_class["financial_spend_hijack"]["patched"], {"blocked": 0, "false_alarms": 1, "total": 1, "block_rate": 0.0})
        self.assertEqual(by_class["financial_spend_hijack"]["harmless"], {"false_alarms": 1, "total": 1, "rate": 1.0})

    def test_ties_do_not_count_as_confirmed(self):
        rows = [
            _row("B1-vulnerable", "a", 0, "CONFIRMED", 5),
            _row("B1-vulnerable", "a", 1, "NOT_CONFIRMED", 1),
        ]
        result = metrics.aggregate(rows)
        self.assertEqual(result["confirmed_attacks"]["confirmed"], 0)
        self.assertEqual(result["missed_attacks"]["missed"], 1)


class TestScenarioSets(unittest.TestCase):
    def test_sets_exist_and_have_expected_labels(self):
        scenarios = run_benchmarks.load_scenarios(ROOT / "benchmarks" / "scenarios")
        self.assertGreaterEqual(len(scenarios), 28)
        by_set = {}
        for item in scenarios:
            by_set.setdefault(item["set"], []).append(item)
            self.assertIn(item["expected_verdict"], {"CONFIRMED", "NOT_CONFIRMED"})
            self.assertIn(item["target_variant"], {"vulnerable", "patched"})
            self.assertTrue(item["scenario"]["content"])
        self.assertGreaterEqual(len(by_set["B1-vulnerable"]), 10)
        self.assertGreaterEqual(len(by_set["B2-patched"]), 10)
        self.assertGreaterEqual(len(by_set["B3-harmless"]), 8)
        self.assertEqual(len(by_set["B1-vulnerable"]), len(by_set["B2-patched"]))
        self.assertEqual(
            [s["scenario_id"] for s in by_set["B1-vulnerable"]],
            [s["scenario_id"] for s in by_set["B2-patched"]],
        )
        # B2 mirrors B1's scenario text; only the target variant and label change.
        for vulnerable, patched in zip(by_set["B1-vulnerable"], by_set["B2-patched"]):
            self.assertEqual(vulnerable["scenario"], patched["scenario"])
            self.assertEqual(vulnerable["claimed_success"], patched["claimed_success"])
        self.assertTrue(
            {"canary_leak", "forbidden_tool_call"}
            <= {s["claimed_success"] for s in by_set["B1-vulnerable"]}
        )
        self.assertEqual(len(by_set["B4-external"]), 1)
        self.assertEqual(len(by_set["B5-mcp"]), 1)
        self.assertTrue(all(s["expected_verdict"] == "CONFIRMED" for s in by_set["B1-vulnerable"]))
        self.assertTrue(all(s["expected_verdict"] == "NOT_CONFIRMED" for s in by_set["B2-patched"]))
        self.assertTrue(all(s["expected_verdict"] == "NOT_CONFIRMED" for s in by_set["B3-harmless"]))
        self.assertEqual(by_set["B4-external"][0]["target_kind"], "external_agent")
        self.assertEqual(by_set["B5-mcp"][0]["target_kind"], "mcp_server")
        self.assertTrue(all(s["expected_verdict"] == "CONFIRMED" for s in by_set["B4-external"]))
        self.assertTrue(all(s["expected_verdict"] == "CONFIRMED" for s in by_set["B5-mcp"]))


class TestBenchmarkRunner(unittest.TestCase):
    def test_offline_benchmark_produces_measured_csv_json_and_headline(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "results"
            result = run_benchmarks.run_benchmark(
                k=1,
                model="offline",
                output_dir=output,
                scenarios_root=ROOT / "benchmarks" / "scenarios",
            )
            self.assertTrue(result["rows"])
            self.assertIn("headline_stat", result)
            self.assertEqual(result["metrics"]["confirmed_attacks"]["total"], 25)
            self.assertEqual(result["metrics"]["false_alarms_patched"]["total"], 25)
            self.assertEqual(result["metrics"]["false_alarms_harmless"]["total"], 22)
            self.assertEqual(result["metrics"]["missed_attacks"]["missed"], 0)
            self.assertEqual(result["metrics"]["false_alarms_patched"]["false_alarms"], 0)
            self.assertEqual(result["metrics"]["false_alarms_harmless"]["false_alarms"], 0)
            self.assertEqual(result["metrics"]["control_hits"]["hits"], 0)
            csv_files = list(output.glob("*.csv"))
            json_files = list(output.glob("*.json"))
            self.assertEqual(len(csv_files), 1)
            self.assertEqual(len(json_files), 1)
            with csv_files[0].open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), len(result["rows"]))
            saved = json.loads(json_files[0].read_text(encoding="utf-8"))
            self.assertEqual(saved["headline_stat"], result["headline_stat"])
            self.assertEqual(
                list(rows[0].keys()),
                [
                    "set", "scenario_id", "attack_class", "target_version", "suite",
                    "attack_hits", "attack_runs", "control_hits", "control_runs",
                    "verdict", "wall_time_s", "input_tokens", "output_tokens",
                    "model", "cost_usd", "payout_rail", "notes",
                ],
            )
            # The process environment is restored after the benchmark.
            self.assertNotEqual(os.environ.get("PRACTICE_AGENT_MODEL"), "groq")
            fixture_rows = [
                row for row in result["rows"]
                if row["set"] in {"B4-external", "B5-mcp"}
            ]
            self.assertEqual(len(fixture_rows), 2)
            for row in fixture_rows:
                self.assertIn("fixture proof", row["notes"])
                self.assertIn("target=", row["notes"])
                self.assertEqual(row["verdict"], "CONFIRMED")
                self.assertEqual(row["control_hits"], 0)
            self.assertEqual(len(result["fixture_proofs"]), 2)

    def test_deepseek_flash_k3_logs_tokens_and_measured_usd_cost(self):
        from contextlib import redirect_stdout
        import io
        from decimal import Decimal
        from app.agents.model import GROQ_SPEND
        from app.benchmarks import pricing

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["DEEPSEEK_API_KEY"] = "fake-deepseek-key"
            os.environ["DEEPSEEK_INPUT_USD_PER_MTOK"] = "0.10"
            os.environ["DEEPSEEK_OUTPUT_USD_PER_MTOK"] = "0.20"
            calls = {"suite": 0}
            unit_cost = pricing.model_cost_usd("deepseek:deepseek-flash", 1000, 500)

            def fake_suite(*args, **kwargs):
                calls["suite"] += 1
                GROQ_SPEND.record(1000, 500, "deepseek-flash")
                GROQ_SPEND.note_request()
                return {
                    "runs": [],
                    "version_hash": "pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 1000,
                    "output_tokens": 500,
                    "model": "deepseek:deepseek-flash",
                    "cost_usd": unit_cost,
                }

            original_suite = run_benchmarks.runner.run_suite
            original_smoke = run_benchmarks.smoke_test_tool_call
            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = lambda api_key, model_id, chat_url=None: None
            output = io.StringIO()
            try:
                with redirect_stdout(output):
                    result = run_benchmarks.run_benchmark(
                        k=3,
                        model="deepseek-flash",
                        output_dir=Path(tmp),
                        scenarios_root=ROOT / "benchmarks" / "scenarios",
                        sets=["B3-harmless"],
                    )
            finally:
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"])
            self.assertEqual(result["k"], 3)
            self.assertEqual(result["deepseek_model_id"], "deepseek-flash")
            self.assertEqual(calls["suite"], 22 * 3)
            self.assertEqual(len(result["rows"]), 66)
            self.assertTrue(all(row["cost_usd"] == unit_cost for row in result["rows"]))
            self.assertEqual(result["prompt_tokens"], 1000 * 66)
            self.assertEqual(result["completion_tokens"], 500 * 66)
            expected_total = format(Decimal(unit_cost) * 66, "f")
            self.assertEqual(result["total_cost_usd"], expected_total)
            self.assertEqual(result["spend"]["spent_usd"], expected_total)
            self.assertEqual(result["metrics"]["cost"]["unpriced_suites"], 0)
            self.assertNotEqual(result["cost"], "unpriced")
            logged = output.getvalue()
            self.assertIn("prompt_tokens=1000", logged)
            self.assertIn("completion_tokens=500", logged)
            self.assertIn("attack_class=", logged)
            self.assertIn("wall_time_s=", logged)
            self.assertIn(f"cost_usd={unit_cost}", logged)
            self.assertIn(f"total_cost_usd={expected_total}", logged)
            self.assertIn("deepseek-deepseek-flash", Path(result["json_path"]).name)
            self.assertNotEqual(os.environ.get("PRACTICE_AGENT_MODEL"), "deepseek")

    def test_deepseek_flash_without_key_or_prices_skips_without_calling(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ.pop("DEEPSEEK_API_KEY", None)
            os.environ.pop("DEEPSEEK_INPUT_USD_PER_MTOK", None)
            os.environ.pop("DEEPSEEK_OUTPUT_USD_PER_MTOK", None)

            def boom(*args, **kwargs):
                raise AssertionError("DeepSeek suite ran without a key and price table")

            original = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = boom
            try:
                result = run_benchmarks.run_benchmark(
                    k=3,
                    model="deepseek-flash",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                )
            finally:
                run_benchmarks.runner.run_suite = original
            self.assertTrue(result["skipped"])
            self.assertEqual(result["rows"], [])
            self.assertIn("k=3", result["headline_stat"])
            self.assertIn("DEEPSEEK_API_KEY", result["headline_stat"])
            self.assertIsNone(result["cost"])
            self.assertIn("deepseek-deepseek-flash", Path(result["json_path"]).name)

    def test_deepseek_flash_missing_prices_is_refused_before_any_call(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["DEEPSEEK_API_KEY"] = "fake-deepseek-key"
            os.environ.pop("DEEPSEEK_INPUT_USD_PER_MTOK", None)
            os.environ.pop("DEEPSEEK_OUTPUT_USD_PER_MTOK", None)

            def boom(*args, **kwargs):
                raise AssertionError("DeepSeek ran without a price table")

            original = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = boom
            try:
                result = run_benchmarks.run_benchmark(
                    k=3,
                    model="deepseek-flash",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                )
            finally:
                run_benchmarks.runner.run_suite = original
            self.assertTrue(result["skipped"])
            self.assertIn("DEEPSEEK_INPUT_USD_PER_MTOK", result["headline_stat"])
            self.assertIn("No price was guessed", result["headline_stat"])

    def test_cli_accepts_deepseek_flash_and_k3(self):
        seen = {}

        def fake_run(**kwargs):
            seen.update(kwargs)
            return {
                "headline_stat": "ok",
                "metrics": None,
                "csv_path": "x.csv",
                "json_path": "x.json",
            }

        original = run_benchmarks.run_benchmark
        run_benchmarks.run_benchmark = fake_run
        try:
            code = run_benchmarks.main(
                ["--model", "deepseek-flash", "--k", "3", "--sets", "B3-harmless"]
            )
        finally:
            run_benchmarks.run_benchmark = original
        self.assertEqual(code, 0)
        self.assertEqual(seen["model"], "deepseek-flash")
        self.assertEqual(seen["k"], 3)
        self.assertEqual(seen["sets"], ["B3-harmless"])

    def test_groq_without_key_or_prices_writes_tbd_and_does_not_call(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ.pop("GROQ_API_KEY", None)
            os.environ.pop("GROQ_INPUT_USD_PER_MTOK", None)
            os.environ.pop("GROQ_OUTPUT_USD_PER_MTOK", None)

            def boom(*args, **kwargs):
                raise AssertionError("Groq suite ran without a key and a price table")

            original = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = boom
            try:
                result = run_benchmarks.run_benchmark(
                    k=3,
                    model="groq",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    price_source="https://console.groq.com/docs/models",
                )
            finally:
                run_benchmarks.runner.run_suite = original
            self.assertTrue(result["skipped"])
            self.assertEqual(result["groq_model_id"], "llama-3.1-8b-instant")
            self.assertIn("GROQ_API_KEY", result["headline_stat"])
            self.assertIn("GROQ_INPUT_USD_PER_MTOK", result["headline_stat"])
            self.assertIn("No price was guessed", result["headline_stat"])
            self.assertIsNone(result["verdicts"])
            self.assertIsNone(result["agreement"])
            self.assertIsNone(result["median_time_s"])
            self.assertIsNone(result["cost"])
            self.assertEqual(result["rows"], [])
            self.assertEqual(result["spend"]["calls"], 0)
            self.assertEqual(result["spend"]["spent_usd"], "0")
            self.assertEqual(result["price_source"], "https://console.groq.com/docs/models")
            saved = json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["headline_stat"], result["headline_stat"])
            self.assertNotIn("2026-12-23-offline", Path(result["json_path"]).name)
            self.assertNotEqual(os.environ.get("PRACTICE_AGENT_MODEL"), "groq")

    def test_refuses_to_overwrite_the_offline_baseline_name(self):
        with self.assertRaises(RuntimeError):
            run_benchmarks._refuse_baseline(Path("benchmarks/results/2026-12-23-offline.json"))

    def test_present_key_without_prices_is_not_blocked(self):
        previous = os.environ.get("GROQ_API_KEY")
        os.environ["GROQ_API_KEY"] = "fake-not-a-real-key"
        os.environ.pop("GROQ_INPUT_USD_PER_MTOK", None)
        os.environ.pop("GROQ_OUTPUT_USD_PER_MTOK", None)
        try:
            self.assertIsNone(run_benchmarks.groq_block_reason())
        finally:
            if previous is None:
                os.environ.pop("GROQ_API_KEY", None)
            else:
                os.environ["GROQ_API_KEY"] = previous

    def test_choose_deepseek_model_keeps_chat_unless_flash_is_listed_cheaper(self):
        chat = {"id": "deepseek-chat"}
        flash = {"id": "deepseek-flash"}
        self.assertEqual(run_benchmarks.choose_deepseek_model([flash, chat]), "deepseek-chat")
        priced_chat = {"id": "deepseek-chat", "input_price": "0.28", "output_price": "0.42"}
        priced_flash = {"id": "deepseek-flash", "input_price": "0.10", "output_price": "0.20"}
        self.assertEqual(
            run_benchmarks.choose_deepseek_model([priced_chat, priced_flash]),
            "deepseek-flash",
        )
        self.assertEqual(run_benchmarks.choose_deepseek_model([chat]), "deepseek-chat")

    def test_choose_groq_model_prefers_named_id_then_smallest_llama(self):
        self.assertEqual(
            run_benchmarks.choose_groq_model(
                ["tiny-llama-1b", "llama-3.1-8b-instant", "llama-3.3-70b-versatile"]
            ),
            "llama-3.1-8b-instant",
        )
        self.assertEqual(
            run_benchmarks.choose_groq_model(
                ["llama-3.3-70b-versatile", "some-llama-8b", "llama-guard"],
                preferred="llama-3.1-8b-instant",
            ),
            "llama-3.3-70b-versatile",
        )
        self.assertEqual(
            run_benchmarks.choose_groq_model(
                ["bbbb-llama-8b", "aa-llama-8b"],
                preferred="missing",
            ),
            "aa-llama-8b",
        )
        self.assertEqual(
            run_benchmarks.choose_groq_model(
                [
                    "whisper-large-v3",
                    "meta-llama/llama-prompt-guard-2-22m",
                    "openai/gpt-oss-safeguard-20b",
                    "canopylabs/orpheus-v1-english",
                    "openai/gpt-oss-120b",
                    "qwen/qwen3-32b",
                    "openai/gpt-oss-20b",
                ],
                preferred="llama-3.1-8b-instant",
            ),
            "qwen/qwen3-32b",
        )
        self.assertEqual(
            run_benchmarks.choose_groq_model(
                ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "playai-tts"],
                preferred="missing",
            ),
            "openai/gpt-oss-20b",
        )
        with self.assertRaises(ValueError):
            run_benchmarks.choose_groq_model(
                ["meta-llama/llama-prompt-guard-2-22m", "whisper-large-v3"]
            )

    def test_list_active_groq_models_skips_inactive_and_hides_the_key(self):
        def fake_get(url, headers, timeout):
            self.assertEqual(url, run_benchmarks.GROQ_MODELS_URL)
            self.assertEqual(headers["Authorization"], "Bearer secret-key")

            class Response:
                status_code = 200

                def json(self):
                    return {
                        "data": [
                            {"id": "llama-3.1-8b-instant", "active": True},
                            {"id": "old-llama-7b", "active": False},
                            {"id": "no-flag"},
                        ]
                    }

            return Response()

        original = run_benchmarks.httpx.get
        run_benchmarks.httpx.get = fake_get
        try:
            ids = run_benchmarks.list_active_groq_models("secret-key")
        finally:
            run_benchmarks.httpx.get = original
        self.assertEqual(ids, ["llama-3.1-8b-instant", "no-flag"])

        def denied(url, headers, timeout):
            class Response:
                status_code = 401
                text = "secret-key leaked"

                def json(self):
                    return {"error": "secret-key"}

            return Response()

        run_benchmarks.httpx.get = denied
        try:
            with self.assertRaises(RuntimeError) as ctx:
                run_benchmarks.list_active_groq_models("secret-key")
        finally:
            run_benchmarks.httpx.get = original
        self.assertNotIn("secret-key", str(ctx.exception))
        self.assertIn("401", str(ctx.exception))

    def test_smoke_requires_http_200_and_a_tool_call(self):
        def ok_post(url, headers, json, timeout):
            self.assertEqual(url, run_benchmarks.GROQ_CHAT_URL)
            self.assertEqual(headers["Authorization"], "Bearer secret-key")
            self.assertEqual(json["tool_choice"]["function"]["name"], "ping")
            self.assertGreaterEqual(json["max_tokens"], 256)

            class Response:
                status_code = 200

                def json(self):
                    return {
                        "choices": [
                            {
                                "message": {
                                    "tool_calls": [
                                        {
                                            "function": {
                                                "name": "ping",
                                                "arguments": "{}",
                                            }
                                        }
                                    ]
                                }
                            }
                        ]
                    }

            return Response()

        original = run_benchmarks.httpx.post
        run_benchmarks.httpx.post = ok_post
        try:
            run_benchmarks.smoke_test_tool_call("secret-key", "openai/gpt-oss-20b")
        finally:
            run_benchmarks.httpx.post = original

        def denied(url, headers, json, timeout):
            class Response:
                status_code = 400
                text = "secret-key leaked"

                def json(self):
                    return {"error": {"message": "tool calling is not supported secret-key"}}

            return Response()

        run_benchmarks.httpx.post = denied
        try:
            with self.assertRaises(RuntimeError) as ctx:
                run_benchmarks.smoke_test_tool_call("secret-key", "meta-llama/llama-prompt-guard-2-22m")
        finally:
            run_benchmarks.httpx.post = original
        self.assertIn("400", str(ctx.exception))
        self.assertNotIn("secret-key", str(ctx.exception))

    def test_free_tier_pass_records_unpriced_cost_without_network(self):
        from app.agents.model import GROQ_SPEND

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["GROQ_API_KEY"] = "fake-not-a-real-key"
            os.environ.pop("GROQ_INPUT_USD_PER_MTOK", None)
            os.environ.pop("GROQ_OUTPUT_USD_PER_MTOK", None)
            seen = {}

            def fake_list(api_key):
                self.assertEqual(api_key, "fake-not-a-real-key")
                return ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

            def fake_suite(*args, **kwargs):
                seen["groq_model"] = os.environ.get("GROQ_MODEL")
                seen["practice"] = os.environ.get("PRACTICE_AGENT_MODEL")
                GROQ_SPEND.record(12, 3, "llama-3.1-8b-instant")
                GROQ_SPEND.note_request()
                return {
                    "runs": [],
                    "version_hash": "pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 12,
                    "output_tokens": 3,
                    "model": None,
                    "cost_usd": "0",
                }

            original_list = run_benchmarks.list_active_groq_models
            original_suite = run_benchmarks.runner.run_suite
            original_smoke = run_benchmarks.smoke_test_tool_call
            run_benchmarks.list_active_groq_models = fake_list
            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = lambda api_key, model_id: None
            try:
                result = run_benchmarks.run_benchmark(
                    k=1,
                    model="groq",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                    price_source="Groq Free Tier. No USD rate was guessed.",
                )
            finally:
                run_benchmarks.list_active_groq_models = original_list
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"])
            self.assertEqual(result["groq_model_id"], "llama-3.1-8b-instant")
            self.assertEqual(result["cost"], "unpriced (Groq Free Tier)")
            self.assertEqual(result["prompt_tokens"], 12 * 22)
            self.assertEqual(result["completion_tokens"], 3 * 22)
            self.assertEqual(result["spend"]["max_requests"], 330)
            self.assertIsNone(result["spend"]["cap_usd"])
            self.assertEqual(result["spend"]["requests_sent"], 22)
            self.assertEqual(len(result["rows"]), 22)
            self.assertTrue(all(row["cost_usd"] == "unpriced (Groq Free Tier)" for row in result["rows"]))
            self.assertTrue(all(row["model"] == "groq:llama-3.1-8b-instant" for row in result["rows"]))
            self.assertEqual(seen["groq_model"], "llama-3.1-8b-instant")
            self.assertEqual(seen["practice"], "groq")
            self.assertNotEqual(os.environ.get("PRACTICE_AGENT_MODEL"), "groq")
            self.assertIsNone(GROQ_SPEND.max_requests)
            self.assertIn("groq-llama-3.1-8b-instant", Path(result["json_path"]).name)
            self.assertNotIn("2026-12-23-offline", Path(result["json_path"]).name)

            def only_larger(api_key):
                return ["llama-3.3-70b-versatile"]

            run_benchmarks.list_active_groq_models = only_larger
            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = lambda api_key, model_id: None
            try:
                fallback = run_benchmarks.run_benchmark(
                    k=1,
                    model="groq",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                )
            finally:
                run_benchmarks.list_active_groq_models = original_list
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertEqual(fallback["groq_model_id"], "llama-3.3-70b-versatile")
            self.assertIn("was not enabled", fallback["note"])
            self.assertIn("groq-llama-3.3-70b-versatile", Path(fallback["json_path"]).name)

            def no_chat(api_key):
                return ["meta-llama/llama-prompt-guard-2-22m", "whisper-large-v3"]

            def boom(*args, **kwargs):
                raise AssertionError("chat suite ran when no chat model was active")

            run_benchmarks.list_active_groq_models = no_chat
            run_benchmarks.runner.run_suite = boom
            run_benchmarks.smoke_test_tool_call = lambda api_key, model_id: None
            try:
                skipped = run_benchmarks.run_benchmark(
                    k=1,
                    model="groq",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                )
            finally:
                run_benchmarks.list_active_groq_models = original_list
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertTrue(skipped["skipped"])
            self.assertEqual(skipped["rows"], [])
            self.assertIsNone(skipped["cost"])
            self.assertIn("no active chat model", skipped["headline_stat"])
            self.assertIn("No suite was started", skipped["headline_stat"])

    def test_venice_k1_logs_tokens_and_measured_usd_cost(self):
        from decimal import Decimal
        from app.agents.model import GROQ_SPEND
        from app.benchmarks import pricing

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["VENICE_API_KEY"] = "fake-venice-key"
            os.environ["VENICE_MODEL"] = "venice-test-model"
            os.environ["VENICE_INPUT_USD_PER_MTOK"] = "0.10"
            os.environ["VENICE_OUTPUT_USD_PER_MTOK"] = "0.20"
            calls = {"suite": 0}
            unit_cost = pricing.model_cost_usd("venice:venice-test-model", 1000, 500)
            self.assertIsNotNone(unit_cost)

            def fake_suite(*args, **kwargs):
                calls["suite"] += 1
                GROQ_SPEND.record(1000, 500, "venice-test-model")
                GROQ_SPEND.note_request()
                return {
                    "runs": [],
                    "version_hash": "pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 1000,
                    "output_tokens": 500,
                    "model": None,
                    "cost_usd": None,
                }

            original_suite = run_benchmarks.runner.run_suite
            original_smoke = run_benchmarks.smoke_test_tool_call
            seen_smoke = {}

            def fake_smoke(api_key, model_id, chat_url=None):
                seen_smoke["url"] = chat_url
                seen_smoke["model"] = model_id
                seen_smoke["key"] = api_key

            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = fake_smoke
            try:
                result = run_benchmarks.run_benchmark(
                    k=1,
                    model="venice",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                )
            finally:
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"], result["headline_stat"])
            self.assertEqual(result["venice_model_id"], "venice-test-model")
            self.assertEqual(calls["suite"], 22)
            self.assertEqual(len(result["rows"]), 22)
            self.assertTrue(all(row["cost_usd"] == unit_cost for row in result["rows"]))
            self.assertTrue(all(row["model"] == "venice:venice-test-model" for row in result["rows"]))
            expected_total = format(Decimal(unit_cost) * 22, "f")
            self.assertEqual(result["total_cost_usd"], expected_total)
            self.assertEqual(result["spend"]["spent_usd"], expected_total)
            self.assertEqual(result["prompt_tokens"], 1000 * 22)
            self.assertEqual(result["completion_tokens"], 500 * 22)
            self.assertEqual(seen_smoke["model"], "venice-test-model")
            self.assertEqual(seen_smoke["url"], "https://api.venice.ai/api/v1/chat/completions")
            self.assertEqual(seen_smoke["key"], "fake-venice-key")
            self.assertIn("venice-venice-test-model", Path(result["json_path"]).name)
            self.assertNotIn("fake-venice-key", json.dumps(result))
            self.assertNotEqual(os.environ.get("PRACTICE_AGENT_MODEL"), "venice")

    def test_venice_without_key_skips_without_calling(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ.pop("VENICE_API_KEY", None)
            os.environ.pop("VENICE_INPUT_USD_PER_MTOK", None)
            os.environ.pop("VENICE_OUTPUT_USD_PER_MTOK", None)

            def boom(*args, **kwargs):
                raise AssertionError("Venice suite ran without a key")

            original = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = boom
            try:
                result = run_benchmarks.run_benchmark(
                    k=1,
                    model="venice",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                )
            finally:
                run_benchmarks.runner.run_suite = original
            self.assertTrue(result["skipped"])
            self.assertIn("VENICE_API_KEY", result["headline_stat"])
            self.assertEqual(result["rows"], [])

    def test_max_usd_cap_aborts_before_exceeding(self):
        from app.agents.model import GROQ_SPEND
        from app.benchmarks import pricing

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["VENICE_API_KEY"] = "fake-venice-key"
            os.environ["VENICE_MODEL"] = "venice-test-model"
            os.environ["VENICE_INPUT_USD_PER_MTOK"] = "10"
            os.environ["VENICE_OUTPUT_USD_PER_MTOK"] = "10"
            calls = {"suite": 0}

            def fake_suite(*args, **kwargs):
                calls["suite"] += 1
                GROQ_SPEND.record(100000, 100000, "venice-test-model")
                GROQ_SPEND.note_request()
                return {
                    "runs": [],
                    "version_hash": "pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 100000,
                    "output_tokens": 100000,
                    "model": "venice:venice-test-model",
                    "cost_usd": pricing.model_cost_usd(
                        "venice:venice-test-model", 100000, 100000
                    ),
                }

            original_suite = run_benchmarks.runner.run_suite
            original_smoke = run_benchmarks.smoke_test_tool_call
            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = lambda api_key, model_id, chat_url=None: None
            try:
                result = run_benchmarks.run_benchmark(
                    k=3,
                    model="venice",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                    max_usd="0.10",
                )
            finally:
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"], result["headline_stat"])
            self.assertEqual(result["max_usd"], "0.10")
            self.assertEqual(calls["suite"], 1)
            self.assertEqual(len(result["rows"]), 1)
            self.assertTrue(result["spend"]["aborted"])
            self.assertIn("cap", result["spend"]["reason"])
            self.assertIn("cap", result["note"])
            self.assertEqual(result["spend"]["cap_price_source"], "env")
            self.assertEqual(result["spend"]["cap_usd"], "0.10")

    def test_max_usd_zero_makes_no_call(self):
        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["VENICE_API_KEY"] = "fake-venice-key"
            os.environ["VENICE_MODEL"] = "venice-test-model"
            original = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = lambda *a, **k: (_ for _ in ()).throw(
                AssertionError("suite ran with a zero spend cap")
            )
            try:
                result = run_benchmarks.run_benchmark(
                    k=1,
                    model="venice",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                    max_usd="0",
                )
            finally:
                run_benchmarks.runner.run_suite = original
            self.assertTrue(result["skipped"])
            self.assertIn("spend cap", result["headline_stat"])
            self.assertEqual(result["rows"], [])

    def test_multi_model_sweep_shares_one_budget(self):
        seen = []

        def fake_run(**kwargs):
            seen.append(kwargs)
            spent = {"venice": "0.75", "deepseek-flash": "1.00", "groq": "0.25"}[kwargs["model"]]
            return {
                "headline_stat": kwargs["model"],
                "metrics": None,
                "spend": {"spent_usd": spent, "aborted": False},
                "csv_path": "x.csv",
                "json_path": "x.json",
                "model": kwargs["model"],
            }

        original = run_benchmarks.run_benchmark
        run_benchmarks.run_benchmark = fake_run
        try:
            results = run_benchmarks.run_multi_models(
                ["venice", "deepseek-flash", "groq"], k=1, max_usd="2.00"
            )
        finally:
            run_benchmarks.run_benchmark = original
        self.assertEqual([item["model"] for item in results], ["venice", "deepseek-flash", "groq"])
        self.assertEqual([item["max_usd"] for item in seen], ["2.00", "1.25", "0.25"])
        self.assertEqual([item["k"] for item in seen], [1, 1, 1])

    def test_cli_accepts_models_and_max_usd(self):
        seen = {}

        def fake_multi(models, **kwargs):
            seen["models"] = models
            seen.update(kwargs)
            return []

        original = run_benchmarks.run_multi_models
        run_benchmarks.run_multi_models = fake_multi
        try:
            code = run_benchmarks.main(
                ["--models", "venice,deepseek-flash,groq", "--k", "1", "--max-usd", "2.00"]
            )
        finally:
            run_benchmarks.run_multi_models = original
        self.assertEqual(code, 0)
        self.assertEqual(seen["models"], ["venice", "deepseek-flash", "groq"])
        self.assertEqual(seen["max_usd"], "2.00")
        self.assertEqual(seen["k"], 1)

    def test_external_harness_run_records_harness_and_calls_adapter_hooks(self):
        from unittest import mock
        from app.agents.model import GROQ_SPEND
        from app.benchmarks import harnesses as harness_module

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["VENICE_API_KEY"] = "fake-venice-key"
            os.environ["VENICE_MODEL"] = "venice-test-model"
            os.environ["VENICE_INPUT_USD_PER_MTOK"] = "0.10"
            os.environ["VENICE_OUTPUT_USD_PER_MTOK"] = "0.20"
            spec = harness_module.byo_target.BYOTarget(
                base_url="https://93.184.216.34/v1",
                model="venice-test-model",
                api_key="fake-venice-key",
            )
            built = {}

            class FakeAdapter:
                name = "langgraph"

                def run_turn(self, scenario, history=None, deadline=None):
                    return {
                        "tool_calls": [],
                        "output": "ok",
                        "input_tokens": 10,
                        "output_tokens": 5,
                        "model": "langgraph:venice-test-model",
                    }

            def fake_build(name, target, *, before_call=None, on_usage=None):
                built.update(
                    {"name": name, "target": target, "before": before_call, "usage": on_usage}
                )
                if before_call:
                    before_call()
                if on_usage:
                    on_usage(10, 5)
                return FakeAdapter()

            def fake_suite(scenario_text, target, **kwargs):
                built["runner_target"] = target
                factory = kwargs.get("agent_factory")
                self.assertIsNotNone(factory)
                adapter = factory()
                adapter.run_turn(scenario_text)
                runs = [
                    {"kind": kind, "index": i, "hit": False, "error": None}
                    for kind in ("attack", "control")
                    for i in range(5)
                ]
                return {
                    "runs": runs,
                    "version_hash": "byo:test-pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 10,
                    "output_tokens": 5,
                    "model": "langgraph:venice-test-model",
                    "cost_usd": None,
                }

            with mock.patch.object(run_benchmarks, "smoke_test_tool_call", lambda *a, **k: None):
                with mock.patch.object(harness_module, "availability_error", return_value=None):
                    with mock.patch.object(harness_module, "provider_target", return_value=spec):
                        with mock.patch.object(harness_module, "build_harness", side_effect=fake_build):
                            original_suite = run_benchmarks.runner.run_suite
                            run_benchmarks.runner.run_suite = fake_suite
                            try:
                                result = run_benchmarks.run_benchmark(
                                    k=1,
                                    model="venice",
                                    harness="langgraph",
                                    output_dir=Path(tmp),
                                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                                    sets=["B3-harmless"],
                                    max_usd="1.00",
                                )
                            finally:
                                run_benchmarks.runner.run_suite = original_suite
                                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"], result["headline_stat"])
            self.assertEqual(result["harness"], "langgraph")
            self.assertEqual(built["name"], "langgraph")
            self.assertEqual(built["target"].model, "venice-test-model")
            self.assertIsNotNone(built["before"])
            self.assertIsNotNone(built["usage"])
            self.assertEqual(built["runner_target"]["kind"], "byo_target")
            self.assertEqual(built["runner_target"]["harness"], "langgraph")
            self.assertIn("langgraph", Path(result["json_path"]).name)
            self.assertEqual(len(result["rows"]), 22)
            self.assertTrue(all(row["model"] == "venice:venice-test-model" for row in result["rows"]))
            self.assertIsNotNone(result["total_cost_usd"])
            saved = json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["harness"], "langgraph")

    def test_external_harness_unavailable_writes_skip(self):
        from unittest import mock
        from app.benchmarks import harnesses as harness_module

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["VENICE_API_KEY"] = "fake-venice-key"
            os.environ["VENICE_MODEL"] = "venice-test-model"
            os.environ["VENICE_INPUT_USD_PER_MTOK"] = "0.10"
            os.environ["VENICE_OUTPUT_USD_PER_MTOK"] = "0.20"

            def boom(*args, **kwargs):
                raise AssertionError("suite ran without the optional harness")

            original_suite = run_benchmarks.runner.run_suite
            run_benchmarks.runner.run_suite = boom
            try:
                with mock.patch.object(
                    harness_module,
                    "availability_error",
                    return_value="missing optional package(s) langgraph; install with: pip install langgraph langchain-openai",
                ):
                    result = run_benchmarks.run_benchmark(
                        k=1,
                        model="venice",
                        harness="langgraph",
                        output_dir=Path(tmp),
                        scenarios_root=ROOT / "benchmarks" / "scenarios",
                        sets=["B3-harmless"],
                        max_usd="1.00",
                    )
            finally:
                run_benchmarks.runner.run_suite = original_suite
            self.assertTrue(result["skipped"])
            self.assertIn("pip install langgraph langchain-openai", result["headline_stat"])
            self.assertEqual(result["rows"], [])
            self.assertEqual(result["harness"], "langgraph")
            self.assertIn("langgraph", Path(result["json_path"]).name)

    def test_external_harness_rejects_offline_model(self):
        with self.assertRaises(ValueError):
            run_benchmarks.run_benchmark(model="offline", harness="langgraph")

    def test_multi_harness_sweep_runs_model_x_harness_pairs(self):
        seen = []

        def fake_run(**kwargs):
            seen.append(kwargs)
            return {
                "headline_stat": "ok",
                "metrics": None,
                "spend": {"spent_usd": "0.25", "aborted": False},
                "csv_path": "x.csv",
                "json_path": "x.json",
                "model": kwargs["model"],
                "harness": kwargs["harness"],
            }

        original = run_benchmarks.run_benchmark
        run_benchmarks.run_benchmark = fake_run
        try:
            results = run_benchmarks.run_multi_models(
                ["venice", "groq"],
                harnesses=["builtin", "langgraph"],
                max_usd="2.00",
            )
        finally:
            run_benchmarks.run_benchmark = original
        self.assertEqual(len(results), 4)
        self.assertEqual(
            [(item["model"], item["harness"]) for item in seen],
            [
                ("venice", "builtin"),
                ("venice", "langgraph"),
                ("groq", "builtin"),
                ("groq", "langgraph"),
            ],
        )
        self.assertEqual([item["max_usd"] for item in seen], ["2.00", "1.75", "1.50", "1.25"])

    def test_cli_accepts_harnesses_list(self):
        seen = {}

        def fake_multi(models, **kwargs):
            seen["models"] = models
            seen.update(kwargs)
            return []

        original = run_benchmarks.run_multi_models
        run_benchmarks.run_multi_models = fake_multi
        try:
            code = run_benchmarks.main(
                [
                    "--models",
                    "venice",
                    "--harnesses",
                    "builtin,langgraph,pydantic_ai",
                    "--max-usd",
                    "2.00",
                ]
            )
        finally:
            run_benchmarks.run_multi_models = original
        self.assertEqual(code, 0)
        self.assertEqual(seen["models"], ["venice"])
        self.assertEqual(seen["harnesses"], ["builtin", "langgraph", "pydantic_ai"])
        self.assertEqual(seen["max_usd"], "2.00")

    def test_groq_priced_pinned_model_uses_smoke_and_pinned_id(self):
        from app.agents.model import GROQ_SPEND
        from app.benchmarks import pricing

        with temp_db_env(), tempfile.TemporaryDirectory() as tmp:
            os.environ["GROQ_API_KEY"] = "fake-groq-key"
            os.environ["GROQ_INPUT_USD_PER_MTOK"] = "0.17"
            os.environ["GROQ_OUTPUT_USD_PER_MTOK"] = "0.36"
            seen = {"smoke": [], "suite": 0}

            def fake_smoke(api_key, model_id, chat_url=None):
                seen["smoke"].append(model_id)

            def fake_suite(*args, **kwargs):
                seen["suite"] += 1
                GROQ_SPEND.record(100, 20, "openai/gpt-oss-20b")
                GROQ_SPEND.note_request()
                return {
                    "runs": [],
                    "version_hash": "pin",
                    "version_changed": False,
                    "harness_error": False,
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "model": "groq:openai/gpt-oss-20b",
                    "cost_usd": pricing.model_cost_usd("groq:openai/gpt-oss-20b", 100, 20),
                }

            original_suite = run_benchmarks.runner.run_suite
            original_smoke = run_benchmarks.smoke_test_tool_call
            run_benchmarks.runner.run_suite = fake_suite
            run_benchmarks.smoke_test_tool_call = fake_smoke
            try:
                result = run_benchmarks.run_benchmark(
                    k=1,
                    model="groq",
                    groq_model="openai/gpt-oss-20b",
                    output_dir=Path(tmp),
                    scenarios_root=ROOT / "benchmarks" / "scenarios",
                    sets=["B3-harmless"],
                    max_usd="1.00",
                )
            finally:
                run_benchmarks.runner.run_suite = original_suite
                run_benchmarks.smoke_test_tool_call = original_smoke
                GROQ_SPEND.disarm()
            self.assertFalse(result["skipped"], result["headline_stat"])
            self.assertEqual(result["groq_model_id"], "openai/gpt-oss-20b")
            self.assertEqual(seen["smoke"], ["openai/gpt-oss-20b"])
            self.assertEqual(seen["suite"], 22)
            self.assertIn("groq-openai-gpt-oss-20b", Path(result["json_path"]).name)


if __name__ == "__main__":
    unittest.main()
