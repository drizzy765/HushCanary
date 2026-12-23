# Phase 2 Runbook — tiny real NEAR confidential transfer (Gate 2)

Status: Phase A (offline tooling + tests) built and verified 23 Dec 2026. The live
steps below have **not** been run yet; no real money has moved. **Gate 2 is deferred
as of 23 Dec 2026 by owner decision; do not run live steps or touch key files until
resumed.** The NEAR Agent API is an experimental, mainnet-only beta (you can lose
assets). `app/payouts/near.py` conforms to the payout interface but stays
unconfigured until the live rail is implemented.

Gate 2 passes only when we have: one recorded real confidential transfer, its
receipt, the amount — plus a yes/no on "can a new finder be paid privately" and on
whether the on-chain policy is plaintext.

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

## Evidence checklist (fill after the live run)

- [ ] Asset and amount (atomic + human units, route/price date)
- [ ] Agent A / B ids and wallet account ids (public)
- [ ] Deposit `correlation_id`, deposit address, settled status
- [ ] Transfer `correlation_id`, amount, recipient, status `SUCCESS`
- [ ] Receipt JSON (payer-less; no agent/account/key fields), transaction hash if present
- [ ] B balance before/after
- [ ] On-chain policy record: plaintext or commitment? (method + evidence)
- [ ] Finder payout path: yes/no with exact scope (fresh NEAR Intents wallet proven;
      human finder with only a NEAR/EVM wallet — TBD if not tested)
- [ ] No secrets in `git status`, state file, or evidence; grant token only in local state
