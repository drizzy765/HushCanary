# Phase 2 Runbook — tiny real NEAR confidential transfer (Gate 2)

Status: **Gate 2 PASSED on 26 Dec 2026.** Phase A (offline tooling + tests) was
built and verified 23 Dec 2026; the live stages were then run on NEAR mainnet
with real funds and a real $1.00 USDC confidential transfer settled. The
sanitized record is [`docs/evidence/phase2/summary.json`](evidence/phase2/summary.json),
served read-only at `GET /api/receipts/mainnet-proof` and shown on `/receipts`, where
the one-click **Verify Receipt Proof** panel recomputes SHA-256 over the committed
terms and checks it against audit leaf `#22216` and the recorded `evidenceHash`.
The NEAR Agent API is an experimental, mainnet-only beta (you can lose assets).
`app/payouts/near.py` is implemented and tested against mocked HTTP only, off by
default (`PAYOUT_RAIL=near`, owner approval per payout, 1 USDC hard cap, total
budget; refused when `APP_ENV=demo`); local judge payouts remain the labelled
MOCK rail.

Gate 2 passes only when we have: one recorded real confidential transfer, its
receipt, the amount — plus a yes/no on "can a new finder be paid privately" and on
whether the on-chain policy is plaintext. The recorded run met the first three;
the checklist below states the exact scope of the finder-payout answer and marks
what was not tested.

## Recorded Gate 2 result — 26 Dec 2026

| Field | Value |
|---|---|
| Deposit tx | `HunL1GXtWDCGntpCwhn9DJZLwNcZDGNqrGtYcktGHR5r` |
| Asset / amount | Native USDC on NEAR (`nep141:17208628f84f5d6ad33f0da3bbbeb27ffcb398eac501a31bd6ad2011e36133a1`), `1,000,000` atomic (6 decimals, 1.00 USDC); asset price recorded 0.999805, receipt `usd_value` `0.999627` |
| Agent A (sender) | `aa5847ca9a9d361745ebd9cd95e894d3e0e791b5fba4feb1f913f85612e424f3`; wallet account `04f205c91a5367c2ee7dc1863d2329a4ff9a05aab8ac25c08018b7c7987a9933` |
| Agent B (recipient) | `3e48309d642832c88a39df3f69294c8ce7c8dc6456537e1ef6977e8e1c55c1c2`; wallet account `7d610fe310dc1d833b7ae88264c410ccfdc9ad981b5957cecf007cebb2a94a1a` |
| Deposit | `op_1-O14NBfL9OFJEBnHtvIsH6RLqywU03R9pFEs8gyUhw`, status `SUCCESS`, amount/min `1,000,000`, agent balance after deposit `1,000,000` |
| Transfer | `op_9-pQROl03EWG00O2dirTFTQQfGjZRvA92UnX2MM-7YY`, status `SUCCESS`, amount `1,000,000`, recipient B wallet, recipient balance after `1,000,000` |
| Receipt | `PROVEN`, type `transfer`, `confidential: true`, settled `2026-12-26T19:18:09.020Z`, `intent_hash` `9ifv3fadyGnNCrUZLTGSQ9wAJB8SDoCr7pdjJhJjYh5d` |
| Audit receipt | leaf `#22216` on `api.agentsonintents.com/log`, evidenceHash `6e54e5ef7750fe33091ee8ca9af25a9f5828e21d5a69ee53906bafc1e69947f5`, version 1 |
| Payer-less check | Zero payer wallet, zero owner account, zero keys in `details` or `terms`; the receipt names only the recipient wallet and grant/reference metadata |

The receipt is payer-less: the saved `details` and `terms` contain no payer
wallet, no owner account, and no key material. The full sanitized summary is
`docs/evidence/phase2/summary.json` (grant token and key material never enter
evidence).

## Safety rules

- Run offline commands and tests first. Live API calls need `--live`; owner intents
  and spend actions (create agents, issue grant, create deposit address, transfer)
  also need `--confirm-spend` and `NEAR_PHASE2_MAX_ATOMIC` (hard cap, atomic units).
- The script never moves funds from any wallet. It prints a deposit address; the
  owner sends the tiny amount manually from their wallet.
- `NEAR_OWNER_KEY_PATH` must point **outside** the repository. Never commit key
  files, `.env`, `scripts/near_phase2/node_modules/`, or `data/local/phase2/state.json`
  (mode 600, git-ignored). Evidence written by `evidence` has no keys/tokens.
- If a call returns `UNCERTAIN`, keep polling the same `correlation_id`; never
  resubmit with a new idempotency key. Idempotency keys are persisted in state.
- Stop on: `owner_key_not_full_access`, `signer_mismatch`,
  `policy_delegate_owner_mismatch`, `policy_not_ready`, `policy_destination_denied`,
  `insufficient_balance`, `amount_too_low`, or if deposit `min_amount` exceeds the cap.

## Prerequisites

| Item | Notes |
|---|---|
| `NEAR_INTENTS_AGENT_API_KEY` | Partner key (server-side only; already validated with `/v1/whoami` on 22 Dec) |
| `NEAR_INTENTS_AGENT_API_URL` | `https://api.agentsonintents.com` |
| `NEAR_OWNER_ACCOUNT_ID` | Owner's own NEAR account id |
| `NEAR_OWNER_KEY_PATH` | Path (outside repo) to a live full-access `ed25519:...` secret key file for that account |
| `NEAR_RPC_URL` | Optional; default `https://rpc.mainnet.near.org` (read-only nonce lookup for NEP-366) |
| `NEAR_PHASE2_MAX_ATOMIC` | Hard cap per transaction in atomic units (also the agent policy `per_transaction` cap) |
| `NEAR_PHASE2_STATE_DIR` | Optional override for local state directory (default `data/local/phase2`) |
| Node.js ≥ 22.22.2 | For `sign_intent.mjs`; install deps with `cd scripts/near_phase2 && npm ci` |
| External wallet with a little asset | To send the tiny deposit when `deposit` prints the address |

