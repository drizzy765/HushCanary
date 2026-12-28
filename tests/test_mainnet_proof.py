"""Gate 2 verified NEAR mainnet proof loader and read-only endpoint."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import mainnet_proof
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "docs" / "evidence" / "phase2" / "summary.json"


def _client():
    return TestClient(app, follow_redirects=False)


class TestMainnetProofLoader(unittest.TestCase):
    def test_reads_the_recorded_gate2_evidence(self):
        result = mainnet_proof.load_mainnet_proof()
        self.assertTrue(result["available"])
        proof = result["proof"]
        self.assertEqual(proof["network"], "NEAR mainnet")
        self.assertEqual(proof["amount_atomic"], "1000000")
        self.assertEqual(proof["amount_human"], "1.00")
        self.assertEqual(proof["asset"]["symbol"], "USDC")
        self.assertEqual(proof["asset"]["decimals"], 6)
        self.assertEqual(proof["deposit"]["tx_hash"], "HunL1GXtWDCGntpCwhn9DJZLwNcZDGNqrGtYcktGHR5r")
        self.assertEqual(proof["deposit"]["status"], "SUCCESS")
        self.assertEqual(
            proof["transfer"]["correlation_id"],
            "op_9-pQROl03EWG00O2dirTFTQQfGjZRvA92UnX2MM-7YY",
        )
        self.assertEqual(
            proof["transfer"]["intent_hash"],
            "9ifv3fadyGnNCrUZLTGSQ9wAJB8SDoCr7pdjJhJjYh5d",
        )
        self.assertEqual(proof["transfer"]["settled_at"], "2026-12-26T19:18:09.020Z")
        self.assertIs(proof["transfer"]["confidential"], True)
        self.assertEqual(proof["transfer"]["recipient_balance_raw"], "1000000")
        self.assertEqual(proof["receipt"]["status"], "PROVEN")
        self.assertEqual(proof["receipt"]["leaf_index"], "22216")
        self.assertEqual(proof["receipt"]["origin"], "api.agentsonintents.com/log")
        self.assertEqual(
            proof["receipt"]["evidence_hash"],
            "6e54e5ef7750fe33091ee8ca9af25a9f5828e21d5a69ee53906bafc1e69947f5",
        )
        self.assertEqual(
            proof["receipt"]["correlation_id"],
            "op_9-pQROl03EWG00O2dirTFTQQfGjZRvA92UnX2MM-7YY",
        )
        verification = proof["verification"]
        self.assertTrue(verification["verified"])
        self.assertEqual(verification["expected_leaf_index"], "22216")
        self.assertEqual(verification["leaf_index"], "22216")
        self.assertTrue(verification["leaf_matches"])
        self.assertEqual(verification["terms_sha256"], proof["receipt"]["evidence_hash"])
        self.assertTrue(verification["sha256_matches_evidence_hash"])
        self.assertTrue(verification["status_proven"])
        self.assertTrue(verification["confidential"])
        self.assertTrue(verification["payer_less_verified"])

    def test_receipt_is_payer_less(self):
        proof = mainnet_proof.load_mainnet_proof()["proof"]
        payer_less = proof["payer_less"]
        self.assertTrue(payer_less["verified"])
        self.assertIsNone(payer_less["payer_wallet"])
        self.assertIsNone(payer_less["owner_account"])
        self.assertFalse(payer_less["keys_in_details"])
        self.assertFalse(payer_less["keys_in_terms"])
        self.assertEqual(payer_less["forbidden_fields"], [])
        serialized = json.dumps(proof["raw_receipt"], sort_keys=True).lower()
        for forbidden in ("payer", "private_key", "secret"):
            self.assertNotIn(forbidden, serialized)
        self.assertNotIn("owner", serialized)
        self.assertIn("terms", proof["raw_receipt"]["receipt"])

    def test_missing_file_degrades_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            result = mainnet_proof.load_mainnet_proof(missing)
        self.assertFalse(result["available"])
        self.assertIn("not found", result["reason"])
        self.assertIsNone(result["proof"])

    def test_malformed_and_incomplete_files_degrade_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            malformed = Path(tmp) / "bad.json"
            malformed.write_text("{not json", encoding="utf-8")
            self.assertFalse(mainnet_proof.load_mainnet_proof(malformed)["available"])
            incomplete = Path(tmp) / "incomplete.json"
            incomplete.write_text(json.dumps({"deposit": {}}), encoding="utf-8")
            result = mainnet_proof.load_mainnet_proof(incomplete)
            self.assertFalse(result["available"])
            self.assertIn("incomplete", result["reason"])

    def test_payer_or_owner_field_fails_the_payer_less_check(self):
        data = json.loads(SUMMARY.read_text(encoding="utf-8"))
        data["transfer"]["receipt"]["details"]["payer_wallet"] = "attacker"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tainted.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            proof = mainnet_proof.load_mainnet_proof(path)["proof"]
        payer_less = proof["payer_less"]
        self.assertFalse(payer_less["verified"])
        self.assertTrue(payer_less["keys_in_details"])
        self.assertIn("details.payer_wallet", payer_less["forbidden_fields"])

    def test_owner_account_in_terms_fails_the_payer_less_check(self):
        data = json.loads(SUMMARY.read_text(encoding="utf-8"))
        terms = json.loads(data["transfer"]["receipt"]["receipt"]["terms"])
        terms["owner_account"] = "drizzy777.near"
        data["transfer"]["receipt"]["receipt"]["terms"] = json.dumps(terms)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tainted-terms.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            proof = mainnet_proof.load_mainnet_proof(path)["proof"]
        payer_less = proof["payer_less"]
        self.assertFalse(payer_less["verified"])
        self.assertTrue(payer_less["keys_in_terms"])
        self.assertIn("terms.owner_account", payer_less["forbidden_fields"])

    def test_tampered_terms_fail_the_sha256_proof_check(self):
        data = json.loads(SUMMARY.read_text(encoding="utf-8"))
        audit = data["transfer"]["receipt"]["receipt"]
        audit["terms"] = audit["terms"].replace('"reference":"hc-phase2-proof"', '"reference":"tampered"')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tampered-terms.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            verification = mainnet_proof.load_mainnet_proof(path)["proof"]["verification"]
        self.assertFalse(verification["verified"])
        self.assertFalse(verification["sha256_matches_evidence_hash"])
        self.assertNotEqual(verification["terms_sha256"], verification["evidence_hash"])
        # Remaining anchors still match; only the SHA-256 check fails.
        self.assertTrue(verification["leaf_matches"])
        self.assertTrue(verification["status_proven"])
        self.assertTrue(verification["confidential"])
        self.assertTrue(verification["payer_less_verified"])

    def test_frontend_public_evidence_copy_matches_the_source_of_truth(self):
        mirror = ROOT / "frontend" / "public" / "evidence" / "phase2-summary.json"
        self.assertTrue(mirror.is_file())
        self.assertEqual(
            json.loads(mirror.read_text(encoding="utf-8")),
            json.loads(SUMMARY.read_text(encoding="utf-8")),
        )


class TestMainnetProofEndpoint(unittest.TestCase):
    def test_endpoint_serves_the_verified_proof(self):
        with _client() as client:
            response = client.get("/api/receipts/mainnet-proof")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("cache-control"), "public, max-age=300")
        data = response.json()
        self.assertTrue(data["available"])
        proof = data["proof"]
        self.assertEqual(proof["deposit"]["tx_hash"], "HunL1GXtWDCGntpCwhn9DJZLwNcZDGNqrGtYcktGHR5r")
        self.assertEqual(proof["receipt"]["leaf_index"], "22216")
        self.assertEqual(proof["receipt"]["status"], "PROVEN")
        self.assertTrue(proof["payer_less"]["verified"])
        self.assertTrue(proof["verification"]["verified"])
        self.assertNotIn("api_key", json.dumps(data).lower())

    def test_endpoint_returns_unavailable_when_evidence_is_absent(self):
        original = mainnet_proof.evidence_path
        mainnet_proof.evidence_path = lambda: Path("/nonexistent/phase2/summary.json")
        try:
            with _client() as client:
                response = client.get("/api/receipts/mainnet-proof")
        finally:
            mainnet_proof.evidence_path = original
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["available"])
        self.assertIsNone(data["proof"])


if __name__ == "__main__":
    unittest.main()
