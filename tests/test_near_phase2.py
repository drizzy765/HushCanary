"""Offline tests for the Phase 2 NEAR Agent API scripts (no network, no real money)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

import httpx

from scripts.near_phase2 import client as near_client
from scripts.near_phase2 import flow as near_flow
from scripts.near_phase2 import policies
from scripts.near_phase2 import state as near_state
from scripts.near_phase2.client import AgentApiClient, AgentApiError

ROOT = Path(__file__).resolve().parents[1]
API_KEY = "test-api-key-secret-value"
GRANT_TOKEN = "ngt_test_grant_token_secret_value"
RECIPIENT_AGENT_ID = "a" * 64
FUNDED_AGENT_ID = "f" * 64
RECIPIENT_WALLET = "b" * 64
FUNDED_WALLET = "c" * 64
GRANT_ID = "g" * 64


def _mock_api(state: dict):
    """Handle every Agent API call the flow makes, recording requests in `state`."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = urlparse(str(request.url))
        path = url.path
        query = parse_qs(url.query)
        body = json.loads(request.content) if request.content else None
        state["requests"].append(
            {
                "method": request.method,
                "path": path,
                "query": query,
                "headers": dict(request.headers),
                "body": body,
            }
        )
        if path == "/v1/whoami":
            return httpx.Response(200, json={"api_key_id": "key-1", "tenant_id": "tenant-1"})
        if path == "/v1/network":
            return httpx.Response(
                200,
                json={
                    "network": "mainnet",
                    "contract_id": "outlayer.near",
                    "supported_owner_types": ["near", "passkey"],
                    "status": {"overall": "operational", "components": []},
                },
            )
        if path == "/v1/tokens":
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "asset_id": "nep141:usdc-base",
                            "symbol": "USDC",
                            "decimals": 6,
                            "blockchain": "base",
                            "price": 1.0,
                            "price_updated_at": None,
                            "price_expires_at": None,
                        },
                        {
                            "asset_id": "nep141:wrap.near",
                            "symbol": "NEAR",
                            "decimals": 24,
                            "blockchain": "near",
                            "price": 2.0,
                            "price_updated_at": None,
                            "price_expires_at": None,
                        },
                    ]
                },
            )
        if path == "/v1/generate-intent":
            itype = body["type"]
            if itype == "agent_create":
                agent_id = (
                    FUNDED_AGENT_ID if "Funded" in body.get("name", "") else RECIPIENT_AGENT_ID
                )
                state.setdefault("agent_names", {})[agent_id] = body["name"]
                payload = {"message": json.dumps({"name": body["name"]}), "recipient": "api.agentsonintents.com", "nonce": "A" * 43 + "="}
                state["generated"][body["name"]] = body
                return httpx.Response(
                    201,
                    json={
                        "correlation_id": f"intent_{len(state['requests'])}_{itype}"[:50],
                        "type": "agent_create",
                        "agent_id": agent_id,
                        "status": "PENDING_SIGNATURE",
                        "expires_at": "2026-12-31T00:00:00Z",
                        "signer": {"type": "near", "account_id": "owner.testnet"},
                        "intent": {"standard": "nep413", "payload": payload},
                        "preview": {"summary": f"create {body['name']}"},
                    },
                )
            if itype == "grant_issue":
                payload = {"message": json.dumps({"grant": True}), "recipient": "api.agentsonintents.com", "nonce": "B" * 43 + "="}
                return httpx.Response(
                    201,
                    json={
                        "correlation_id": f"intent_{itype}",
                        "type": "grant_issue",
                        "agent_id": body["agent_id"],
                        "status": "PENDING_SIGNATURE",
                        "expires_at": "2026-12-31T00:00:00Z",
                        "signer": {"type": "near", "account_id": "owner.testnet"},
                        "intent": {"standard": "nep413", "payload": payload},
                        "preview": {"summary": "issue grant"},
                    },
                )
            return httpx.Response(400, json={"errors": [{"code": "bad_request", "title": "bad"}]})
        if path == "/v1/submit-intent":
            state["submitted"].append(body)
            return httpx.Response(
                202,
                json={"correlation_id": body["correlation_id"], "status": "QUEUED"},
            )
        if path == "/v1/status":
            corr = query["correlation_id"][0]
            if corr.startswith("intent_"):
                if "grant_issue" in corr:
                    return httpx.Response(
                        200,
                        json={
                            "correlation_id": corr,
                            "status": "SUCCESS",
                            "type": "grant_issue",
                            "details": {
                                "grant": {
                                    "grant_id": GRANT_ID,
                                    "label": "HushCanary Phase2 payout",
                                    "expires_at": "2026-12-31T00:00:00Z",
                                }
                            },
                        },
                    )
                agent_id = state.get("last_agent_id") or RECIPIENT_AGENT_ID
                return httpx.Response(
                    200,
                    json={
                        "correlation_id": corr,
                        "agent_id": agent_id,
                        "status": "SUCCESS",
                        "type": "agent_create",
                        "details": {"agent_id": agent_id},
                    },
                )
            if corr == "op_deposit":
                return httpx.Response(200, json={"correlation_id": corr, "status": "SUCCESS"})
            if corr == "op_transfer":
                return httpx.Response(200, json={"correlation_id": corr, "status": "SUCCESS"})
            return httpx.Response(404, json={"errors": [{"code": "not_found", "title": "no"}]})
        if path.startswith("/v1/agents/") and path.endswith("/policy"):
            return httpx.Response(
                200,
                json={
                    "status": "APPLIED",
                    "provider_policy_synced": True,
                    "revision": 1,
                    "policy": {},
                },
            )
        if path.startswith("/v1/agents/") and path.endswith("/grants"):
            return httpx.Response(
                200, json={"data": [{"grant_id": GRANT_ID, "label": "HushCanary Phase2 payout"}]}
            )
        if path.startswith("/v1/agents/") and path.endswith("/balances"):
            agent_id = path.split("/")[3]
            balance = state.get("balances", {}).get(agent_id, "0")
            return httpx.Response(
                200,
                json={
                    "near_account_id": RECIPIENT_WALLET,
                    "source": "confidential",
                    "balances": [
                        {
                            "asset_id": state.get("asset_id", "nep141:usdc-base"),
                            "symbol": "USDC",
                            "decimals": 6,
                            "blockchain": "base",
                            "balance_raw": balance,
                            "balance": str(int(balance) / 1_000_000),
                        }
                    ],
                },
            )
        if path.startswith("/v1/agents/") and path.endswith("/deposit"):
            state["deposit_body"] = body
            return httpx.Response(
                202,
                json={
                    "correlation_id": "op_deposit",
                    "status": "PENDING_DEPOSIT",
                    "details": {
                        "deposit_address": "0xDepositAddressTest",
                        "memo": "hc-memo",
                        "min_amount": "500",
                        "expires_at": "2026-12-31T00:00:00Z",
                    },
                },
            )
        if path.startswith("/v1/agents/") and path.endswith("/transfer"):
            state["transfer_body"] = body
            state["transfer_headers"] = dict(request.headers)
            return httpx.Response(
                202,
                json={"correlation_id": "op_transfer", "status": "PROCESSING"},
            )
        if "/operations/" in path and path.endswith("/receipt"):
            return httpx.Response(
                200,
                json={
                    "correlation_id": "op_transfer",
                    "type": "transfer",
                    "status": "PROVEN",
                    "details": {
                        "terms": {
                            "asset": state.get("asset_id", "nep141:usdc-base"),
                            "amount": state.get("transfer_amount", "500"),
                            "recipient": RECIPIENT_WALLET,
                            "confidential": True,
                            "reference": "hc-phase2-proof",
                        },
                        "settled_at": "2026-12-23T00:00:00Z",
                    },
                    "receipt": {"version": 1, "terms": {"amount": "500"}},
                },
            )
        if path.startswith("/v1/agents/") and len([p for p in path.split("/") if p]) == 3:
            agent_id = path.split("/")[3]
            wallet = RECIPIENT_WALLET if agent_id == RECIPIENT_AGENT_ID else FUNDED_WALLET
            return httpx.Response(
                200,
                json={"id": agent_id, "status": "ACTIVE", "wallet": {"near_account_id": wallet}},
            )
        return httpx.Response(404, json={"errors": [{"code": "not_found", "title": path}]})

    return handler


