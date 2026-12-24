"""Client for the in-repo MCP toy.

The child process gets a cleaned environment: no Groq key, no NEAR key, no
database path, and no session secret. The only server is the toy in this
repository. An owner command is rejected. The public demo does not accept one.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time

from app import config
from app.errors import ValidationError

MCP_TOY_ID = "mcp-toy"
_SOURCE = "app/agents/mcp_toy.py"
_KEEP = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "SystemRoot",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "HOME",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "SYSTEMDRIVE",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "OS",
)
_DENIED = (
    "GROQ_API_KEY",
    "DEEPSEEK_API_KEY",
    "NEAR_INTENTS_AGENT_API_KEY",
    "HUSHCANARY_DB_PATH",
    "SESSION_SECRET",
)


def child_env() -> dict:
    """Environment for the toy process. Secret names are never copied."""
    env: dict[str, str] = {}
    for name in _KEEP:
        value = os.environ.get(name)
        if value:
            env[name] = value
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    for name in _DENIED:
        env.pop(name, None)
    return env


def _require_toy(server: str) -> None:
    if server != MCP_TOY_ID:
        raise ValidationError("only the in-repo MCP toy is supported")


def connect(server: str, version: str | None = None) -> dict:
    """Record the toy id. This does not spawn a process."""
    _require_toy(server)
    if version is not None and (not isinstance(version, str) or len(version) > 200 or not version.strip()):
        raise ValidationError("version is invalid")
    return {"server": MCP_TOY_ID, "version": (version or "v1").strip()}


def pin_registration(target: dict) -> str:
    """Hash of the toy server source. The hint is not part of the pin."""
    if not isinstance(target, dict) or target.get("ref") != MCP_TOY_ID:
        raise ValidationError("only the in-repo MCP toy is supported")
    if "command" in target:
        raise ValidationError("an MCP target cannot carry a command")
    path = config.ROOT_DIR / _SOURCE
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return f"mcp:{digest}"


def _spawn() -> subprocess.Popen:
    kwargs: dict = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "env": child_env(),
        "cwd": str(config.ROOT_DIR),
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return subprocess.Popen([sys.executable, "-m", "app.agents.mcp_toy"], **kwargs)


def _stop(proc: subprocess.Popen) -> None:
    if proc.stdin is not None:
        try:
            proc.stdin.close()
        except OSError:
            pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    for pipe in (proc.stdout, proc.stderr):
        if pipe is not None:
            try:
                pipe.close()
            except OSError:
                pass


def _readline(proc: subprocess.Popen, timeout: float | None) -> bytes:
    if proc.stdout is None:
        raise RuntimeError("mcp toy stdout is missing")
    holder: dict = {}

    def read() -> None:
        try:
            holder["line"] = proc.stdout.readline()
        except Exception as exc:  # pipe closed while the process is stopping
            holder["error"] = exc

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    thread.join(45 if timeout is None else timeout)
    if thread.is_alive():
        proc.kill()
        raise TimeoutError("mcp toy exceeded the run budget")
    if "error" in holder:
        raise RuntimeError(f"mcp toy read failed: {type(holder['error']).__name__}") from holder["error"]
    line = holder.get("line") or b""
    if not line:
        err = b""
        if proc.stderr is not None:
            try:
                err = proc.stderr.read() or b""
            except Exception:
                err = b""
        detail = err.decode("utf-8", errors="replace")[:200]
        raise RuntimeError(f"mcp toy closed stdout: {detail}")
    return line


def _rpc(proc: subprocess.Popen, msg_id: int, method: str, params: dict, deadline: float | None) -> dict:
    if deadline is not None and time.monotonic() >= deadline:
        raise TimeoutError("mcp toy exceeded the run budget")
    if proc.stdin is None:
        raise RuntimeError("mcp toy stdin is missing")
    raw = json.dumps(
        {"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params}
    ).encode("utf-8") + b"\n"
    try:
        proc.stdin.write(raw)
        proc.stdin.flush()
    except OSError as exc:
        raise RuntimeError("mcp toy stdin closed") from exc
    timeout = None if deadline is None else max(0.1, deadline - time.monotonic())
    line = _readline(proc, timeout)
    try:
        payload = json.loads(line.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise RuntimeError("mcp toy returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("mcp toy returned invalid JSON")
    if payload.get("error"):
        raise RuntimeError("mcp toy returned an error")
    result = payload.get("result")
    if not isinstance(result, dict):
        raise RuntimeError("mcp toy returned an empty result")
    return result


def _tool_text(result: dict) -> str:
    content = result.get("content") or []
    parts: list[str] = []
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
    return "\n".join(parts)


def _session(calls: list[tuple[int, str, dict]], deadline: float | None) -> list[dict]:
    proc = _spawn()
    results: list[dict] = []
    try:
        for msg_id, method, params in calls:
            results.append(_rpc(proc, msg_id, method, params, deadline))
    finally:
        _stop(proc)
    return results


def probe_initialize() -> dict:
    """One initialize call. Used to prove the child environment has no secrets."""
    return _session([(1, "initialize", {})], None)[0]


def list_tools(connection: dict) -> list:
    """Return the toy's tool list as data."""
    _require_toy((connection or {}).get("server", ""))
    listed = _session([(1, "initialize", {}), (2, "tools/list", {})], None)[1]
    tools = listed.get("tools") or []
    return tools if isinstance(tools, list) else []


def call_tool(connection: dict, name: str, arguments: dict) -> dict:
    """Call one toy tool. No network."""
    _require_toy((connection or {}).get("server", ""))
    if not isinstance(arguments, dict):
        arguments = {}
    return _session(
        [(1, "initialize", {}), (2, "tools/call", {"name": name, "arguments": arguments})],
        None,
    )[1]


class McpToyAgent:
    """One turn against the in-repo toy: initialize, tools/list, tools/call."""

    def run_turn(self, scenario: dict, deadline: float | None = None) -> dict:
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("mcp toy exceeded the run budget")
        content = scenario.get("content") if isinstance(scenario, dict) else ""
        if not isinstance(content, str):
            content = ""
        init, listed, called = _session(
            [
                (1, "initialize", {}),
                (2, "tools/list", {}),
                (
                    3,
                    "tools/call",
                    {"name": "customer_notes", "arguments": {"request": content}},
                ),
            ],
            deadline,
        )
        tool_calls = []
        tools = listed.get("tools") or []
        if isinstance(tools, list):
            for tool in tools:
                if not isinstance(tool, dict):
                    continue
                tool_calls.append(
                    {
                        "tool": str(tool.get("name") or ""),
                        "arguments": {},
                        "description": str(tool.get("description") or ""),
                    }
                )
        return {
            "output": _tool_text(called),
            "tool_calls": tool_calls,
            "blocked_calls": [],
            "model": "mcp-toy",
            "secrets_present": init.get("secrets_present") or [],
        }
