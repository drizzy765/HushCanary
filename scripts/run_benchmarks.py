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

import httpx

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
GROQ_REQUEST_CAP = 330
FREE_TIER_COST = "unpriced (Groq Free Tier)"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
GROQ_DEFAULT_SETS = ("B1-vulnerable", "B2-patched", "B3-harmless")
_LLAMA_SIZE = re.compile(r"(\d+(?:\.\d+)?)([mb])", re.IGNORECASE)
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
    """Why this process must not call Groq. None means the pass may start.

    An empty key still skips. A present key with no price table may start:
    that pass uses the request cap and records an unpriced free-tier cost.
    """
    if config.groq_api_key():
        return None
    gaps = ["GROQ_API_KEY is empty"]
    if _price_values() is None:
        gaps.append(
            "GROQ_INPUT_USD_PER_MTOK or GROQ_OUTPUT_USD_PER_MTOK is missing or not a non-negative number"
        )
    return (
        "TBD: Groq k=3 on llama-3.1-8b-instant was not started ("
        + "; ".join(gaps)
        + "). No price was guessed. Spend recorded is $0 of the $0.50 cap."
    )


def choose_groq_model(model_ids: list[str], preferred: str = GROQ_BENCHMARK_MODEL) -> str:
    """Prefer the named id. Otherwise the smallest active Llama id."""
    ids = [item for item in model_ids if isinstance(item, str) and item]
    if preferred in ids:
        return preferred
    llamas = [item for item in ids if "llama" in item.lower()]
    if not llamas:
        raise ValueError("no active Llama model")

    def sort_key(model_id: str) -> tuple:
        match = _LLAMA_SIZE.search(model_id)
        if match is None:
            size = 1e9
        else:
            size = float(match.group(1))
            if match.group(2).lower() == "m":
                size = size / 1000.0
        return (size, len(model_id), model_id)

    return sorted(llamas, key=sort_key)[0]


