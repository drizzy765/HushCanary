"""Verify or export the local audit chain.

Usage:
    python -m app.audit verify
    python -m app.audit export

Export rows are the chain columns only: sequence, time, actor, event, ref,
and hashes. Scenario text is not in the log.
"""
from __future__ import annotations

import json
import sys

from app.audit import log as audit


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["verify"]:
        ok = audit.verify_chain()
        print("ok" if ok else "fail")
        return 0 if ok else 1
    if args == ["export"]:
        json.dump(audit.export_events(), sys.stdout)
        sys.stdout.write("\n")
        return 0
    print("usage: python -m app.audit verify|export", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
