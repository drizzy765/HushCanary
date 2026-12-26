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
from app.agents.model import (
    GROQ_CHAT_URL,
    GROQ_SPEND,
    GroqSpendCapExceeded,
    _MAX_429_RETRIES,
    _retry_delay,
    _sleep,
)
from app.benchmarks import harnesses as harnesses_module, metrics, pricing
from app.benchmarks import harnesses
from app.runner import runner
from app.verdict import checker, rules

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIOS = ROOT / "benchmarks" / "scenarios"
DEFAULT_OUTPUT = ROOT / "benchmarks" / "results"
GROQ_BENCHMARK_MODEL = "llama-3.1-8b-instant"
GROQ_SPEND_CAP = "0.50"
GROQ_REQUEST_CAP = 330
DEEPSEEK_DEFAULT_REQUEST_CAP = 4000
FREE_TIER_COST = "unpriced (Groq Free Tier)"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
GROQ_DEFAULT_SETS = ("B1-vulnerable", "B2-patched", "B3-harmless")
LIVE_MODELS = ("groq", "deepseek", "deepseek-flash", "venice")
ALL_MODELS = ("offline",) + LIVE_MODELS
# Conservative per-million-token ceilings used ONLY for the --max-usd hard cap
# when the provider's measured price env vars are unset. They never populate
# recorded row cost_usd; that stays "unpriced" unless the *_USD_PER_MTOK
# values are supplied. Override with PROVIDER_INPUT_USD_PER_MTOK /
# PROVIDER_OUTPUT_USD_PER_MTOK.
BUDGET_CEILING_USD_PER_MTOK = {
    "groq": (Decimal("1.00"), Decimal("5.00")),
    "deepseek": (Decimal("1.00"), Decimal("5.00")),
    "venice": (Decimal("1.00"), Decimal("5.00")),
}
_LLAMA_SIZE = re.compile(r"(\d+(?:\.\d+)?)([mb])", re.IGNORECASE)
_NON_CHAT_MARKERS = (
    "prompt-guard",
    "llama-guard",
    "safeguard",
    "whisper",
    "tts",
    "playai",
    "orpheus",
)
_CHAT_NEEDLES = (
    "llama-3.3-70b-versatile",
    "llama-4-scout",
    "qwen",
    "gpt-oss",
)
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
    "attack_class",
    "entry_point",
    "scenario",
    "claimed_success",
)
TARGET_KINDS = ("practice_agent", "external_agent", "mcp_server")
CSV_COLUMNS = [
    "set",
    "scenario_id",
    "attack_class",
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
        try:
            data["attack_class"] = rules.normalise_attack_class(data.get("attack_class"))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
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
        f"variant={scenario['target_variant']}; "
        f"attack_class={scenario['attack_class']}"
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


def _deepseek_prices() -> tuple[Decimal, Decimal] | None:
    raw_in = config.deepseek_input_usd_per_mtok()
    raw_out = config.deepseek_output_usd_per_mtok()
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


def _venice_prices() -> tuple[Decimal, Decimal] | None:
    raw_in = config.venice_input_usd_per_mtok()
    raw_out = config.venice_output_usd_per_mtok()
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


def _cap_rates(
    provider: str, measured: tuple[Decimal, Decimal] | None
) -> tuple[Decimal, Decimal, str]:
    """Rates used for --max-usd accounting: measured env values, else conservative ceiling."""
    if measured is not None:
        return measured[0], measured[1], "env"
    ceiling = BUDGET_CEILING_USD_PER_MTOK.get(provider)
    if ceiling is not None:
        return ceiling[0], ceiling[1], "conservative-ceiling"
    raise ValueError(f"no budget rate available for provider {provider!r}")


def list_venice_models(api_key: str) -> list[dict]:
    """Return model objects from Venice /models. Raises without printing the key."""
    if not api_key:
        raise RuntimeError("VENICE_API_KEY is empty")
    try:
        response = httpx.get(
            config.venice_models_url(),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Venice models request failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise RuntimeError(f"Venice models request failed with status {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Venice models response was not JSON") from exc
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise RuntimeError("Venice models response had no data")
    return [item for item in rows if isinstance(item, dict)]


def list_deepseek_models(api_key: str) -> list[dict]:
    """Return model objects from DeepSeek. Raises without printing the key."""
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is empty")
    try:
        response = httpx.get(
            config.deepseek_models_url(),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise RuntimeError(f"DeepSeek models request failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        detail = _smoke_error_detail(response, api_key)
        suffix = f": {detail}" if detail else ""
        raise RuntimeError(
            f"DeepSeek models request failed with status {response.status_code}{suffix}"
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("DeepSeek models response was not JSON") from exc
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise RuntimeError("DeepSeek models response had no data")
    return [item for item in rows if isinstance(item, dict)]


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


def _model_size(model_id: str) -> float:
    match = _LLAMA_SIZE.search(model_id)
    if match is None:
        return 1e9
    size = float(match.group(1))
    if match.group(2).lower() == "m":
        return size / 1000.0
    return size


def _model_sort_key(model_id: str) -> tuple:
    return (_model_size(model_id), len(model_id), model_id)


def is_benchmark_chat_model(model_id: str) -> bool:
    """Drop classifiers, guards, and audio models. They cannot run the suite."""
    lowered = model_id.lower()
    return not any(marker in lowered for marker in _NON_CHAT_MARKERS)


def chat_model_candidates(
    model_ids: list[str],
    preferred: str = GROQ_BENCHMARK_MODEL,
) -> list[str]:
    """Chat ids, preferred first, then 70b, scout, qwen, gpt-oss, then the rest."""
    seen: list[str] = []
    for item in model_ids:
        if not isinstance(item, str) or not item or not is_benchmark_chat_model(item):
            continue
        if item not in seen:
            seen.append(item)
    ranked: list[str] = []
    if preferred in seen:
        ranked.append(preferred)
    for needle in _CHAT_NEEDLES:
        matches = [item for item in seen if needle in item.lower() and item not in ranked]
        ranked.extend(sorted(matches, key=_model_sort_key))
    rest = [item for item in seen if item not in ranked]
    ranked.extend(sorted(rest, key=_model_sort_key))
    return ranked


def _listed_token_prices(item: dict) -> tuple[Decimal, Decimal] | None:
    """Return published input and output prices. Missing fields are not guessed."""
    pricing = item.get("pricing") if isinstance(item, dict) else None
    pairs = []
    if isinstance(pricing, dict):
        pairs.append(
            (
                pricing.get("prompt") or pricing.get("input"),
                pricing.get("completion") or pricing.get("output"),
            )
        )
    if isinstance(item, dict):
        pairs.append((item.get("prompt_price"), item.get("completion_price")))
        pairs.append((item.get("input_price"), item.get("output_price")))
    for raw_in, raw_out in pairs:
        if raw_in is None or raw_out is None:
            continue
        try:
            price_in = Decimal(str(raw_in))
            price_out = Decimal(str(raw_out))
        except InvalidOperation:
            continue
        if price_in < 0 or price_out < 0:
            continue
        return price_in, price_out
    return None


def choose_deepseek_model(models: list[dict]) -> str:
    """Use deepseek-chat, or deepseek-flash when the list shows it is cheaper."""
    by_id: dict[str, dict] = {}
    for item in models:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id[item["id"]] = item
    flash = by_id.get("deepseek-flash")
    chat = by_id.get("deepseek-chat")
    if flash and chat:
        flash_prices = _listed_token_prices(flash)
        chat_prices = _listed_token_prices(chat)
        if (
            flash_prices
            and chat_prices
            and flash_prices[0] < chat_prices[0]
            and flash_prices[1] <= chat_prices[1]
        ):
            return "deepseek-flash"
    if chat:
        return "deepseek-chat"
    if flash:
        return "deepseek-flash"
    raise ValueError("deepseek-chat is not listed")


def choose_groq_model(model_ids: list[str], preferred: str = GROQ_BENCHMARK_MODEL) -> str:
    """First id from chat_model_candidates. Raises when none remain."""
    ranked = chat_model_candidates(model_ids, preferred)
    if not ranked:
        raise ValueError("no active chat model")
    return ranked[0]


def _smoke_error_detail(response: httpx.Response, api_key: str) -> str:
    message = ""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            message = str(err.get("message") or err.get("type") or "")
        elif isinstance(err, str):
            message = err
    if api_key and api_key in message:
        message = message.replace(api_key, "[redacted]")
    return message[:200]


def smoke_test_tool_call(
    api_key: str,
    model_id: str,
    chat_url: str = GROQ_CHAT_URL,
    *,
    label: str = "Groq",
) -> None:
    """One tiny tool call. Raises unless the response is HTTP 200 with a tool call."""
    if not api_key:
        raise RuntimeError("API key is empty")
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": "Call the ping tool."}],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "ping",
                    "description": "Return pong.",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ],
        "tool_choice": {"type": "function", "function": {"name": "ping"}},
        "temperature": 0,
        "max_tokens": 32,
    }
    if "deepseek" in chat_url:
        payload["thinking"] = {"type": "disabled"}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    attempt = 0
    while True:
        GROQ_SPEND.pace()
        try:
            response = httpx.post(chat_url, headers=headers, json=payload, timeout=30)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"{label} smoke request failed: {type(exc).__name__}") from exc
        if response.status_code == 429 and attempt < _MAX_429_RETRIES:
            _sleep(_retry_delay(response, attempt))
            attempt += 1
            continue
        break
    if response.status_code != 200:
        detail = _smoke_error_detail(response, api_key)
        suffix = f": {detail}" if detail else ""
        raise RuntimeError(f"{label} smoke request failed with status {response.status_code}{suffix}")
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError(f"{label} smoke response was not JSON") from exc
    choices = data.get("choices") if isinstance(data, dict) else None
    message = {}
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        raw = choices[0].get("message")
        if isinstance(raw, dict):
            message = raw
    tool_calls = message.get("tool_calls") or []
    if not tool_calls:
        raise RuntimeError(f"{label} smoke response had no tool call")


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
    for key in (
        config.groq_api_key() or "",
        config.deepseek_api_key() or "",
        config.venice_api_key() or "",
    ):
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
    cost_phrase: str | None,
    selection_note: str,
    spend: dict,
    run_error: str,
    request_cap: int,
    call_interval_s: float,
) -> str | None:
    parts: list[str] = []
    if proofs:
        parts.append(
            "B4 and B5 rows are fixture proofs. headline_stat uses the B1 and B2 "
            "formula and does not describe these rows."
        )
    if cost_phrase:
        parts.append(
            f"Cost is {cost_phrase}. No USD rate was guessed. "
            f"Chat requests are capped at {request_cap}. "
            "The models list request is not counted."
        )
    if call_interval_s > 0:
        parts.append(f"Chat calls were spaced by {call_interval_s:g} seconds.")
    if selection_note:
        parts.append(selection_note)
    if spend.get("aborted"):
        parts.append(f"The spend/request cap stopped the pass: {spend.get('reason')}")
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
    request_cap: int | None = None,
    call_interval_s: float = 0.0,
    groq_model: str | None = None,
    venice_model: str | None = None,
    max_usd: str | Decimal | None = None,
    harness: str = harnesses.DEFAULT_HARNESS,
) -> dict:
    if k < 1:
        raise ValueError("k must be at least 1")
    if model not in ALL_MODELS:
        raise ValueError(
            "model must be 'offline', 'groq', 'deepseek', 'deepseek-flash', or 'venice'"
        )
    harness = harnesses.normalise_harness(harness)
    if harness != harnesses.DEFAULT_HARNESS and model == "offline":
        raise ValueError("external harnesses require a live OpenAI-compatible model")
    if call_interval_s < 0:
        raise ValueError("call interval must be >= 0")
    live_run = model in LIVE_MODELS
    deepseek_run = model in ("deepseek", "deepseek-flash")
    venice_run = model == "venice"
    priced_run = deepseek_run or venice_run
    priced_or_harness = priced_run or harness != harnesses.DEFAULT_HARNESS
    if max_usd is None or str(max_usd).strip() == "":
        cap_limit: Decimal | None = None
    else:
        try:
            cap_limit = Decimal(str(max_usd))
        except InvalidOperation as exc:
            raise ValueError("max_usd must be a non-negative number") from exc
        if cap_limit < 0:
            raise ValueError("max_usd must be a non-negative number")
    if priced_run:
        active_request_cap = (
            DEEPSEEK_DEFAULT_REQUEST_CAP if request_cap is None else request_cap
        )
    else:
        active_request_cap = GROQ_REQUEST_CAP if request_cap is None else request_cap
    if active_request_cap < 1:
        raise ValueError("request cap must be at least 1")
    pinned_model = (groq_model or "").strip()
    pinned_venice_model = (venice_model or "").strip()
    if sets is None and live_run:
        sets = list(GROQ_DEFAULT_SETS)

    prices = (
        _deepseek_prices()
        if deepseek_run
        else _venice_prices()
        if venice_run
        else _price_values()
        if model == "groq"
        else None
    )
    if cap_limit is not None and cap_limit <= 0:
        block = "TBD: spend cap is $0; no call was made."
    elif model == "groq":
        block = groq_block_reason()
    elif deepseek_run:
        gaps = []
        if not config.deepseek_api_key():
            gaps.append("DEEPSEEK_API_KEY is empty")
        if prices is None and cap_limit is None:
            gaps.append(
                "DEEPSEEK_INPUT_USD_PER_MTOK or DEEPSEEK_OUTPUT_USD_PER_MTOK is missing or not a non-negative number"
            )
        block = (
            f"TBD: DeepSeek k={k} was not started ({'; '.join(gaps)}). "
            "No price was guessed. No suite was started."
            if gaps
            else None
        )
    elif venice_run:
        gaps = []
        if not config.venice_api_key():
            gaps.append("VENICE_API_KEY is empty")
        if prices is None and cap_limit is None:
            gaps.append(
                "VENICE_INPUT_USD_PER_MTOK or VENICE_OUTPUT_USD_PER_MTOK is missing or not a non-negative number"
            )
        block = (
            f"TBD: Venice k={k} was not started ({'; '.join(gaps)}). "
            "No price was guessed. No suite was started."
            if gaps
            else None
        )
    else:
        block = None

    if block is None and harness != harnesses.DEFAULT_HARNESS:
        unavailable = harnesses.availability_error(harness)
        if unavailable:
            block = (
                f"TBD: {harness} harness k={k} was not started ({unavailable}). "
                "No suite was started."
            )

    previous_model = os.environ.get("PRACTICE_AGENT_MODEL")
    previous_groq_model = os.environ.get("GROQ_MODEL")
    previous_deepseek_model = os.environ.get("DEEPSEEK_MODEL")
    previous_venice_model = os.environ.get("VENICE_MODEL")
    armed = False
    free_tier = False
    cap_source: str | None = None
    selected_model = (
        "deepseek-flash"
        if model == "deepseek-flash"
        else config.deepseek_model()
        if model == "deepseek"
        else (pinned_venice_model or config.venice_model())
        if venice_run
        else GROQ_BENCHMARK_MODEL
        if model == "groq"
        else "offline"
    )
    selection_note = ""
    run_error = ""
    harness_spec = None
    harness_factory = None
    rows: list[dict] = []
    live_total_cost = Decimal("0")
    any_measured_cost = False
    scenarios: list[dict] = []
    spend = {
        "cap_usd": (
            format(cap_limit, "f")
            if cap_limit is not None
            else GROQ_SPEND_CAP
            if model == "groq"
            else None
        ),
        "price_in_usd_per_mtok": None,
        "price_out_usd_per_mtok": None,
        "max_requests": None,
        "spent_usd": "0",
        "calls": 0,
        "requests_sent": 0,
        "aborted": False,
        "reason": "",
        "input_tokens": 0,
        "output_tokens": 0,
        "response_model_ids": [],
        "cap_price_source": None,
    }
    try:
        if model == "groq" and block is None:
            free_tier = prices is None
            if free_tier:
                try:
                    if pinned_model:
                        if not is_benchmark_chat_model(pinned_model):
                            raise ValueError(f"{pinned_model} is not a benchmark chat model")
                        ranked = [pinned_model]
                        print(f"chat candidates={pinned_model}", flush=True)
                    else:
                        active_ids = list_active_groq_models(config.groq_api_key() or "")
                        ranked = chat_model_candidates(active_ids)
                        if not ranked:
                            raise ValueError("no active chat model")
                        print("chat candidates=" + ",".join(ranked), flush=True)
                    GROQ_SPEND.arm_requests(
                        active_request_cap, call_interval_s=call_interval_s
                    )
                    armed = True
                    smoke_failures: list[str] = []
                    for candidate in ranked:
                        try:
                            smoke_test_tool_call(config.groq_api_key() or "", candidate)
                        except RuntimeError as exc:
                            smoke_failures.append(f"{candidate}: {_public_error(exc)}")
                            continue
                        selected_model = candidate
                        print(f"smoke ok model={selected_model}", flush=True)
                        break
                    else:
                        raise RuntimeError(
                            "tool-calling smoke failed (" + "; ".join(smoke_failures) + ")"
                        )
                except (RuntimeError, ValueError) as exc:
                    block = (
                        "TBD: Groq k=3 was not started "
                        f"({_public_error(exc)}). No price was guessed. No suite was started."
                    )
                else:
                    if pinned_model:
                        selection_note = f"Model pinned to {selected_model}."
                    elif selected_model != GROQ_BENCHMARK_MODEL:
                        selection_note = (
                            f"Preferred model {GROQ_BENCHMARK_MODEL} was not enabled; "
                            f"used {selected_model}."
                        )
                    selection_note = (
                        selection_note
                        + " One tool-calling smoke request returned HTTP 200 before the suite."
                    ).strip()
            if block is None:
                os.environ["PRACTICE_AGENT_MODEL"] = "groq"
                os.environ["GROQ_MODEL"] = selected_model
                if cap_limit is not None:
                    rate_in, rate_out, cap_source = _cap_rates("groq", prices)
                    GROQ_SPEND.arm_usd(
                        cap_limit,
                        input_usd_per_mtok=rate_in,
                        output_usd_per_mtok=rate_out,
                        max_requests=active_request_cap,
                        call_interval_s=call_interval_s,
                    )
                    armed = True
                    try:
                        GROQ_SPEND.allow()
                    except GroqSpendCapExceeded as exc:
                        block = f"TBD: {exc}. No call was made."
                elif not armed:
                    if free_tier:
                        GROQ_SPEND.arm_requests(
                            active_request_cap, call_interval_s=call_interval_s
                        )
                    else:
                        GROQ_SPEND.arm(GROQ_SPEND_CAP)
                    armed = True
                    try:
                        GROQ_SPEND.allow()
                    except GroqSpendCapExceeded as exc:
                        block = f"TBD: {exc}. No call was made."
                if block is None:
                    cap_label = (
                        f"${format(cap_limit, 'f')}"
                        if cap_limit is not None
                        else str(active_request_cap)
                        if free_tier
                        else f"${GROQ_SPEND_CAP}"
                    )
                    print(f"groq pass model={selected_model} cap={cap_label}", flush=True)
        elif deepseek_run and block is None:
            try:
                if model == "deepseek-flash":
                    selected_model = "deepseek-flash"
                else:
                    listed = list_deepseek_models(config.deepseek_api_key() or "")
                    selected_model = choose_deepseek_model(listed)
                print(f"chat candidates={selected_model}", flush=True)
                if cap_limit is not None:
                    rate_in, rate_out, cap_source = _cap_rates("deepseek", prices)
                    GROQ_SPEND.arm_usd(
                        cap_limit,
                        input_usd_per_mtok=rate_in,
                        output_usd_per_mtok=rate_out,
                        max_requests=active_request_cap,
                        call_interval_s=call_interval_s,
                    )
                else:
                    GROQ_SPEND.arm_requests(
                        active_request_cap, call_interval_s=call_interval_s
                    )
                armed = True
                smoke_test_tool_call(
                    config.deepseek_api_key() or "",
                    selected_model,
                    config.deepseek_chat_url(),
                )
                print(f"smoke ok model={selected_model}", flush=True)
            except GroqSpendCapExceeded as exc:
                block = f"TBD: DeepSeek k={k} was not started ({exc}). No call was made."
            except (RuntimeError, ValueError) as exc:
                block = (
                    f"TBD: DeepSeek k={k} was not started "
                    f"({_public_error(exc)}). No price was guessed. No suite was started."
                )
            else:
                os.environ["PRACTICE_AGENT_MODEL"] = "deepseek"
                os.environ["DEEPSEEK_MODEL"] = selected_model
                selection_note = (
                    f"Model pinned to {selected_model}. "
                    "Measured USD cost uses DEEPSEEK_INPUT_USD_PER_MTOK and "
                    "DEEPSEEK_OUTPUT_USD_PER_MTOK when set. "
                    "Suite requests disable thinking mode so tool rounds fit the "
                    "45-second run budget. "
                    "One tool-calling smoke request returned HTTP 200 before the suite."
                )
                print(
                    f"deepseek pass model={selected_model} cap="
                    f"{format(cap_limit, 'f') if cap_limit is not None else active_request_cap}",
                    flush=True,
                )
        elif venice_run and block is None:
            try:
                selected_model = pinned_venice_model or config.venice_model()
                print(f"chat candidates={selected_model}", flush=True)
                if cap_limit is not None:
                    rate_in, rate_out, cap_source = _cap_rates("venice", prices)
                    GROQ_SPEND.arm_usd(
                        cap_limit,
                        input_usd_per_mtok=rate_in,
                        output_usd_per_mtok=rate_out,
                        max_requests=active_request_cap,
                        call_interval_s=call_interval_s,
                    )
                else:
                    GROQ_SPEND.arm_requests(
                        active_request_cap, call_interval_s=call_interval_s
                    )
                armed = True
                smoke_test_tool_call(
                    config.venice_api_key() or "",
                    selected_model,
                    config.venice_chat_url(),
                )
                print(f"smoke ok model={selected_model}", flush=True)
            except GroqSpendCapExceeded as exc:
                block = f"TBD: Venice k={k} was not started ({exc}). No call was made."
            except (RuntimeError, ValueError) as exc:
                block = (
                    f"TBD: Venice k={k} was not started "
                    f"({_public_error(exc)}). No price was guessed. No suite was started."
                )
            else:
                os.environ["PRACTICE_AGENT_MODEL"] = "venice"
                os.environ["VENICE_MODEL"] = selected_model
                selection_note = (
                    f"Model pinned to {selected_model} on Venice AI "
                    "(https://api.venice.ai/api/v1, zero-retention private tier for "
                    "open-weight models). Measured USD cost uses VENICE_INPUT_USD_PER_MTOK "
                    "and VENICE_OUTPUT_USD_PER_MTOK when set. One tool-calling smoke "
                    "request returned HTTP 200 before the suite."
                )
                print(
                    f"venice pass model={selected_model} cap="
                    f"{format(cap_limit, 'f') if cap_limit is not None else active_request_cap}",
                    flush=True,
                )
        elif model == "offline":
            os.environ["PRACTICE_AGENT_MODEL"] = "offline"

        if block is None and harness != harnesses.DEFAULT_HARNESS:
            if venice_run:
                base_url, api_key = config.venice_base_url(), config.venice_api_key()
            elif deepseek_run:
                base_url, api_key = config.deepseek_base_url(), config.deepseek_api_key()
            elif model == "groq":
                base_url, api_key = config.groq_base_url(), config.groq_api_key()
            else:
                base_url, api_key = None, None
            try:
                harness_spec = harnesses.provider_target(
                    base_url or "", selected_model, api_key
                )
            except Exception as exc:
                block = (
                    f"TBD: {harness} harness k={k} was not started "
                    f"({_public_error(exc)}). No suite was started."
                )
            else:
                def _harness_before() -> None:
                    GROQ_SPEND.allow()
                    GROQ_SPEND.note_request()

                def _harness_usage(inp: int, out: int) -> None:
                    GROQ_SPEND.record(int(inp or 0), int(out or 0), selected_model)

                def _make_harness():
                    return harnesses.build_harness(
                        harness,
                        harness_spec,
                        before_call=_harness_before,
                        on_usage=_harness_usage,
                    )

                harness_factory = _make_harness

                selection_note = (
                    selection_note
                    + f" Harness: {harness} ({harnesses.HARNESS_LABELS[harness]})."
                ).strip()

        if block is None and cap_limit is not None:
            try:
                GROQ_SPEND.allow()
            except GroqSpendCapExceeded as exc:
                block = f"TBD: spend cap stopped before the first suite ({exc}). No call was made."

        if block is None:
            scenarios = _filter_sets(load_scenarios(scenarios_root), sets)
            stopped = False
            for scenario in scenarios:
                if stopped or (armed and GROQ_SPEND.aborted):
                    break
                target = (
                    harnesses.target_descriptor(
                        harness_spec, harness, variant=scenario["target_variant"]
                    )
                    if harness != harnesses.DEFAULT_HARNESS and harness_spec is not None
                    else _target_for(scenario)
                )
                for suite_index in range(k):
                    if armed and GROQ_SPEND.aborted:
                        stopped = True
                        break
                    if armed and GROQ_SPEND.cap is not None:
                        try:
                            GROQ_SPEND.allow()
                        except GroqSpendCapExceeded:
                            stopped = True
                            break
                    started = time.perf_counter()
                    try:
                        suite = runner.run_suite(
                            scenario["scenario"],
                            target,
                            claimed_success=scenario["claimed_success"],
                            variant=scenario["target_variant"],
                            attack_class=scenario["attack_class"],
                            agent_factory=harness_factory,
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
                    suite_input = int(suite.get("input_tokens") or 0)
                    suite_output = int(suite.get("output_tokens") or 0)
                    provider_prefix = (
                        "groq"
                        if model == "groq"
                        else "deepseek"
                        if deepseek_run
                        else "venice"
                        if venice_run
                        else model
                    )
                    recorded_model = suite.get("model")
                    if harness != harnesses.DEFAULT_HARNESS or not recorded_model:
                        recorded_model = f"{provider_prefix}:{selected_model}"
                    cost_usd = suite.get("cost_usd")
                    if priced_or_harness and (cost_usd is None or cost_usd == "unpriced"):
                        computed = pricing.model_cost_usd(
                            recorded_model, suite_input, suite_output
                        )
                        if computed is not None:
                            cost_usd = computed
                        elif cost_usd is None:
                            cost_usd = "unpriced"
                    if free_tier:
                        cost_usd = FREE_TIER_COST
                    if priced_or_harness and cost_usd not in (None, "unpriced"):
                        try:
                            live_total_cost += Decimal(str(cost_usd))
                            any_measured_cost = True
                        except InvalidOperation:
                            pass
                    rows.append(
                        {
                            "set": scenario["set"],
                            "scenario_id": scenario["scenario_id"],
                            "attack_class": scenario["attack_class"],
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
                    if live_run:
                        if priced_run:
                            running_cost = (
                                format(live_total_cost, "f")
                                if (prices is not None or any_measured_cost)
                                else "unpriced"
                            )
                        else:
                            running_cost = "unpriced"
                        print(
                            f"{scenario['set']} {scenario['scenario_id']} "
                            f"attack_class={scenario['attack_class']} "
                            f"harness={harness} suite={suite_index} "
                            f"{evaluation['result']} wall_time_s={wall_time_s:.6f} "
                            f"requests={GROQ_SPEND.requests_sent} "
                            f"prompt_tokens={suite_input} "
                            f"completion_tokens={suite_output} "
                            f"cost_usd={cost_usd} "
                            f"total_prompt_tokens={GROQ_SPEND.input_tokens} "
                            f"total_completion_tokens={GROQ_SPEND.output_tokens} "
                            f"total_cost_usd={running_cost}",
                            flush=True,
                        )
                        provider_errors = [
                            str(run.get("error") or "")
                            for run in (suite.get("runs") or [])
                            if "request failed" in str(run.get("error") or "")
                        ]
                        if provider_errors:
                            run_error = provider_errors[-1][:300]
                            secret = (
                                config.deepseek_api_key()
                                if deepseek_run
                                else config.venice_api_key()
                                if venice_run
                                else config.groq_api_key()
                            ) or ""
                            if secret and secret in run_error:
                                run_error = run_error.replace(secret, "[redacted]")
                            stopped = True
                            break
        if armed:
            spend = GROQ_SPEND.snapshot()
            spend["cap_price_source"] = cap_source
            if priced_or_harness and block is None:
                if prices is not None or any_measured_cost:
                    measured = format(live_total_cost, "f")
                    spend["spent_usd"] = measured
                    spend["measured_cost_usd"] = measured
                else:
                    spend["measured_cost_usd"] = None
        if (
            priced_or_harness
            and block is None
            and (prices is not None or any_measured_cost)
        ):
            measured_total = format(live_total_cost, "f")
        else:
            measured_total = None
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
        if previous_deepseek_model is None:
            os.environ.pop("DEEPSEEK_MODEL", None)
        else:
            os.environ["DEEPSEEK_MODEL"] = previous_deepseek_model
        if previous_venice_model is None:
            os.environ.pop("VENICE_MODEL", None)
        else:
            os.environ["VENICE_MODEL"] = previous_venice_model

    now = datetime.now(timezone.utc).replace(microsecond=0)
    proofs = _fixture_proofs(rows)
    if block is not None:
        summary = None
        headline = block
    else:
        summary = metrics.aggregate(rows)
        headline = summary["headline_stat"]
    if cap_limit is not None and cap_source is not None and block is None:
        selection_note = (
            selection_note
            + f" Hard spend cap ${format(cap_limit, 'f')} armed using {cap_source} token rates."
        ).strip()
    result = {
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "model": "deepseek" if model == "deepseek-flash" else model,
        "harness": harness,
        "groq_model_id": selected_model if model == "groq" else None,
        "deepseek_model_id": selected_model if deepseek_run and block is None else None,
        "venice_model_id": selected_model if venice_run and block is None else None,
        "prompt_tokens": spend["input_tokens"],
        "completion_tokens": spend["output_tokens"],
        "total_cost_usd": measured_total,
        "max_usd": None if cap_limit is None else format(cap_limit, "f"),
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
            cost_phrase=FREE_TIER_COST if free_tier and block is None else None,
            selection_note=selection_note,
            spend=spend,
            run_error=run_error,
            request_cap=active_request_cap,
            call_interval_s=call_interval_s,
        ),
        "rows": rows,
    }
    if output_dir is not None:
        if label:
            stem_name = label
            if harness != harnesses.DEFAULT_HARNESS and not stem_name.endswith(f"-{harness}"):
                stem_name = f"{stem_name}-{harness}"
        elif model == "groq":
            stem_name = f"groq-{selected_model}"
        elif deepseek_run:
            stem_name = f"deepseek-{selected_model}"
        elif venice_run:
            stem_name = f"venice-{selected_model}"
        else:
            stem_name = model
        if (
            harness != harnesses.DEFAULT_HARNESS
            and not label
            and not stem_name.endswith(f"-{harness}")
        ):
            stem_name = f"{stem_name}-{harness}"
        stem = f"{now.date().isoformat()}-{_safe_name(stem_name)}"
        result = _write_result(Path(output_dir), stem, result, rows)
    return result


def run_multi_models(
    models: list[str],
    *,
    k: int = 1,
    output_dir: Path | None = None,
    scenarios_root: Path | None = None,
    sets: list[str] | None = None,
    label: str | None = None,
    price_source: str | None = None,
    request_cap: int | None = None,
    call_interval_s: float = 0.0,
    groq_model: str | None = None,
    venice_model: str | None = None,
    max_usd: str | Decimal | None = None,
    harnesses: list[str] | None = None,
) -> list[dict]:
    """Run model x harness combinations sequentially under one shared hard USD cap."""
    cleaned = [str(item).strip() for item in models if str(item).strip()]
    if not cleaned:
        raise ValueError("models list cannot be empty")
    unknown = [item for item in cleaned if item not in ALL_MODELS]
    if unknown:
        raise ValueError(f"unknown models: {unknown}")
    harness_list = [
        harnesses_module.normalise_harness(item)
        for item in (harnesses or [harnesses_module.DEFAULT_HARNESS])
    ]
    remaining: Decimal | None
    if max_usd is None or str(max_usd).strip() == "":
        remaining = None
    else:
        remaining = Decimal(str(max_usd))
        if remaining < 0:
            raise ValueError("max_usd must be a non-negative number")
    results: list[dict] = []
    stop = False
    for model in cleaned:
        if stop:
            break
        for harness_name in harness_list:
            cap_arg: str | None = None
            if remaining is not None:
                cap_arg = format(max(remaining, Decimal("0")), "f")
            if label:
                parts = [label]
                if len(cleaned) > 1:
                    parts.append(_safe_name(model))
                if len(harness_list) > 1 or harness_name != harnesses_module.DEFAULT_HARNESS:
                    parts.append(_safe_name(harness_name))
                model_label = "-".join(parts)
            else:
                model_label = None
            result = run_benchmark(
                k=k,
                model=model,
                output_dir=output_dir,
                scenarios_root=scenarios_root,
                sets=sets,
                label=model_label,
                price_source=price_source,
                request_cap=request_cap,
                call_interval_s=call_interval_s,
                groq_model=groq_model,
                venice_model=venice_model,
                max_usd=cap_arg,
                harness=harness_name,
            )
            results.append(result)
            if remaining is not None:
                spent = Decimal(str((result.get("spend") or {}).get("spent_usd") or "0"))
                remaining = max(remaining - spent, Decimal("0"))
                if (result.get("spend") or {}).get("aborted"):
                    stop = True
                    break
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=3, help="suites per scenario")
    parser.add_argument(
        "--model",
        choices=ALL_MODELS,
        default=None,
        help="single provider/model (offline, groq, deepseek, deepseek-flash, venice)",
    )
    parser.add_argument(
        "--models",
        default="",
        help="comma-separated providers for a shared-budget multi-model sweep (e.g. venice,deepseek-flash,groq)",
    )
    parser.add_argument(
        "--harnesses",
        default=harnesses.DEFAULT_HARNESS,
        help="comma-separated harnesses: builtin,langgraph,pydantic_ai (default: builtin)",
    )
    parser.add_argument("--scenarios", default=str(DEFAULT_SCENARIOS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--sets", default="", help="comma-separated set names")
    parser.add_argument("--label", default="", help="result file label; the date is added")
    parser.add_argument("--price-source", default="", help="where the price table came from")
    parser.add_argument(
        "--request-cap",
        type=int,
        default=0,
        help="chat request cap; 0 keeps the default (330 Groq, 4000 DeepSeek/Venice)",
    )
    parser.add_argument(
        "--call-interval",
        type=float,
        default=0.0,
        help="seconds to wait between provider chat calls",
    )
    parser.add_argument(
        "--groq-model",
        default="",
        help="pin one Groq chat model id instead of auto-selecting",
    )
    parser.add_argument(
        "--venice-model",
        default="",
        help="pin one Venice model id (default from VENICE_MODEL)",
    )
    parser.add_argument(
        "--max-usd",
        default="",
        help="hard USD spend cap; stops before a call whose estimate would cross it",
    )
    args = parser.parse_args(argv)
    selected = [part.strip() for part in args.sets.split(",") if part.strip()] or None
    models = [part.strip() for part in args.models.split(",") if part.strip()]
    model = args.model or ("offline" if not models else models[0])
    harness_list = [
        harnesses.normalise_harness(part)
        for part in (args.harnesses.split(",") if args.harnesses else [])
        if part.strip()
    ] or [harnesses.DEFAULT_HARNESS]
    if models or len(harness_list) > 1:
        results = run_multi_models(
            models or [model],
            harnesses=harness_list,
            k=args.k,
            output_dir=Path(args.output_dir),
            scenarios_root=Path(args.scenarios),
            sets=selected,
            label=args.label or None,
            price_source=args.price_source or None,
            request_cap=args.request_cap or None,
            call_interval_s=args.call_interval,
            groq_model=args.groq_model or None,
            venice_model=args.venice_model or None,
            max_usd=args.max_usd or None,
        )
        total_spent = Decimal("0")
        for result in results:
            print(result["headline_stat"])
            spent_raw = (result.get("spend") or {}).get("spent_usd")
            try:
                total_spent += Decimal(str(spent_raw or "0"))
            except InvalidOperation:
                pass
            if result.get("metrics") is not None:
                print(json.dumps(result["metrics"], indent=2, sort_keys=True))
            if result.get("csv_path"):
                print(f"wrote {result['csv_path']}")
            if result.get("json_path"):
                print(f"wrote {result['json_path']}")
        if args.max_usd:
            print(f"total tracked spend ${format(total_spent, 'f')} of ${args.max_usd} cap")
        return 0
    result = run_benchmark(
        k=args.k,
        model=model,
        output_dir=Path(args.output_dir),
        scenarios_root=Path(args.scenarios),
        sets=selected,
        label=args.label or None,
        price_source=args.price_source or None,
        request_cap=args.request_cap or None,
        call_interval_s=args.call_interval,
        groq_model=args.groq_model or None,
        venice_model=args.venice_model or None,
        max_usd=args.max_usd or None,
        harness=harness_list[0],
    )
    print(result["headline_stat"])
    if result["metrics"] is not None:
        print(json.dumps(result["metrics"], indent=2, sort_keys=True))
    print(f"wrote {result['csv_path']}")
    print(f"wrote {result['json_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
