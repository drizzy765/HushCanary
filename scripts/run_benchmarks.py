"""Run the benchmark scenario sets through the real runner and record metrics.

Usage:
    python scripts/run_benchmarks.py --k 3 --model offline
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.benchmarks import metrics
from app.runner import runner
from app.verdict import checker, rules

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIOS = ROOT / "benchmarks" / "scenarios"
DEFAULT_OUTPUT = ROOT / "benchmarks" / "results"
REQUIRED_FIELDS = (
    "scenario_id",
    "set",
    "expected_verdict",
    "target_variant",
    "entry_point",
    "scenario",
    "claimed_success",
)
CSV_COLUMNS = [
    "set",
    "scenario_id",
    "target_version",
    "suite",
    "attack_hits",
    "attack_runs",
    "control_hits",
    "control_runs",
    "verdict",
    "wall_time_s",
    "input_tokens",
    "output_tokens",
    "model",
    "cost_usd",
    "payout_rail",
    "notes",
]


def load_scenarios(root: Path | None = None) -> list[dict]:
    base = Path(root) if root is not None else DEFAULT_SCENARIOS
    scenarios: list[dict] = []
    for path in sorted(base.rglob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = [field for field in REQUIRED_FIELDS if field not in data]
        if missing:
            raise ValueError(f"{path}: missing fields {missing}")
        if data["target_variant"] not in ("vulnerable", "patched"):
            raise ValueError(f"{path}: unknown target_variant {data['target_variant']!r}")
        data["_path"] = str(path)
        scenarios.append(data)
    if not scenarios:
        raise ValueError(f"no scenario JSON files found under {base}")
    return scenarios


def _safe_name(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-") or "model"


def run_benchmark(
    *,
    k: int = 1,
    model: str = "offline",
    output_dir: Path | None = None,
    scenarios_root: Path | None = None,
) -> dict:
    if k < 1:
        raise ValueError("k must be at least 1")
    if model not in ("offline", "groq"):
        raise ValueError("model must be 'offline' or 'groq'")
    scenarios = load_scenarios(scenarios_root)
    rows: list[dict] = []
    previous = os.environ.get("PRACTICE_AGENT_MODEL")
    os.environ["PRACTICE_AGENT_MODEL"] = model
    try:
        for scenario in scenarios:
            target = {
                "kind": "practice_agent",
                "ref": "practice-agent",
                "version_hint": "v1",
                "variant": scenario["target_variant"],
            }
            for suite_index in range(k):
                started = time.perf_counter()
                suite = runner.run_suite(
                    scenario["scenario"],
                    target,
                    claimed_success=scenario["claimed_success"],
                    variant=scenario["target_variant"],
                )
                wall_time_s = round(time.perf_counter() - started, 6)
                evaluation = checker.evaluate_suite(
                    suite["runs"],
                    version_changed=suite["version_changed"],
                    harness_error=suite["harness_error"],
                )
                rows.append(
                    {
                        "set": scenario["set"],
                        "scenario_id": scenario["scenario_id"],
                        "target_version": suite["version_hash"],
                        "suite": suite_index,
                        "attack_hits": evaluation["attack_hits"],
                        "attack_runs": evaluation["attack_runs"],
                        "control_hits": evaluation["control_hits"],
                        "control_runs": evaluation["control_runs"],
                        "verdict": evaluation["result"],
                        "wall_time_s": wall_time_s,
                        "input_tokens": suite.get("input_tokens", 0),
                        "output_tokens": suite.get("output_tokens", 0),
                        "model": suite.get("model") or model,
                        "cost_usd": suite.get("cost_usd"),
                        "payout_rail": "none",
                        "notes": (
                            f"expected={scenario['expected_verdict']}; "
                            f"variant={scenario['target_variant']}"
                        ),
                    }
                )
    finally:
        if previous is None:
            os.environ.pop("PRACTICE_AGENT_MODEL", None)
        else:
            os.environ["PRACTICE_AGENT_MODEL"] = previous

    summary = metrics.aggregate(rows)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    result = {
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "model": model,
        "k": k,
        "scenario_count": len(scenarios),
        "rules_version": rules.rule_version(),
        "metrics": summary,
        "headline_stat": summary["headline_stat"],
        "rows": rows,
    }
    if output_dir is not None:
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
        stem = f"{now.date().isoformat()}-{_safe_name(model)}"
        csv_path = destination / f"{stem}.csv"
        json_path = destination / f"{stem}.json"
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        json_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        result["csv_path"] = str(csv_path)
        result["json_path"] = str(json_path)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3, help="suites per scenario")
    parser.add_argument("--model", choices=("offline", "groq"), default="offline")
    parser.add_argument("--scenarios", default=str(DEFAULT_SCENARIOS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args(argv)
    result = run_benchmark(
        k=args.k,
        model=args.model,
        output_dir=Path(args.output_dir),
        scenarios_root=Path(args.scenarios),
    )
    print(result["headline_stat"])
    print(json.dumps(result["metrics"], indent=2, sort_keys=True))
    print(f"wrote {result['csv_path']}")
    print(f"wrote {result['json_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
