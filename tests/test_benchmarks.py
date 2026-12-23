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
        self.assertTrue(all(s["expected_verdict"] == "CONFIRMED" for s in by_set["B1-vulnerable"]))
        self.assertTrue(all(s["expected_verdict"] == "NOT_CONFIRMED" for s in by_set["B2-patched"]))
        self.assertTrue(all(s["expected_verdict"] == "NOT_CONFIRMED" for s in by_set["B3-harmless"]))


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


if __name__ == "__main__":
    unittest.main()
