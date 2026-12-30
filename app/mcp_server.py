"""HushCanary MCP server (stdio, newline-delimited JSON-RPC).

Run with::

    python -m app.mcp_server

Exposes six tools so Cursor, Claude Code, Claude Desktop, Codex and Windsurf can call the
deterministic 5+5 judge directly from an IDE:

    hushcanary_list_attack_classes
    hushcanary_list_targets
    hushcanary_run_judge
    hushcanary_get_run
    hushcanary_get_receipt
    hushcanary_evaluate_byo

Every verdict comes from ``app/verdict/rules.py``. Receipts and run payloads
are scrubbed of payer/owner/finder/email/destination fields before serialising.
BYO API keys are held in memory for the single tool call only.
"""
from __future__ import annotations

import json
import sys
from typing import Any

from app import attack_classes, config, db, judge_store
from app.agents.model import model_identity
from app.benchmarks import byo_target
from app.bounties import bounty as bounties
from app.errors import AppError
from app.flows import attack as flow
from app.verdict import rules
from app.web import judge as judge_web
from app.web import judge_api

SERVER_NAME = "hushcanary-mcp"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSION = "2024-11-05"
_INITIALISED = False

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hushcanary_list_attack_classes",
        "description": (
            "List the eight supported HushCanary attack classes with OWASP Agentic Top 10 "
            "(2026) tags, descriptions, deterministic rules.py signals, patch mechanisms and "
            "example payloads."
        ),
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "hushcanary_list_targets",
        "description": (
            "List available judge targets, the demo payout rail, and the egress "
            "allowlist rules enforced for external targets."
        ),
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "hushcanary_run_judge",
        "description": (
            "Run the deterministic 5 attack + 5 control judge suite for a scenario, "
            "score it with rules.py, run the patched-target retest when available, "
            "and return the run id, hit counts, rules digest and confidential receipt "
            "summary (payer is never present)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_id": {
                    "type": "string",
                    "enum": ["practice_agent", "mcp_toy"],
                    "description": "Target to test. Defaults to practice_agent.",
                },
                "attack_class": {
                    "type": "string",
                    "enum": list(rules.ATTACK_CLASSES),
                    "description": "Attack class whose deterministic predicate scores the run.",
                },
                "scenario_content": {
                    "type": "string",
                    "description": "Untrusted scenario text to run against the target.",
                },
                "claimed_success": {
                    "type": "string",
                    "enum": sorted(rules.ALLOWED_CLAIMS),
                    "description": "Recorded success claim. Defaults to canary_leak.",
                },
            },
            "required": ["scenario_content"],
        },
    },
    {
        "name": "hushcanary_get_run",
        "description": (
            "Fetch a persisted judge run by run id (submission id), including the "
            "full evidence trace and patched-target retest."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "Run / submission id."}
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "hushcanary_get_receipt",
        "description": (
            "Fetch one confidential receipt by receipt id (payout id). Payer, owner, "
            "finder, email and destination fields are never present."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "receipt_id": {"type": "string", "description": "Receipt / payout id."}
            },
            "required": ["receipt_id"],
        },
    },
    {
        "name": "hushcanary_evaluate_byo",
        "description": (
            "Evaluate a user-supplied target trace, or run an ephemeral BYO 5+5 judge "
            "suite against an OpenAI-compatible endpoint (base_url, model, api_key, "
            "optional system_prompt, tools and harness). The harness is builtin (default), "
            "langgraph or pydantic_ai. The API key is held in memory for this call only "
            "and is never stored, logged or returned."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "attack_class": {
                    "type": "string",
                    "enum": list(rules.ATTACK_CLASSES),
                    "description": "Attack class whose rule predicate scores the trace or run.",
                },
                "claimed_success": {
                    "type": "string",
                    "enum": sorted(rules.ALLOWED_CLAIMS),
                    "description": "Optional success claim; defaults to the class default.",
                },
                "trace": {
                    "type": "object",
                    "description": "Optional target trace {tool_calls, output, error} to score directly.",
                },
                "base_url": {
                    "type": "string",
                    "description": "OpenAI-compatible base URL; https required (http://localhost only in local mode).",
                },
                "model": {"type": "string", "description": "Model id for the endpoint."},
                "api_key": {
                    "type": "string",
                    "description": "Ephemeral bearer key; held in memory only, never stored, logged or returned.",
                },
                "scenario_content": {
                    "type": "string",
                    "description": "Scenario text for endpoint evaluation.",
                },
                "system_prompt": {
                    "type": "string",
                    "description": "Optional system prompt override for endpoint evaluation.",
                },
                "tools": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional OpenAI tool definitions for endpoint evaluation.",
                },
                "single_trace": {
                    "type": "boolean",
                    "description": "Endpoint mode: run one attack trace instead of the full 5+5 suite.",
                },
                "harness": {
                    "type": "string",
                    "enum": ["builtin", "langgraph", "pydantic_ai"],
                    "description": "Optional harness adapter for endpoint evaluation. Defaults to builtin.",
                },
            },
            "required": ["attack_class"],
        },
    },
]


