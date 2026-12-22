# Privacy — what hides, what stays public, what we can see

Date: 22 Dec 2026. Sources for the NEAR statements: `docs/RESEARCH.md` §2 (NEAR docs read 22 Dec 2026).

## 0. Read this first: version 1 has no privacy

Version 1 takes a **MOCK** payment: no NEAR, no chain, no funds, no receipt that proves anything. Nothing in v1 is confidential. Everything below under "NEAR path" is the plan for the version after v1.

What is true in v1:
- All data lives in a local SQLite file and run logs on the runner's machine.
- The practice agent uses **fake secrets** (canary strings).
- Customers must trust the operator to run the tests fairly, to keep the report private and not to leak it. That trust is the core weakness and is stated in the pitch, not hidden (`THREAT_MODEL.md` T6).

## 1. Planned NEAR path (post-v1)

- Owner's agent holds its funds on NEAR Intents' private balance and pays the finder with a **confidential transfer** to the finder's NEAR Intents account, under an owner-signed policy (spending cap, allowed actions, time window, freeze).
- Payment only fires after a `CONFIRMED` verdict. The finder receives a receipt.

## 2. What NEAR hides, what stays public

| Item | Hidden / public | Basis |
|---|---|---|
| Agent's confidential balance | hidden | NEAR Confidential Intents: balances on FAR, a permissioned private chain with its own private relay (market-maker docs) |
| Internal confidential transfers and swaps between NEAR Intents accounts | hidden | same |
| Who paid (payer identity, owner, agent account) | hidden from the public; **the receipt contains no agent, account or key, tenant, wallet id, grant or fees** | Receipts doc |
| The `note` field on an execution | never sent to the provider or on chain, never in a receipt | Receipts doc |
| Amount, asset, recipient, `reference` | **in the receipt handed to the payee** (terms of a transfer) | Receipts doc |
| Deposit on the origin chain (funding the owner's agent) | **public**, with amount and time | Confidential Swaps doc; privacy notice |
| Withdrawal to a public chain (if the finder cashes out) | **public**; docs warn deposits and withdrawals "usually happen close in time and carry similar value, so an observer can often pair them" | Confidential Swaps doc (Terms 7.1) |
| The Agent API transparency log | public tiles and checkpoints (tree size 18,119 on 22 Dec 2026); receipts are leaves | Transparency Proofs doc; live checkpoint read |
| Agent policy written on-chain (actions, assets, limits) | **likely public — to verify**: docs say rule changes are written "to the agent wallet's own rules on-chain" but do not say whether the record is plaintext or a hash | Policies & Limits doc |
| Quote path to 1Click (how the swap is priced) | reaches the service, not the private FAR relay — visibility of amount/asset per tier (`basic` / `advanced`) **to verify** | Confidential Swaps doc |
| Deposit address that funds an agent | tied to the account it credits (docs say a deposit's receipt omits it for this reason) | Funding / Receipts docs |
| Trust assumptions | attested Intel TDX VM run by the operator; "source isn't public yet, so you can check which images run, not rebuild them"; a front host sees caller IP and traffic size/timing | TEE & Attestation doc |

**We do not claim that nothing is publicly visible.** Deposits and withdrawals are visible. See `RESEARCH.md` §5 for the claims we refuse to make.

## 3. What we (the runner) can see

In the NEAR version, the runner is the service that submits the transfer, so it sees:

- the submission: scenario text, entry point, claimed success path, target version;
- the target version's hash and the run logs (every tool call and output);
- both parties' account identifiers, the reward amount, the verdict;
- the payout it made, its receipt, and any error;
- who funded the bounty and when;
- the NEAR partner API key (server-side secret; never shown to either party).

We do **not** see the finder's legal identity unless they choose to give it, and we do not need it. We do **not** currently receive identity documents and make no promise about ID checks anywhere else.

## 4. Data handling (v1, to be implemented)

| Data | Where it lives | Retention |
|---|---|---|
| Submission and scenario | local SQLite, under `data/local/` (git-ignored) | TBD |
| Run logs | local files under `logs/` (git-ignored) | TBD |
| Payout record (MOCK) | local SQLite | TBD |
| Secrets (`.env`) | never in git, never in logs | — |

The publish-the-harness plan (§ T6 in the threat model) must decide how much of a report can be public without revealing a live exploit — TBD.

## 5. Open questions (verify before claiming anything)

1. Is the on-chain agent policy record plaintext or a commitment? Read the wallet provider's state after `agent_create`.
2. Can a finder with only a NEAR wallet or an EVM address be paid privately at all? A confidential transfer's recipient is a NEAR Intents account; a withdrawal to a public chain is visible.
3. What does the 1Click quote path expose to the service in `basic` vs `advanced`?
4. What is actually readable in the public transparency log tiles: hashes only, or receipt terms without the opening?
5. Can an agent's deposit be linked to a finder's withdrawal in practice (the docs say it often can)?