## Offline verification (no network, no money)

```bash
python3 -m unittest discover -s tests -v          # includes tests/test_near_phase2.py
(cd scripts/near_phase2 && npm ci && npm test)    # offline signer tests (throwaway key)
python3 scripts/near_phase2/flow.py plan          # offline validation/policy preview
```

## Live stages (run in order; each prints JSON)

Use the same `--state` path across steps (default `data/local/phase2/state.json`).

1. **Preflight + choose asset.** Pick an asset you can fund cheaply; check `/v1/tokens`
   and the deposit route's `min_amount`.
   ```bash
   python3 scripts/near_phase2/flow.py --live preflight --symbol USDC --blockchain base
   ```
   (Or `--asset-id <id>`; narrow with `--blockchain` if multiple match.)
2. **Create recipient agent B** (no grant; destination allowlist empty):
   ```bash
   python3 scripts/near_phase2/flow.py --live --confirm-spend create-recipient
   ```
3. **Create funded agent A** (policy: transfer only, one asset, per-tx cap = `NEAR_PHASE2_MAX_ATOMIC`,
   destination = B's wallet account, `confidential: true`; verifies policy `APPLIED` +
   `provider_policy_synced`):
   ```bash
   python3 scripts/near_phase2/flow.py --live --confirm-spend create-agent
   ```
4. **Issue grant for A** (token generated locally, only its SHA-256 commitment signed;
   token stored in local mode-600 state, never printed):
   ```bash
   python3 scripts/near_phase2/flow.py --live --confirm-spend issue-grant
   ```
5. **Create deposit address** for an exact tiny amount ≤ cap:
   ```bash
   python3 scripts/near_phase2/flow.py --live --confirm-spend deposit --amount <atomic>
   ```
   Send the printed amount to `deposit_address` (include `memo` when present) before
   `expires_at`. Then wait for settlement:
   ```bash
   python3 scripts/near_phase2/flow.py --live wait-deposit
   ```
6. **Confidential transfer A → B wallet**, poll to `SUCCESS`, fetch receipt, check B's balance:
   ```bash
   python3 scripts/near_phase2/flow.py --live --confirm-spend transfer --amount <atomic>
   ```
7. **Fetch receipt again / write sanitized evidence**:
   ```bash
   python3 scripts/near_phase2/flow.py --live receipt
   python3 scripts/near_phase2/flow.py evidence --out docs/evidence/phase2/summary.json
   ```

## Evidence checklist (filled after the 26 Dec 2026 live run)

- [x] Asset and amount: native USDC on NEAR, `1,000,000` atomic = `1.00` USDC (6 decimals); recorded 26 Dec 2026 (asset price `0.999805`, receipt `usd_value` `0.999627`)
- [x] Agent A / B ids and wallet account ids (public): see recorded result table above
- [x] Deposit `correlation_id` (`op_1-O14NBfL9OFJEBnHtvIsH6RLqywU03R9pFEs8gyUhw`), settled status `SUCCESS`, tx `HunL1GXtWDCGntpCwhn9DJZLwNcZDGNqrGtYcktGHR5r`; deposit address is intentionally not included in the sanitized summary (local mode-600 state only)
- [x] Transfer `correlation_id` (`op_9-pQROl03EWG00O2dirTFTQQfGjZRvA92UnX2MM-7YY`), amount `1,000,000`, recipient `7d610fe3…a1a`, status `SUCCESS`
- [x] Receipt JSON is payer-less: no payer/owner/key fields in `details` or `terms`; status `PROVEN`; `intent_hash` `9ifv3fadyGnNCrUZLTGSQ9wAJB8SDoCr7pdjJhJjYh5d`; audit receipt leaf `#22216` on `api.agentsonintents.com/log` with evidenceHash `6e54e5ef7750fe33091ee8ca9af25a9f5828e21d5a69ee53906bafc1e69947f5`; deposit tx hash `HunL1GXtWDCGntpCwhn9DJZLwNcZDGNqrGtYcktGHR5r`; no separate transfer tx hash is present in the sanitized summary
- [x] B balance after: `recipient_balance_raw` `1,000,000` (`1.00` USDC); A balance after deposit: `agent_balance_raw` `1,000,000`; pre-transfer B balance was not recorded in the sanitized summary (not claimed)
- [ ] On-chain policy record: plaintext or commitment? **Not verified in this run** — policy hashes were generated during agent creation in local state, but the on-chain plaintext-vs-commitment check was not performed
- [x] Finder payout path: **YES for fresh NEAR Intents wallet-to-wallet confidential payout** — Agent A's policy paid Agent B's NEAR Intents wallet confidentially on mainnet (`$1.00` USDC, `PROVEN`). **NOT TESTED: arbitrary external EOA payout without Intents onboarding** (a human finder with only a NEAR/EVM wallet) — remains TBD/out of scope for this run
- [x] No secrets in `git status`, state file, or evidence; grant token only in local mode-600 state; evidence contains no keys/tokens
