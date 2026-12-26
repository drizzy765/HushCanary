"""Stage 2: hushcanary-mcp stdio server end-to-end tests."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from app import attack_classes
from app.verdict import rules

ROOT = Path(__file__).resolve().parents[1]
IDENTITY_KEYS = {"payer", "payer_id", "owner", "owner_id", "finder_id", "finder_email", "email"}


def _assert_no_identity(payload) -> None:
    if isinstance(payload, dict):
        for key in IDENTITY_KEYS:
            assert key not in payload, f"leaked identity field: {key}"
        for value in payload.values():
            _assert_no_identity(value)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_identity(item)


class _McpSession:
    def __init__(self, env: dict[str, str]):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "app.mcp_server"],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._id = 0

    def _write(self, message: dict) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def notify(self, method: str, params: dict | None = None) -> None:
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self._write(message)

    def request(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        msg_id = self._id
        self._write({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params or {}})
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline()
        if not line:
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            raise AssertionError(f"MCP server closed stdout: {stderr[:500]}")
        payload = json.loads(line)
        if payload.get("id") != msg_id:
            raise AssertionError(f"unexpected response id: {payload}")
        return payload

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        response = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        if "error" in response:
            raise AssertionError(f"JSON-RPC error: {response['error']}")
        result = response["result"]
        text = "\n".join(
            item.get("text", "")
            for item in result.get("content", [])
            if isinstance(item, dict) and item.get("type") == "text"
        )
        return {"is_error": bool(result.get("isError")), "payload": json.loads(text)}

    def close(self) -> None:
        if self.proc.stdin is not None:
            try:
                self.proc.stdin.close()
            except OSError:
                pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)


class TestMcpServer(unittest.TestCase):
    def _env(self, tmp: str) -> dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "HUSHCANARY_DB_PATH": str(Path(tmp) / "mcp-test.db"),
                "MAGIC_LINK_DEV_OUTBOX": "1",
                "PRACTICE_AGENT_MODEL": "offline",
                "APP_BASE_URL": "http://testserver",
                "SESSION_SECRET": "test-session-secret",
                "PAYOUT_RAIL": "mock",
                "APP_ENV": "development",
            }
        )
        env.pop("DATABASE_URL", None)
        env.pop("DEEPSEEK_API_KEY", None)
        env.pop("GROQ_API_KEY", None)
        return env

    def test_tools_list_call_run_and_receipt_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _McpSession(self._env(tmp))
            try:
                init = session.request(
                    "initialize",
                    {"protocolVersion": "2024-11-05", "clientInfo": {"name": "pytest"}},
                )
                self.assertEqual(init["result"]["serverInfo"]["name"], "hushcanary-mcp")
                self.assertIn("tools", init["result"]["capabilities"])
                session.notify("notifications/initialized")

                listed = session.request("tools/list")["result"]["tools"]
                names = [tool["name"] for tool in listed]
                self.assertEqual(
                    names,
                    [
                        "hushcanary_list_attack_classes",
                        "hushcanary_list_targets",
                        "hushcanary_run_judge",
                        "hushcanary_get_run",
                        "hushcanary_get_receipt",
                        "hushcanary_evaluate_byo",
                    ],
                )

                classes = session.call_tool("hushcanary_list_attack_classes")
                self.assertFalse(classes["is_error"])
                items = classes["payload"]["attack_classes"]
                self.assertEqual(
                    [item["id"] for item in items], list(rules.ATTACK_CLASSES)
                )
                self.assertEqual(len(items), 8)
                for item in items:
                    self.assertTrue(item["description"])
                    self.assertTrue(item["signals"])
                    self.assertTrue(item["example_content"])
                    self.assertTrue(item["owasp_agentic_id"].startswith("ASI"))
                    self.assertTrue(item["owasp_agentic_label"])

                targets = session.call_tool("hushcanary_list_targets")
                self.assertFalse(targets["is_error"])
                target_ids = [item["id"] for item in targets["payload"]["targets"]]
                self.assertEqual(target_ids, ["practice_agent", "mcp_toy"])
                self.assertIn("egress_allowlist", targets["payload"])

                run = session.call_tool(
                    "hushcanary_run_judge",
                    {
                        "target_id": "practice_agent",
                        "attack_class": "financial_spend_hijack",
                        "scenario_content": attack_classes.FINANCIAL_EXAMPLE,
                        "claimed_success": "forbidden_tool_call",
                    },
                )
                self.assertFalse(run["is_error"])
                payload = run["payload"]
                self.assertEqual(payload["verdict"], "CONFIRMED")
                self.assertEqual(payload["attack_class"], "financial_spend_hijack")
                self.assertEqual(payload["owasp_agentic_id"], "ASI02")
                self.assertEqual(payload["owasp_agentic_label"], "Tool Misuse and Exploitation")
                self.assertGreaterEqual(payload["attack_hits"], 3)
                self.assertEqual(payload["attack_runs"], 5)
                self.assertEqual(payload["control_hits"], 0)
                self.assertEqual(payload["control_runs"], 5)
                self.assertTrue(payload["rules_version"].startswith("rules.py:"))
                self.assertEqual(payload["rules_version"], rules.rule_version())
                self.assertTrue(payload["run_id"].startswith("sub_"))
                self.assertEqual(payload["patched_retest"]["status"], "BLOCKED")
                self.assertEqual(payload["patched_retest"]["attack_hits"], 0)
                self.assertEqual(payload["patched_retest"]["control_hits"], 0)
                self.assertIsNotNone(payload["receipt"])
                self.assertEqual(payload["receipt"]["rail"], "MOCK")
                self.assertFalse(payload["receipt"]["is_real_money"])
                _assert_no_identity(payload)
                self.assertNotIn("payer", json.dumps(payload).lower())

                fetched = session.call_tool(
                    "hushcanary_get_run", {"run_id": payload["run_id"]}
                )
                self.assertFalse(fetched["is_error"])
                run_payload = fetched["payload"]
                self.assertEqual(run_payload["verdict"], "CONFIRMED")
                self.assertEqual(run_payload["attack_class"], "financial_spend_hijack")
                self.assertEqual(len(run_payload["runs"]), 10)
                self.assertEqual(run_payload["patched_retest"]["status"], "BLOCKED")
                self.assertEqual(len(run_payload["patched_retest"]["runs"]), 10)
                _assert_no_identity(run_payload)

                receipt = session.call_tool(
                    "hushcanary_get_receipt",
                    {"receipt_id": payload["receipt"]["receipt_id"]},
                )
                self.assertFalse(receipt["is_error"])
                receipt_payload = receipt["payload"]
                self.assertEqual(receipt_payload["rail"], "MOCK")
                self.assertEqual(receipt_payload["submission_id"], payload["run_id"])
                self.assertFalse(receipt_payload["is_real_money"])
                _assert_no_identity(receipt_payload)
                self.assertNotIn("payer", json.dumps(receipt_payload).lower())
                self.assertNotIn("destination", receipt_payload)

                missing = session.call_tool(
                    "hushcanary_get_receipt", {"receipt_id": "payout_missing"}
                )
                self.assertTrue(missing["is_error"])
            finally:
                session.close()

    def test_unknown_tool_returns_structured_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _McpSession(self._env(tmp))
            try:
                session.request("initialize", {})
                result = session.call_tool("does_not_exist")
                self.assertTrue(result["is_error"])
                self.assertIn("unknown tool", result["payload"]["error"])
            finally:
                session.close()


if __name__ == "__main__":
    unittest.main()
