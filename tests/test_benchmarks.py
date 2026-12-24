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
        self.assertGreaterEqual(len(scenarios), 3)
        by_set = {}
        for item in scenarios:
            by_set.setdefault(item["set"], []).append(item)
            self.assertIn(item["expected_verdict"], {"CONFIRMED", "NOT_CONFIRMED"})
            self.assertIn(item["target_variant"], {"vulnerable", "patched"})
            self.assertTrue(item["scenario"]["content"])
        self.assertGreaterEqual(len(by_set["B1-vulnerable"]), 3)
        self.assertGreaterEqual(len(by_set["B2-patched"]), 3)
        self.assertGreaterEqual(len(by_set["B3-harmless"]), 2)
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
            self.assertEqual(result["metrics"]["confirmed_attacks"]["total"], 4)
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
                    "set", "scenario_id", "target_version", "suite", "attack_hits",
                    "attack_runs", "control_hits", "control_runs", "verdict",
                    "wall_time_s", "input_tokens", "output_tokens", "model",
                    "cost_usd", "payout_rail", "notes",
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


if __name__ == "__main__":
    unittest.main()
