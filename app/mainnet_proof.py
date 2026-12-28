"""Read-only loader for the verified NEAR mainnet Gate 2 proof.

The only source of truth is ``docs/evidence/phase2/summary.json`` (sanitized
evidence from the real 26 Dec 2026 $1.00 USDC confidential transfer). Nothing
here invents or rewrites a hash, amount, or receipt field. If the evidence file
is absent or malformed the loader degrades to ``available: false``.
"""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from app import config

EVIDENCE_RELPATH = "docs/evidence/phase2/summary.json"
EXPECTED_LEAF_INDEX = "22216"

_FORBIDDEN_KEY_MARKERS = (
    "payer",
    "owner",
    "private_key",
    "secret",
    "signing_key",
    "seed",
    "mnemonic",
)


def evidence_path() -> Path:
    return Path(config.ROOT_DIR) / EVIDENCE_RELPATH


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _format_atomic(raw: Any, decimals: int | None) -> str | None:
    amount = _decimal(raw)
    if amount is None or decimals is None or decimals < 0:
        return None
    scale = Decimal(10) ** int(decimals)
    human = amount / scale
    if decimals >= 2:
        return f"{human:.2f}"
    return format(human.normalize(), "f")


def _opening_payload(opening: Any) -> dict[str, Any]:
    if not isinstance(opening, str) or "\n" not in opening:
        return {}
    try:
        parsed = json.loads(opening.split("\n", 1)[1])
    except (ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _forbidden_keys(value: Any, prefix: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            name = str(key)
            lowered = name.lower()
            path = f"{prefix}.{name}" if prefix else name
            if (
                any(marker in lowered for marker in _FORBIDDEN_KEY_MARKERS)
                or lowered.endswith("_key")
                or lowered == "key"
            ):
                found.append(path)
            found.extend(_forbidden_keys(child, path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_forbidden_keys(child, f"{prefix}[{index}]"))
    return found


def _payer_less_check(details: dict[str, Any], terms: dict[str, Any]) -> dict[str, Any]:
    details_fields = _forbidden_keys(details, "details")
    terms_fields = _forbidden_keys(terms, "terms")
    forbidden = details_fields + terms_fields
    return {
        "verified": not forbidden,
        "payer_wallet": None,
        "owner_account": None,
        "keys_in_details": any(path.startswith("details") for path in details_fields),
        "keys_in_terms": any(path.startswith("terms") for path in terms_fields),
        "forbidden_fields": forbidden,
        "checked_fields": ["details", "terms"],
        "statement": (
            "Zero payer wallet, zero owner account, and zero key fields in details or terms."
            if not forbidden
            else "Forbidden payer/owner/key field found in the receipt payload."
        ),
    }


def _verify_receipt_proof(
    *,
    audit_receipt: dict[str, Any],
    evidence_hash: str | None,
    receipt: dict[str, Any],
    details: dict[str, Any],
    payer_less: dict[str, Any],
) -> dict[str, Any]:
    """Recompute SHA-256 over the committed receipt terms and check Gate 2 anchors."""
    raw_terms = audit_receipt.get("terms")
    terms_sha256 = (
        hashlib.sha256(raw_terms.encode("utf-8")).hexdigest()
        if isinstance(raw_terms, str)
        else None
    )
    leaf_index = audit_receipt.get("leaf_index")
    leaf_text = str(leaf_index) if leaf_index is not None else None
    checks = {
        "sha256_matches_evidence_hash": bool(
            terms_sha256 and evidence_hash and terms_sha256 == evidence_hash
        ),
        "leaf_matches": leaf_text == EXPECTED_LEAF_INDEX,
        "status_proven": receipt.get("status") == "PROVEN",
        "confidential": details.get("confidential") is True,
        "payer_less_verified": payer_less.get("verified") is True,
    }
    return {
        "verified": all(checks.values()),
        "expected_leaf_index": EXPECTED_LEAF_INDEX,
        "leaf_index": leaf_text,
        "terms_sha256": terms_sha256,
        "evidence_hash": evidence_hash,
        **checks,
    }


def _unavailable(reason: str, path: Path | None = None) -> dict[str, Any]:
    return {
        "available": False,
        "reason": reason,
        "source_file": EVIDENCE_RELPATH,
        "path": str(path) if path is not None else None,
        "proof": None,
    }


def load_mainnet_proof(path: Path | None = None) -> dict[str, Any]:
    """Build the verified proof payload from the sanitized evidence JSON."""
    source = Path(path) if path is not None else evidence_path()
    if not source.is_file():
        return _unavailable("evidence file not found", source)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _unavailable(f"evidence file unreadable: {type(exc).__name__}", source)
    if not isinstance(data, dict):
        return _unavailable("evidence file is not a JSON object", source)

    deposit = data.get("deposit") if isinstance(data.get("deposit"), dict) else {}
    transfer = data.get("transfer") if isinstance(data.get("transfer"), dict) else {}
    asset = data.get("asset") if isinstance(data.get("asset"), dict) else {}
    receipt = transfer.get("receipt") if isinstance(transfer.get("receipt"), dict) else {}
    details = receipt.get("details") if isinstance(receipt.get("details"), dict) else {}
    audit_receipt = receipt.get("receipt") if isinstance(receipt.get("receipt"), dict) else {}
    if not transfer or not receipt or not details or not audit_receipt:
        return _unavailable("evidence file is incomplete", source)

    terms: dict[str, Any] = {}
    raw_terms = audit_receipt.get("terms")
    if isinstance(raw_terms, str) and raw_terms.strip():
        try:
            parsed_terms = json.loads(raw_terms)
            if isinstance(parsed_terms, dict):
                terms = parsed_terms
        except ValueError:
            terms = {}
    elif isinstance(raw_terms, dict):
        terms = raw_terms

    opening = _opening_payload(audit_receipt.get("opening"))
    evidence_hash = (
        opening.get("evidenceHash")
        if isinstance(opening.get("evidenceHash"), str)
        else None
    )
    decimals_raw = asset.get("decimals")
    try:
        decimals = int(decimals_raw) if decimals_raw is not None else None
    except (TypeError, ValueError):
        decimals = None
    amount_raw = str(transfer.get("amount") or deposit.get("amount") or "")
    settled_at = details.get("settled_at")
    intent_hash = details.get("intent_hash")
    deposit_tx = deposit.get("tx_hash")
    payer_less = _payer_less_check(details, terms)

    proof = {
        "gate": data.get("gate"),
        "network": "NEAR mainnet",
        "source_file": EVIDENCE_RELPATH,
        "asset": {
            "asset_id": asset.get("asset_id") or details.get("asset"),
            "symbol": asset.get("symbol"),
            "blockchain": asset.get("blockchain"),
            "decimals": decimals,
            "price_usd": asset.get("price"),
        },
        "amount_atomic": amount_raw,
        "amount_human": _format_atomic(amount_raw, decimals),
        "usd_value": details.get("usd_value"),
        "deposit": {
            "tx_hash": deposit_tx,
            "correlation_id": deposit.get("correlation_id"),
            "status": deposit.get("status"),
            "amount": deposit.get("amount"),
            "min_amount": deposit.get("min_amount"),
            "agent_balance_raw": deposit.get("agent_balance_raw"),
            "asset_id": deposit.get("asset_id"),
        },
        "transfer": {
            "correlation_id": transfer.get("correlation_id"),
            "status": transfer.get("status"),
            "amount": transfer.get("amount"),
            "recipient": transfer.get("recipient"),
            "recipient_balance_raw": transfer.get("recipient_balance_raw"),
            "intent_hash": intent_hash,
            "confidential": details.get("confidential"),
            "settled_at": settled_at,
            "reference": details.get("reference"),
            "policy_epoch": details.get("policy_epoch"),
        },
        "receipt": {
            "status": receipt.get("status"),
            "type": receipt.get("type"),
            "correlation_id": receipt.get("correlation_id"),
            "leaf_index": audit_receipt.get("leaf_index"),
            "origin": audit_receipt.get("origin"),
            "evidence_hash": evidence_hash,
            "version": audit_receipt.get("version"),
        },
        "payer_less": payer_less,
        "verification": _verify_receipt_proof(
            audit_receipt=audit_receipt,
            evidence_hash=evidence_hash,
            receipt=receipt,
            details=details,
            payer_less=payer_less,
        ),
        "raw_receipt": copy.deepcopy(receipt),
        "raw_evidence": copy.deepcopy(data),
    }
    return {
        "available": True,
        "reason": None,
        "source_file": EVIDENCE_RELPATH,
        "path": str(source),
        "proof": proof,
    }