class TestAgentApiClient(unittest.TestCase):
    def _client(self, handler):
        transport = httpx.MockTransport(handler)
        return AgentApiClient(API_KEY, "https://api.test", transport=transport)

    def test_request_paths_headers_and_bodies(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            path = urlparse(str(request.url)).path
            if path == "/v1/whoami":
                return httpx.Response(200, json={"api_key_id": "k", "tenant_id": "t"})
            if path == "/v1/generate-intent":
                return httpx.Response(201, json={"correlation_id": "intent_x"})
            if path.endswith("/transfer"):
                return httpx.Response(202, json={"correlation_id": "op_x", "status": "PROCESSING"})
            if path.endswith("/deposit"):
                return httpx.Response(202, json={"correlation_id": "op_d"})
            return httpx.Response(200, json={})

        api = self._client(handler)
        self.assertEqual(api.whoami()["api_key_id"], "k")
        api.generate_intent({"type": "agent_create"}, idempotency_key="idem-12345678")
        api.transfer(
            "a" * 64,
            asset="nep141:usdc-base",
            amount="500",
            recipient="b" * 64,
            grant_token=GRANT_TOKEN,
            idempotency_key="idem-transfer-1",
            reference="ref-1",
        )
        api.create_deposit("a" * 64, "nep141:usdc-base", amount="500", idempotency_key="idem-deposit-1")
        for req in seen:
            self.assertEqual(req.headers["x-api-key"], API_KEY)
        self.assertEqual(seen[1].headers["idempotency-key"], "idem-12345678")
        self.assertIn("application/json", seen[1].headers["content-type"])
        transfer_req = seen[2]
        self.assertEqual(transfer_req.headers["x-grant-token"], GRANT_TOKEN)
        self.assertEqual(transfer_req.headers["idempotency-key"], "idem-transfer-1")
        body = json.loads(transfer_req.content)
        self.assertEqual(body["amount"], "500")
        self.assertTrue(body["confidential"])
        self.assertEqual(body["reference"], "ref-1")
        deposit_body = json.loads(seen[3].content)
        self.assertEqual(deposit_body["origin_asset"], "nep141:usdc-base")
        self.assertEqual(deposit_body["amount"], "500")
        self.assertTrue(deposit_body["confidential"])

    def test_json_api_error_parsing_and_redaction(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                403,
                json={
                    "errors": [
                        {
                            "status": "403",
                            "code": "policy_destination_denied",
                            "title": "Denied",
                            "detail": "not allowed",
                            "layer": "policy",
                            "meta": {"retryable": False},
                        }
                    ],
                    "meta": {"request_id": "req-123"},
                },
            )

        api = self._client(handler)
        with self.assertRaises(AgentApiError) as ctx:
            api.transfer(
                "a" * 64,
                asset="asset",
                amount="10",
                recipient="b" * 64,
                grant_token=GRANT_TOKEN,
                idempotency_key="idem-transfer-1",
            )
        err = ctx.exception
        self.assertEqual(err.status_code, 403)
        self.assertEqual(err.code, "policy_destination_denied")
        self.assertEqual(err.layer, "policy")
        self.assertIs(err.retryable, False)
        self.assertEqual(err.request_id, "req-123")
        self.assertNotIn(API_KEY, str(err))
        self.assertNotIn(GRANT_TOKEN, str(err))
        self.assertNotIn(API_KEY, api.redact(f"key={API_KEY}"))
        self.assertNotIn(GRANT_TOKEN, api.redact(f"grant={GRANT_TOKEN}"))

    def test_input_validation(self):
        api = AgentApiClient(API_KEY, "https://api.test", transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
        for bad in ("0", "01", "-5", "1.5", "abc", ""):
            with self.assertRaises(ValueError):
                api.transfer(
                    "a" * 64,
                    asset="a",
                    amount=bad,
                    recipient="b" * 64,
                    grant_token="t",
                    idempotency_key="idem-12345678",
                )
        with self.assertRaises(ValueError):
            api.transfer(
                "a" * 64,
                asset="a",
                amount="10",
                recipient="Not A Valid Account!",
                grant_token="t",
                idempotency_key="idem-12345678",
            )
        with self.assertRaises(ValueError):
            api.transfer(
                "a" * 64,
                asset="a",
                amount="10",
                recipient="b" * 64,
                grant_token="",
                idempotency_key="idem-12345678",
            )
        with self.assertRaises(ValueError):
            api.get_status("op_x", wait_ms=100) if False else api.generate_intent({}, idempotency_key="short")

    def test_wait_for_status_polls_uncertain_same_correlation(self):
        responses = iter(["PROCESSING", "UNCERTAIN", "SUCCESS"])
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(parse_qs(urlparse(str(request.url)).query)["correlation_id"][0])
            return httpx.Response(200, json={"correlation_id": "op_1", "status": next(responses)})

        api = self._client(handler)
        sleeps = []
        clock_value = {"t": 0.0}

        def fake_clock():
            return clock_value["t"]

        def fake_sleep(seconds):
            sleeps.append(seconds)
            clock_value["t"] += seconds

        status = api.wait_for_status(
            "op_1", sleep=fake_sleep, clock=fake_clock, timeout_s=10
        )
        self.assertEqual(status["status"], "SUCCESS")
        self.assertEqual(calls, ["op_1", "op_1", "op_1"])
        self.assertEqual(len(sleeps), 2)

    def test_wait_for_status_timeout(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"correlation_id": "op_1", "status": "PROCESSING"})

        api = self._client(handler)
        t = {"now": 0.0}

        def fake_sleep(s):
            t["now"] += s

        with self.assertRaises(AgentApiError) as ctx:
            api.wait_for_status("op_1", sleep=fake_sleep, clock=lambda: t["now"], timeout_s=5)
        self.assertEqual(ctx.exception.code, "poll_timeout")

    def test_grant_credential_and_idempotency_key(self):
        cred = near_client.generate_grant_credential()
        self.assertTrue(cred["token"].startswith("ngt_"))
        self.assertEqual(
            cred["commitment"], hashlib.sha256(cred["token"].encode()).hexdigest()
        )
        self.assertRegex(near_client.generate_idempotency_key(), near_client.IDEMPOTENCY_RE)


class TestStateAndPolicies(unittest.TestCase):
    def test_state_path_guard(self):
        with self.assertRaises(near_state.StatePathError):
            near_state.Phase2State(ROOT / "app" / "state.json")
        with tempfile.TemporaryDirectory() as tmp:
            store = near_state.Phase2State(Path(tmp) / "state.json")
            store.save(near_state.empty_state())
            mode = stat.S_IMODE(os.stat(store.path).st_mode)
            self.assertEqual(mode, 0o600)

    def test_state_idempotency_persisted_and_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = near_state.Phase2State(Path(tmp) / "state.json")
            key1 = store.idempotency_key("deposit")
            key2 = store.idempotency_key("deposit")
            self.assertEqual(key1, key2)
            data = store.load()
            data["grants"]["agent"] = {"token": "ngt_secret", "grant_id": "g"}
            store.save(data)
            self.assertEqual(store.load()["grants"]["agent"]["token"], "ngt_secret")
            redacted = store.redacted()
            self.assertEqual(redacted["grants"]["agent"]["token"], "[REDACTED]")
            self.assertNotIn("ngt_secret", json.dumps(redacted))

    def test_policy_builders(self):
        p = policies.recipient_agent_policy("asset-x", "500")
        self.assertEqual(p["destinations"], {"mode": "only", "list": []})
        self.assertTrue(p["confidential"])
        self.assertEqual(p["limits"]["per_transaction"]["asset-x"], "500")
        t = policies.transfer_agent_policy("asset-x", "500", "b" * 64)
        self.assertEqual(
            t["destinations"]["list"],
            [{"action": "transfer", "address": "b" * 64, "confidential": True}],
        )
        self.assertEqual(t["assets"], ["asset-x"])
        self.assertEqual(t["actions"], ["transfer"])

    def test_cap_guard(self):
        policies.assert_within_cap("500", 500, required=True)
        with self.assertRaises(ValueError):
            policies.assert_within_cap("501", 500, required=True)
        with self.assertRaises(ValueError):
            policies.assert_within_cap("500", None, required=True)
        policies.assert_within_cap("500", None, required=False)
        with self.assertRaises(ValueError):
            policies.parse_max_atomic("0")


class TestFlowStages(unittest.TestCase):
    def _env(self, tmp: str):
        return mock.patch.dict(
            os.environ,
            {
                "NEAR_OWNER_ACCOUNT_ID": "owner.testnet",
                "NEAR_PHASE2_MAX_ATOMIC": "1000",
                "NEAR_OWNER_KEY_PATH": str(Path(tmp) / "owner.key"),
            },
            clear=False,
        )

    def _flow(self, tmp: str, state: dict, *, live=True, confirm=True, signer=None):
        handler = _mock_api(state)
        client = AgentApiClient(API_KEY, "https://api.test", transport=httpx.MockTransport(handler))

        def fake_signer(generated):
            state["signed"].append(generated["intent"]["standard"])
            intent = generated["intent"]
            return {
                **intent,
                "public_key": "ed25519:test",
                "signature": "test-signature",
            }

        return near_flow.Phase2Flow(
            state_path=Path(tmp) / "state.json",
            client=client,
            live=live,
            confirm_spend=confirm,
            signer=signer or fake_signer,
            sleep=lambda _s: None,
        )

    def test_full_mocked_live_flow(self):
        with tempfile.TemporaryDirectory() as tmp, self._env(tmp):
            state = {"requests": [], "generated": {}, "submitted": [], "signed": [], "balances": {}}
            flow = self._flow(tmp, state)

            # plan works offline
            plan = flow.plan()
            self.assertEqual(plan["mode"], "offline-plan")
            self.assertFalse(plan["asset_selected"])

            pre = flow.preflight(symbol="USDC", blockchain="base")
            self.assertEqual(pre["selected_asset"]["asset_id"], "nep141:usdc-base")
            self.assertEqual(pre["network"], "mainnet")
            state["asset_id"] = "nep141:usdc-base"

            recipient = flow.create_recipient()
            self.assertEqual(recipient["agent_id"], RECIPIENT_AGENT_ID)
            self.assertEqual(recipient["wallet_account_id"], RECIPIENT_WALLET)

            # second generate-intent response is the funded agent
            state["last_agent_id"] = None
            # make get_status return recipient id only for the first create; use generated name map:
            # our mock uses last_agent_id when set; set after generate? simplify by patching mock state
            state["last_agent_id"] = FUNDED_AGENT_ID
            funded = flow.create_agent()
            self.assertEqual(funded["agent_id"], FUNDED_AGENT_ID)
            self.assertEqual(funded["wallet_account_id"], FUNDED_WALLET)
            self.assertEqual(funded["policy_status"], "APPLIED")

            grant = flow.issue_grant()
            self.assertEqual(grant["grant_id"], GRANT_ID)
            self.assertTrue(grant["token_stored_locally"])
            self.assertNotIn("ngt_", json.dumps(grant))
            stored = flow.store.load()
            self.assertTrue(stored["grants"]["agent"]["token"].startswith("ngt_"))

            dep = flow.deposit(amount="500")
            self.assertEqual(dep["deposit_address"], "0xDepositAddressTest")
            self.assertEqual(state["deposit_body"]["amount"], "500")
            state["balances"][FUNDED_AGENT_ID] = "500"
            settled = flow.wait_deposit(timeout_s=10)
            self.assertEqual(settled["status"], "SUCCESS")
            self.assertEqual(settled["agent_balance_raw"], "500")

            state["balances"][RECIPIENT_AGENT_ID] = "500"
            state["transfer_amount"] = "500"
            result = flow.transfer(amount="500")
            self.assertEqual(result["status"], "SUCCESS")
            self.assertEqual(result["recipient"], RECIPIENT_WALLET)
            self.assertTrue(result["receipt_received"])
            transfer_req = state["transfer_headers"]
            self.assertEqual(transfer_req["x-grant-token"], stored["grants"]["agent"]["token"])
            self.assertTrue(transfer_req["idempotency-key"])

            evidence = flow.evidence()
            dump = json.dumps(evidence)
            self.assertNotIn(stored["grants"]["agent"]["token"], dump)
            self.assertNotIn(API_KEY, dump)
            self.assertEqual(evidence["transfer"]["status"], "SUCCESS")
            self.assertEqual(evidence["transfer"]["receipt"]["status"], "PROVEN")
            self.assertNotIn("payer", dump.lower())
            self.assertEqual(evidence["transfer"]["recipient_balance_raw"], "500")

            # stored state has no key material and is mode 600
            self.assertEqual(stat.S_IMODE(os.stat(flow.store.path).st_mode), 0o600)
            self.assertEqual(state["signed"], ["nep413", "nep413", "nep413"])

    def test_guards_refuse_without_flags_cap_or_before_network(self):
        with tempfile.TemporaryDirectory() as tmp, self._env(tmp):
            state = {"requests": [], "generated": {}, "submitted": [], "signed": []}
            flow = self._flow(tmp, state, live=False)
            with self.assertRaises(near_flow.GuardError):
                flow.preflight()
            with self.assertRaises(near_flow.GuardError):
                flow.create_recipient()
            self.assertEqual(state["requests"], [])

            flow = self._flow(tmp, state, live=True, confirm=False)
            with self.assertRaises(near_flow.GuardError):
                flow.create_recipient()
            with self.assertRaises(near_flow.GuardError):
                flow.deposit(amount="500")
            self.assertEqual(state["requests"], [])

            flow = self._flow(tmp, state, live=True, confirm=True)
            flow.store.save(
                {
                    **near_state.empty_state(),
                    "asset": {"asset_id": "nep141:usdc-base"},
                    "agents": {
                        "recipient": {"agent_id": RECIPIENT_AGENT_ID, "wallet_account_id": RECIPIENT_WALLET},
                        "agent": {"agent_id": FUNDED_AGENT_ID, "wallet_account_id": FUNDED_WALLET},
                    },
                    "grants": {"agent": {"token": GRANT_TOKEN, "grant_id": GRANT_ID}},
                }
            )
            with self.assertRaises(ValueError):
                flow.deposit(amount="1001")  # above cap, refused before HTTP
            with self.assertRaises(ValueError):
                flow.transfer(amount="1001")
            self.assertEqual(state["requests"], [])

            os.environ.pop("NEAR_PHASE2_MAX_ATOMIC")
            with self.assertRaises(near_flow.GuardError):
                flow.transfer(amount="500")
            self.assertEqual(state["requests"], [])

    def test_owner_key_path_must_be_outside_repo(self):
        with self.assertRaises(near_flow.GuardError):
            near_flow.validate_owner_key_path(str(ROOT / "keys" / "owner.key"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "owner.key"
            self.assertEqual(near_flow.validate_owner_key_path(str(path)), path.resolve())

    def test_idempotency_key_reused_for_deposit_retry(self):
        with tempfile.TemporaryDirectory() as tmp, self._env(tmp):
            state = {"requests": [], "generated": {}, "submitted": [], "signed": []}
            flow = self._flow(tmp, state)
            flow.preflight(symbol="USDC")
            flow.store.save(
                {
                    **flow.store.load(),
                    "agents": {"agent": {"agent_id": FUNDED_AGENT_ID, "wallet_account_id": FUNDED_WALLET}},
                }
            )
            state["asset_id"] = "nep141:usdc-base"
            flow.deposit(amount="500")
            flow.deposit(amount="500")
            dep_reqs = [r for r in state["requests"] if r["path"].endswith("/deposit")]
            self.assertEqual(len(dep_reqs), 2)
            self.assertEqual(
                dep_reqs[0]["headers"]["idempotency-key"],
                dep_reqs[1]["headers"]["idempotency-key"],
            )

    def test_cli_default_is_offline_no_network(self):
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = near_flow.main(["--state", str(Path(tmp) / "state.json"), "plan"])
            self.assertEqual(rc, 0)
            self.assertIn("offline-plan", buf.getvalue())
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = near_flow.main(["--state", str(Path(tmp) / "state.json"), "create-recipient"])
            self.assertEqual(rc, 2)
            self.assertIn("--live", err.getvalue())


class TestNodeSigner(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_node_signer_tests_pass(self):
        proc = subprocess.run(
            ["node", "test_sign_intent.mjs"],
            cwd=str(ROOT / "scripts" / "near_phase2"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode())


if __name__ == "__main__":
    unittest.main()
