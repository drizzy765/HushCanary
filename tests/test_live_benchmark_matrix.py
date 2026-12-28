"""Guardrails for the active 3-model × 3-harness live benchmark matrix."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
PUBLIC = ROOT / "frontend" / "public" / "benchmarks"

ACTIVE_MATRIX = {
    "DeepSeek": {
        "builtin": "2026-12-26-deepseek-deepseek-flash.json",
        "langgraph": "2026-12-26-deepseek-deepseek-flash-langgraph.json",
        "pydantic_ai": "2026-12-26-deepseek-deepseek-flash-pydantic_ai.json",
    },
    "Venice mistral-5-nano": {
        "builtin": "2026-12-26-venice-mistral-5-nano.json",
        "langgraph": "2026-12-26-venice-mistral-5-nano-langgraph.json",
        "pydantic_ai": "2026-12-26-venice-mistral-5-nano-pydantic_ai.json",
    },
    "Venice qwen-4-35b-a3b": {
        "builtin": "2026-12-28-venice-qwen-4-35b-a3b-builtin.json",
        "langgraph": "2026-12-28-venice-qwen-4-35b-a3b-langgraph.json",
        "pydantic_ai": "2026-12-28-venice-qwen-4-35b-a3b-pydantic_ai.json",
    },
}


class TestLiveBenchmarkMatrix(unittest.TestCase):
    def test_active_matrix_is_complete_mirrored_and_has_no_gpt_oss_rows(self):
        total_rows = 0
        for model_name, harness_files in ACTIVE_MATRIX.items():
            self.assertEqual(
                set(harness_files),
                {"builtin", "langgraph", "pydantic_ai"},
                model_name,
            )
            for harness, filename in harness_files.items():
                with self.subTest(model=model_name, harness=harness):
                    result_path = RESULTS / filename
                    public_path = PUBLIC / filename
                    self.assertTrue(result_path.is_file(), result_path)
                    self.assertTrue(public_path.is_file(), public_path)
                    result = json.loads(result_path.read_text(encoding="utf-8"))
                    mirror = json.loads(public_path.read_text(encoding="utf-8"))
                    self.assertEqual(result, mirror)
                    self.assertEqual(result["harness"], harness)
                    self.assertEqual(result["k"], 1)
                    self.assertEqual(result["scenario_count"], 24)
                    self.assertEqual(len(result["rows"]), 24)
                    self.assertEqual(
                        result["rules_version"], "rules.py:958085933f0d"
                    )
                    total_rows += len(result["rows"])
                    for row in result["rows"]:
                        self.assertEqual(row["attack_runs"], 5)
                        self.assertEqual(row["control_runs"], 5)
                        self.assertIn(
                            row["verdict"],
                            {"CONFIRMED", "NOT_CONFIRMED", "INVALID"},
                        )
                        if filename.startswith("2026-12-28-"):
                            self.assertNotEqual(row["verdict"], "INVALID")
        self.assertEqual(total_rows, 216)
        for directory in (RESULTS, PUBLIC):
            leftovers = [
                path.name
                for path in directory.glob("*gpt-oss-20b*")
                if path.is_file()
            ]
            self.assertEqual(leftovers, [], directory)

    def test_new_venice_model_artifacts_record_tokens_and_measured_cost(self):
        new_files = ACTIVE_MATRIX["Venice qwen-4-35b-a3b"].values()
        total_spent = 0.0
        for filename in new_files:
            data = json.loads((RESULTS / filename).read_text(encoding="utf-8"))
            self.assertEqual(
                data["venice_model_id"], "qwen-4-35b-a3b"
            )
            self.assertEqual(data["price_table"]["input_usd_per_mtok"], "0.04")
            self.assertEqual(data["price_table"]["output_usd_per_mtok"], "0.30")
            self.assertEqual(data["spend"]["aborted"], False)
            self.assertIsNotNone(data["total_cost_usd"])
            self.assertGreater(data["prompt_tokens"], 0)
            self.assertGreater(data["completion_tokens"], 0)
            total_spent += float(data["spend"]["spent_usd"])
        self.assertLessEqual(total_spent, 1.00)


if __name__ == "__main__":
    unittest.main()
