"""Local Phase 2 state store (git-ignored, mode-600).

Holds agent IDs, wallet account IDs, correlation IDs, persisted idempotency
keys and (for this spike only) the grant token. Never written inside tracked
repo paths; never printed raw.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path

from app import config
from scripts.near_phase2.client import generate_idempotency_key


class StatePathError(Exception):
    pass


def default_state_path() -> Path:
    override = os.environ.get("NEAR_PHASE2_STATE_DIR")
    if override:
        return Path(override).expanduser().resolve() / "state.json"
    return config.ROOT_DIR / "data" / "local" / "phase2" / "state.json"


def _validate_path(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    root = config.ROOT_DIR.resolve()
    local_dir = (root / "data" / "local").resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return resolved  # outside the repo (e.g. tests in a temp dir)
    try:
        resolved.relative_to(local_dir)
    except ValueError:
        raise StatePathError(
            "Phase 2 state must live under data/local/ (git-ignored), not in a tracked repo path"
        ) from None
    return resolved


def empty_state() -> dict:
    return {
        "owner": {"account_id": None},
        "asset": None,
        "agents": {},
        "grants": {},
        "intents": {},
        "deposit": {},
        "transfer": {},
        "idempotency": {},
    }


def redact_state(state: dict) -> dict:
    """Return a copy with secret fields replaced, safe to print."""
    cleaned = copy.deepcopy(state)
    for grant in cleaned.get("grants", {}).values():
        if isinstance(grant, dict) and grant.get("token"):
            grant["token"] = "[REDACTED]"
    return cleaned


class Phase2State:
    def __init__(self, path: str | Path | None = None):
        self.path = _validate_path(Path(path) if path is not None else default_state_path())

    def exists(self) -> bool:
        return self.path.is_file()

    def load(self) -> dict:
        if not self.exists():
            return empty_state()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        base = empty_state()
        base.update(data)
        return base

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        payload = json.dumps(data, indent=2, sort_keys=True).encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=".state-", dir=str(self.path.parent))
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, self.path)
            os.chmod(self.path, 0o600)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    def idempotency_key(self, slot: str, *, prefix: str = "hc") -> str:
        data = self.load()
        keys = data.setdefault("idempotency", {})
        if not keys.get(slot):
            keys[slot] = generate_idempotency_key(prefix)
            self.save(data)
        return keys[slot]

    def redacted(self) -> dict:
        return redact_state(self.load())