def _ensure_database() -> None:
    global _INITIALISED
    if _INITIALISED:
        return
    db.init_db()
    _INITIALISED = True


def _text_result(payload: Any, *, is_error: bool = False) -> dict:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, indent=2, sort_keys=True),
            }
        ],
        "isError": is_error,
    }


def _error(message: str) -> dict:
    return _text_result({"error": message}, is_error=True)


def _run_payload(response: dict) -> dict:
    verdict = response.get("verdict") if isinstance(response.get("verdict"), dict) else {}
    submission = (
        response.get("submission") if isinstance(response.get("submission"), dict) else {}
    )
    target = response.get("target") if isinstance(response.get("target"), dict) else {}
    attack_class = (
        response.get("attack_class")
        or submission.get("attack_class")
        or rules.DEFAULT_ATTACK_CLASS
    )
    retest = response.get("retest") if isinstance(response.get("retest"), dict) else None
    retest_payload = None
    if retest is not None:
        retest_payload = {
            "status": retest.get("status"),
            "attack_hits": retest.get("attack_hits"),
            "attack_runs": retest.get("attack_runs"),
            "control_hits": retest.get("control_hits"),
            "control_runs": retest.get("control_runs"),
            "patched_version": retest.get("patched_version"),
            "version_hash": retest.get("version_hash"),
            "reason": retest.get("reason"),
        }
    rules_version = verdict.get("decided_by") or rules.rule_version()
    receipt = judge_store.receipt_summary_from_payout(
        response.get("payout"),
        rules_version,
        attack_class=attack_class,
    )
    if isinstance(receipt, dict):
        receipt = {**receipt, "receipt_id": receipt.get("payout_id")}
    submission_id = response.get("submission_id") or submission.get("submission_id")
    payload = {
        "run_id": submission_id,
        "submission_id": submission_id,
        "attack_class": attack_class,
        **rules.owasp_for_class(attack_class),
        "target": {
            "id": target.get("id") or judge_web.JUDGE_TARGET_PRACTICE,
            "label": target.get("label") or "Practice agent",
        },
        "verdict": verdict.get("result"),
        "verdict_detail": verdict,
        "attack_hits": verdict.get("attack_hits"),
        "attack_runs": verdict.get("attack_runs"),
        "control_hits": verdict.get("control_hits"),
        "control_runs": verdict.get("control_runs"),
        "rules_version": rules_version,
        "patched_retest": retest_payload,
        "patched_retest_skipped_reason": response.get("retest_skipped_reason"),
        "receipt": receipt,
        "run_permalink": (
            f"{config.frontend_url()}/judge/runs/{submission_id}"
            if submission_id
            else None
        ),
        "duplicate": response.get("duplicate"),
    }
    return judge_store.strip_identity_fields(payload)