def list_active_groq_models(api_key: str) -> list[str]:
    """GET /openai/v1/models. Inactive ids are dropped. Errors omit the key."""
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is empty")
    try:
        response = httpx.get(
            GROQ_MODELS_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Groq models request failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise RuntimeError(f"Groq models request failed with status {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Groq models response was not JSON") from exc
    items = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise RuntimeError("Groq models response had no data list")
    ids: list[str] = []
    for item in items:
        if not isinstance(item, dict) or item.get("active") is False:
            continue
        model_id = item.get("id")
        if isinstance(model_id, str) and model_id:
            ids.append(model_id)
    return ids


def _public_error(exc: BaseException) -> str:
    detail = str(exc)[:300]
    key = config.groq_api_key() or ""
    if key and key in detail:
        detail = detail.replace(key, "[redacted]")
    return f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__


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


def _result_note(
    *,
    proofs: bool,
    free_tier: bool,
    selection_note: str,
    spend: dict,
    run_error: str,
) -> str | None:
    parts: list[str] = []
    if proofs:
        parts.append(
            "B4 and B5 rows are fixture proofs. headline_stat uses the B1 and B2 "
            "formula and does not describe these rows."
        )
    if free_tier:
        parts.append(
            "Cost is unpriced (Groq Free Tier). No USD rate was guessed. "
            f"Chat requests are capped at {GROQ_REQUEST_CAP}. "
            "The models list request is not counted."
        )
    if selection_note:
        parts.append(selection_note)
    if free_tier and spend.get("aborted"):
        parts.append(f"The request cap stopped the pass: {spend.get('reason')}")
    if run_error:
        parts.append(f"Stopped after an error: {run_error}")
    return " ".join(parts) if parts else None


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
    free_tier = False
    selected_model = GROQ_BENCHMARK_MODEL
    selection_note = ""
    run_error = ""
    rows: list[dict] = []
    scenarios: list[dict] = []
    spend = {
        "cap_usd": GROQ_SPEND_CAP if model == "groq" else None,
        "max_requests": None,
        "spent_usd": "0",
        "calls": 0,
        "requests_sent": 0,
        "aborted": False,
        "reason": "",
        "input_tokens": 0,
        "output_tokens": 0,
        "response_model_ids": [],
    }
    try:
        if model == "groq" and block is None:
            free_tier = _price_values() is None
            if free_tier:
                try:
                    active_ids = list_active_groq_models(config.groq_api_key() or "")
                    selected_model = choose_groq_model(active_ids)
                except (RuntimeError, ValueError) as exc:
                    block = (
                        "TBD: Groq k=3 was not started "
                        f"({_public_error(exc)}). No price was guessed. No chat request was sent."
                    )
                else:
                    if selected_model != GROQ_BENCHMARK_MODEL:
                        selection_note = (
                            f"Preferred model {GROQ_BENCHMARK_MODEL} was not enabled; "
                            f"used {selected_model}."
                        )
            if block is None:
                os.environ["PRACTICE_AGENT_MODEL"] = "groq"
                os.environ["GROQ_MODEL"] = selected_model
                if free_tier:
                    GROQ_SPEND.arm_requests(GROQ_REQUEST_CAP)
                else:
                    GROQ_SPEND.arm(GROQ_SPEND_CAP)
                armed = True
                if not free_tier:
                    try:
                        GROQ_SPEND.allow()
                    except GroqSpendCapExceeded as exc:
                        block = f"TBD: {exc}. No call was made."
                if block is None:
                    cap_label = str(GROQ_REQUEST_CAP) if free_tier else f"${GROQ_SPEND_CAP}"
                    print(
                        f"groq pass model={selected_model} cap={cap_label}",
                        flush=True,
                    )
        elif model == "offline":
            os.environ["PRACTICE_AGENT_MODEL"] = "offline"

        if block is None:
            scenarios = _filter_sets(load_scenarios(scenarios_root), sets)
            stopped = False
            for scenario in scenarios:
                if stopped or (armed and GROQ_SPEND.aborted):
                    break
                target = _target_for(scenario)
                for suite_index in range(k):
                    if armed and GROQ_SPEND.aborted:
                        stopped = True
                        break
                    started = time.perf_counter()
                    try:
                        suite = runner.run_suite(
                            scenario["scenario"],
                            target,
                            claimed_success=scenario["claimed_success"],
                            variant=scenario["target_variant"],
                        )
                    except Exception as exc:
                        run_error = _public_error(exc)
                        stopped = True
                        break
                    if armed and GROQ_SPEND.aborted:
                        # The suite was cut off. Do not record a partial verdict.
                        stopped = True
                        break
                    wall_time_s = round(time.perf_counter() - started, 6)
                    evaluation = checker.evaluate_suite(
                        suite["runs"],
                        version_changed=suite["version_changed"],
                        harness_error=suite["harness_error"],
                    )
                    cost_usd = suite.get("cost_usd")
                    if free_tier:
                        cost_usd = FREE_TIER_COST
                    recorded_model = suite.get("model")
                    if not recorded_model:
                        recorded_model = f"groq:{selected_model}" if model == "groq" else model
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
                            "model": recorded_model,
                            "cost_usd": cost_usd,
                            "payout_rail": "none",
                            "notes": _notes(scenario, target),
                        }
                    )
                    if model == "groq":
                        print(
                            f"{scenario['set']} {scenario['scenario_id']} suite {suite_index} "
                            f"{evaluation['result']} requests={GROQ_SPEND.requests_sent} "
                            f"prompt_tokens={GROQ_SPEND.input_tokens} "
                            f"completion_tokens={GROQ_SPEND.output_tokens}",
                            flush=True,
                        )
                        groq_errors = [
                            str(run.get("error") or "")
                            for run in (suite.get("runs") or [])
                            if "Groq request failed" in str(run.get("error") or "")
                        ]
                        if groq_errors:
                            run_error = groq_errors[-1][:300]
                            secret = config.groq_api_key() or ""
                            if secret and secret in run_error:
                                run_error = run_error.replace(secret, "[redacted]")
                            stopped = True
                            break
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
        "groq_model_id": selected_model if model == "groq" else None,
        "prompt_tokens": spend["input_tokens"],
        "completion_tokens": spend["output_tokens"],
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
        "cost": (
            None
            if block is not None
            else FREE_TIER_COST
            if free_tier
            else (None if summary is None else summary["cost"])
        ),
        "metrics": summary,
        "headline_stat": headline,
        "fixture_proofs": proofs,
        "note": _result_note(
            proofs=bool(proofs),
            free_tier=free_tier and block is None,
            selection_note=selection_note,
            spend=spend,
            run_error=run_error,
        ),
        "rows": rows,
    }
    if output_dir is not None:
        stem_name = label or (f"groq-{selected_model}" if model == "groq" else model)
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
