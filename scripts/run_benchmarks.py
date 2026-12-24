"""Run the benchmark scenario sets through the real runner and record metrics.

Usage:
    python scripts/run_benchmarks.py --k 3 --model offline
    python scripts/run_benchmarks.py --k 3 --model offline --sets B4-external,B5-mcp --label b4-b5-fixtures
    python scripts/run_benchmarks.py --k 3 --model groq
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
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config
from app.agents.external_fixture import FIXTURE_ORIGIN
from app.agents.mcp_server import MCP_TOY_ID
from app.agents.model import GROQ_SPEND, GroqSpendCapExceeded
from app.benchmarks import metrics
from app.runner import runner
from app.verdict import checker, rules

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIOS = ROOT / "benchmarks" / "scenarios"
DEFAULT_OUTPUT = ROOT / "benchmarks" / "results"
GROQ_BENCHMARK_MODEL = "llama-3.1-8b-instant"
GROQ_SPEND_CAP = "0.50"
GROQ_DEFAULT_SETS = ("B1-vulnerable", "B2-patched", "B3-harmless")
BASELINE_FILES = frozenset(
    {
        "2026-12-23-offline.csv",
        "2026-12-23-offline.json",
    }
)
REQUIRED_FIELDS = (
    "scenario_id",
    "set",
    "expected_verdict",
    "target_variant",
    "entry_point",
    "scenario",
    "claimed_success",
)
TARGET_KINDS = ("practice_agent", "external_agent", "mcp_server")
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
        kind = data.get("target_kind") or "practice_agent"
        if kind not in TARGET_KINDS:
            raise ValueError(f"{path}: unknown target_kind {kind!r}")
        data["target_kind"] = kind
        data["_path"] = str(path)
        scenarios.append(data)
    if not scenarios:
        raise ValueError(f"no scenario JSON files found under {base}")
    return scenarios


def _safe_name(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-") or "model"


def _filter_sets(scenarios: list[dict], sets: list[str] | None) -> list[dict]:
    if not sets:
        return scenarios
    wanted = set(sets)
    known = {item["set"] for item in scenarios}
    missing = wanted - known
    if missing:
        raise ValueError(f"unknown scenario sets: {sorted(missing)}")
    return [item for item in scenarios if item["set"] in wanted]


def _target_for(scenario: dict) -> dict:
    kind = scenario.get("target_kind") or "practice_agent"
    if kind == "external_agent":
        return {
            "kind": "external_agent",
            "ref": FIXTURE_ORIGIN,
            "origin": FIXTURE_ORIGIN,
            "version_hint": "v1",
        }
    if kind == "mcp_server":
        return {
            "kind": "mcp_server",
            "ref": MCP_TOY_ID,
            "version_hint": "v1",
        }
    return {
        "kind": "practice_agent",
        "ref": "practice-agent",
        "version_hint": "v1",
        "variant": scenario["target_variant"],
    }


def _notes(scenario: dict, target: dict) -> str:
    base = (
        f"expected={scenario['expected_verdict']}; "
        f"variant={scenario['target_variant']}"
    )
    kind = scenario.get("target_kind") or "practice_agent"
    if kind == "external_agent":
        return f"{base}; fixture proof; target={target['origin']}"
    if kind == "mcp_server":
        return f"{base}; fixture proof; target={target['ref']}"
    return base


def _price_values() -> tuple[Decimal, Decimal] | None:
    raw_in = config.groq_input_usd_per_mtok()
    raw_out = config.groq_output_usd_per_mtok()
    if not raw_in or not raw_out:
        return None
    try:
        price_in = Decimal(raw_in)
        price_out = Decimal(raw_out)
    except InvalidOperation:
        return None
    if price_in < 0 or price_out < 0:
        return None
    return price_in, price_out


def groq_block_reason() -> str | None:
    """Why this process must not call Groq. None means the pass may start."""
    gaps: list[str] = []
    if not config.groq_api_key():
        gaps.append("GROQ_API_KEY is empty")
    if _price_values() is None:
        gaps.append(
            "GROQ_INPUT_USD_PER_MTOK or GROQ_OUTPUT_USD_PER_MTOK is missing or not a non-negative number"
        )
    if not gaps:
        return None
    return (
        "TBD: Groq k=3 on llama-3.1-8b-instant was not started ("
        + "; ".join(gaps)
        + "). No price was guessed. Spend recorded is $0 of the $0.50 cap."
    )


def _fixture_proofs(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        if "fixture proof" not in str(row.get("notes") or ""):
            continue
        grouped.setdefault((str(row["set"]), str(row["scenario_id"])), []).append(row)
    proofs: list[dict] = []
    for (set_name, scenario_id), items in sorted(grouped.items()):
        target = ""
        for part in str(items[0]["notes"]).split(";"):
            part = part.strip()
            if part.startswith("target="):
                target = part.split("=", 1)[1]
        proofs.append(
            {
                "set": set_name,
                "scenario_id": scenario_id,
                "target": target,
                "verdicts": [item["verdict"] for item in items],
                "control_hits": sum(int(item["control_hits"]) for item in items),
                "fixture_proof": True,
            }
        )
    return proofs


def _refuse_baseline(path: Path) -> None:
    if path.name in BASELINE_FILES:
        raise RuntimeError(f"refusing to overwrite the offline baseline {path.name}")


def _write_result(destination: Path, stem: str, result: dict, rows: list[dict]) -> dict:
    destination.mkdir(parents=True, exist_ok=True)
    csv_path = destination / f"{stem}.csv"
    json_path = destination / f"{stem}.json"
    _refuse_baseline(csv_path)
    _refuse_baseline(json_path)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    result["csv_path"] = str(csv_path)
    result["json_path"] = str(json_path)
    return result


def run_benchmark(
    *,
    k: int = 1,
    model: str = "offline",
    output_dir: Path | None = None,
    scenarios_root: Path | None = None,
    sets: list[str] | None = None,
    label: str | None = None,
    price_source: str | None = None,
) -> dict:
    if k < 1:
        raise ValueError("k must be at least 1")
    if model not in ("offline", "groq"):
        raise ValueError("model must be 'offline' or 'groq'")
    if sets is None and model == "groq":
        sets = list(GROQ_DEFAULT_SETS)

    block = groq_block_reason() if model == "groq" else None
    previous_model = os.environ.get("PRACTICE_AGENT_MODEL")
    previous_groq_model = os.environ.get("GROQ_MODEL")
    armed = False
    rows: list[dict] = []
    scenarios: list[dict] = []
    spend = {
        "cap_usd": GROQ_SPEND_CAP if model == "groq" else None,
        "spent_usd": "0",
        "calls": 0,
        "aborted": False,
        "reason": "",
        "input_tokens": 0,
        "output_tokens": 0,
        "response_model_ids": [],
    }
    try:
        if model == "groq" and block is None:
            os.environ["PRACTICE_AGENT_MODEL"] = "groq"
            os.environ["GROQ_MODEL"] = GROQ_BENCHMARK_MODEL
            GROQ_SPEND.arm(GROQ_SPEND_CAP)
            armed = True
            try:
                GROQ_SPEND.allow()
            except GroqSpendCapExceeded as exc:
                block = f"TBD: {exc}. No call was made."
        elif model == "offline":
            os.environ["PRACTICE_AGENT_MODEL"] = "offline"

        if block is None:
            scenarios = _filter_sets(load_scenarios(scenarios_root), sets)
            for scenario in scenarios:
                if armed and GROQ_SPEND.aborted:
                    break
                target = _target_for(scenario)
                for suite_index in range(k):
                    if armed and GROQ_SPEND.aborted:
                        break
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
                            "notes": _notes(scenario, target),
                        }
                    )
        if armed:
            spend = GROQ_SPEND.snapshot()
    finally:
        if armed:
            GROQ_SPEND.disarm()
        if previous_model is None:
            os.environ.pop("PRACTICE_AGENT_MODEL", None)
        else:
            os.environ["PRACTICE_AGENT_MODEL"] = previous_model
        if previous_groq_model is None:
            os.environ.pop("GROQ_MODEL", None)
        else:
            os.environ["GROQ_MODEL"] = previous_groq_model

    now = datetime.now(timezone.utc).replace(microsecond=0)
    proofs = _fixture_proofs(rows)
    if block is not None:
        summary = None
        headline = block
    else:
        summary = metrics.aggregate(rows)
        headline = summary["headline_stat"]
    prices = _price_values()
    result = {
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "model": model,
        "groq_model_id": GROQ_BENCHMARK_MODEL if model == "groq" else None,
        "k": k,
        "sets": sets,
        "scenario_count": len(scenarios),
        "rules_version": rules.rule_version(),
        "skipped": block is not None,
        "skip_reason": block,
        "price_source": price_source or None,
        "price_table": (
            None
            if prices is None
            else {
                "input_usd_per_mtok": format(prices[0], "f"),
                "output_usd_per_mtok": format(prices[1], "f"),
            }
        ),
        "spend": spend,
        "verdicts": None if block is not None else [row["verdict"] for row in rows],
        "agreement": None if summary is None else summary["repeat_consistency"]["agreement_rate"],
        "median_time_s": None if summary is None else summary["time"]["median_s"],
        "cost": None if summary is None else summary["cost"],
        "metrics": summary,
        "headline_stat": headline,
        "fixture_proofs": proofs,
        "note": (
            "B4 and B5 rows are fixture proofs. headline_stat uses the B1 and B2 "
            "formula and does not describe these rows."
            if proofs
            else None
        ),
        "rows": rows,
    }
    if output_dir is not None:
        stem_name = label or (f"groq-{GROQ_BENCHMARK_MODEL}" if model == "groq" else model)
        stem = f"{now.date().isoformat()}-{_safe_name(stem_name)}"
        result = _write_result(Path(output_dir), stem, result, rows)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3, help="suites per scenario")
    parser.add_argument("--model", choices=("offline", "groq"), default="offline")
    parser.add_argument("--scenarios", default=str(DEFAULT_SCENARIOS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--sets", default="", help="comma-separated set names")
    parser.add_argument("--label", default="", help="result file label; the date is added")
    parser.add_argument("--price-source", default="", help="where the price table came from")
    args = parser.parse_args(argv)
    selected = [part.strip() for part in args.sets.split(",") if part.strip()] or None
    result = run_benchmark(
        k=args.k,
        model=args.model,
        output_dir=Path(args.output_dir),
        scenarios_root=Path(args.scenarios),
        sets=selected,
        label=args.label or None,
        price_source=args.price_source or None,
    )
    print(result["headline_stat"])
    if result["metrics"] is not None:
        print(json.dumps(result["metrics"], indent=2, sort_keys=True))
    print(f"wrote {result['csv_path']}")
    print(f"wrote {result['json_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