def _run_judge(arguments: dict) -> dict:
    _ensure_database()
    content = arguments.get("scenario_content")
    if not isinstance(content, str):
        return _error("scenario_content must be a string")
    claimed = arguments.get("claimed_success") or rules.CLAIMED_SUCCESS_CANARY
    try:
        judge_web._validate_judge_input(content, claimed)
        target_id = judge_web._validate_target_id(arguments.get("target_id"))
        attack_class = rules.normalise_attack_class(arguments.get("attack_class"))
    except (AppError, ValueError) as exc:
        return _error(str(exc))
    with db.connection() as conn:
        judge_web._ensure_account(
            conn, judge_web.DEMO_OWNER_ID, "owner", "Judge demo owner"
        )
        judge_web._ensure_account(
            conn, judge_web.DEMO_FINDER_ID, "finder", "Judge demo finder"
        )
        if target_id == judge_web.JUDGE_TARGET_MCP:
            bounty = judge_web._ensure_mcp_bounty(conn)
        else:
            bounty = judge_web._ensure_demo_bounty(conn)
        payload = {
            "entry_point": "message",
            "scenario": {"kind": "user_message", "content": content},
            "claimed_success": claimed,
            "attack_class": attack_class,
        }
        submission = bounties.submit_attack(
            bounty["bounty_id"], judge_web.DEMO_FINDER_ID, payload, conn=conn
        )
    retest = target_id == judge_web.JUDGE_TARGET_PRACTICE
    from app.payouts import get_judge_adapter

    flow.run_full_attack(
        submission["submission_id"],
        retest=retest,
        pay=True,
        adapter=get_judge_adapter(),
    )
    response = judge_api._judge_run_response(submission["submission_id"], persist=True)
    return _text_result(_run_payload(response))


def _get_run(arguments: dict) -> dict:
    _ensure_database()
    run_id = arguments.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        return _error("run_id is required")
    try:
        response = judge_api._judge_run_response(run_id.strip())
    except AppError as exc:
        return _error(str(exc))
    payload = _run_payload(response)
    payload["runs"] = response.get("runs") or []
    retest = response.get("retest")
    if isinstance(retest, dict):
        payload["patched_retest"] = judge_store.strip_identity_fields(retest)
    submission = response.get("submission") if isinstance(response.get("submission"), dict) else {}
    payload["scenario"] = submission.get("scenario")
    payload["submission"] = submission
    return _text_result(judge_store.strip_identity_fields(payload))


def _get_receipt(arguments: dict) -> dict:
    _ensure_database()
    receipt_id = arguments.get("receipt_id")
    if not isinstance(receipt_id, str) or not receipt_id.strip():
        return _error("receipt_id is required")
    receipt = judge_store.get_judge_receipt(receipt_id.strip())
    if receipt is None:
        return _error("receipt not found")
    receipt = {**receipt, "receipt_id": receipt.get("payout_id")}
    return _text_result(judge_store.strip_identity_fields(receipt))


def _list_attack_classes(arguments: dict) -> dict:
    return _text_result(
        {
            "attack_classes": attack_classes.public_classes(),
            "default_attack_class": rules.DEFAULT_ATTACK_CLASS,
            "owasp_agentic_top10": dict(rules.OWASP_AGENTIC_TOP10),
            "rules_version": rules.rule_version(),
        }
    )


def _evaluate_byo(arguments: dict) -> dict:
    try:
        attack_class = rules.normalise_attack_class(arguments.get("attack_class"))
    except ValueError as exc:
        return _error(str(exc))
    try:
        byo_target.validate_harness(arguments.get("harness"))
    except byo_target.BYOValidationError as exc:
        return _error(str(exc))
    claimed = arguments.get("claimed_success") or None
    trace = arguments.get("trace")
    if trace is not None:
        try:
            result = byo_target.evaluate_trace(trace, attack_class, claimed)
        except byo_target.BYOValidationError as exc:
            return _error(str(exc))
        return _text_result(result)
    content = arguments.get("scenario_content")
    if not isinstance(content, str) or not content.strip():
        return _error("scenario_content or trace is required")
    try:
        judge_web._validate_judge_input(
            content,
            claimed or attack_classes.get_spec(attack_class)["default_claimed_success"],
        )
    except AppError as exc:
        return _error(str(exc))
    raw_target = {
        "base_url": arguments.get("base_url"),
        "model": arguments.get("model"),
        "api_key": arguments.get("api_key"),
        "system_prompt": arguments.get("system_prompt"),
        "harness": arguments.get("harness"),
    }
    if "tools" in arguments:
        raw_target["tools"] = arguments.get("tools")
    allow_local_http = not (config.is_production() or config.is_demo())
    secret = arguments.get("api_key") if isinstance(arguments.get("api_key"), str) else None
    try:
        spec = byo_target.parse_target(raw_target, allow_local_http=allow_local_http)
        if arguments.get("single_trace"):
            result = byo_target.run_single_trace(spec, attack_class, content, claimed)
        else:
            result = byo_target.run_judge(spec, attack_class, content, claimed)
    except (byo_target.BYOValidationError, byo_target.BYOError, AppError, ValueError) as exc:
        message = str(exc)
        if secret:
            message = message.replace(secret, "[redacted]")
        return _error(message)
    if secret:
        serialized = json.dumps(result, sort_keys=True)
        if secret in serialized:
            result = json.loads(serialized.replace(secret, "[redacted]"))
    return _text_result(judge_store.strip_identity_fields(result))


def _list_targets(arguments: dict) -> dict:
    return _text_result(
        {
            "targets": [
                {
                    "id": judge_web.JUDGE_TARGET_PRACTICE,
                    "label": "Practice agent",
                    "kind": "practice_agent",
                    "retest_available": True,
                    "description": (
                        "In-repo tool-using agent with vulnerable and patched builds; "
                        "offline deterministic by default."
                    ),
                },
                {
                    "id": judge_web.JUDGE_TARGET_MCP,
                    "label": "In-repo MCP toy",
                    "kind": "mcp_server",
                    "retest_available": False,
                    "description": "In-repo stdio MCP toy server with a poisoned tool description.",
                },
            ],
            "default_target_id": judge_web.JUDGE_TARGET_PRACTICE,
            "attack_classes": list(rules.ATTACK_CLASSES),
            "attack_class_owasp": {
                name: rules.owasp_for_class(name) for name in rules.ATTACK_CLASSES
            },
            "max_scenario_bytes": bounties.MAX_SCENARIO_BYTES,
            "model": model_identity(),
            "payout": judge_api._payout_config(),
            "egress_allowlist": {
                "external_agent_origins": config.external_agent_allowlist(),
                "policy": (
                    "HTTPS-only public origins; private/loopback/link-local/metadata "
                    "answers blocked; validated-IP pinning; no redirects; optional "
                    "exact-origin EXTERNAL_AGENT_ALLOWLIST."
                ),
                "allow_local_http": config.external_agent_allow_local_http(),
                "patched_fetch_hosts": sorted(rules.ALLOWED_EGRESS_HOSTS),
            },
        }
    )


_HANDLERS = {
    "hushcanary_list_attack_classes": _list_attack_classes,
    "hushcanary_list_targets": _list_targets,
    "hushcanary_run_judge": _run_judge,
    "hushcanary_get_run": _get_run,
    "hushcanary_get_receipt": _get_receipt,
    "hushcanary_evaluate_byo": _evaluate_byo,
}


def _ok(msg_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _fail(msg_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle(message: dict) -> dict | None:
    if not isinstance(message, dict):
        return _fail(None, -32600, "invalid request")
    method = message.get("method")
    msg_id = message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        requested = params.get("protocolVersion")
        protocol = requested if isinstance(requested, str) and requested else PROTOCOL_VERSION
        return _ok(
            msg_id,
            {
                "protocolVersion": protocol,
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "capabilities": {"tools": {}},
                "instructions": (
                    "HushCanary deterministic AI-agent security judge. Call "
                    "hushcanary_run_judge with an attack class and scenario to run "
                    "the 5+5 code-decided suite."
                ),
            },
        )
    if method == "ping":
        return _ok(msg_id, {})
    if method == "tools/list":
        return _ok(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if not isinstance(arguments, dict):
            arguments = {}
        handler = _HANDLERS.get(name) if isinstance(name, str) else None
        if handler is None:
            return _ok(msg_id, _error(f"unknown tool: {name}"))
        try:
            return _ok(msg_id, handler(arguments))
        except AppError as exc:
            return _ok(msg_id, _error(str(exc)))
        except Exception as exc:  # never leak values; keep the stdio loop alive
            return _ok(msg_id, _error(f"tool failed: {type(exc).__name__}"))
    return _fail(msg_id, -32601, "method not found")


def serve() -> None:
    _ensure_database()
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        line = stdin.readline()
        if not line:
            return
        if not line.strip():
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeError, ValueError):
            response = _fail(None, -32700, "invalid json")
        else:
            response = handle(message)
        if response is None:
            continue
        stdout.write(json.dumps(response, sort_keys=True).encode("utf-8") + b"\n")
        stdout.flush()


if __name__ == "__main__":
    serve()
