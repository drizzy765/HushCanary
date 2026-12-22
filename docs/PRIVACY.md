# Privacy — what hides, what stays public, what we can see

Date: 22 Dec 2026. Scope: full product, real NEAR Confidential Intents payouts in scope. The skeleton moves no money. NEAR statements come from the docs read 22 Dec 2026 (`RESEARCH.md` §2).

## 1. What the product does with data (design)

| Data | Who can see it | Notes |
|---|---|---|
| Account identity (owner, finder) | the platform; the pseudonymous handle is what other users see | sign-in (decided 22 Dec 2026): GitHub OAuth (GitHub user id, login, verified email) or email magic link (email address) |
| Bounty (target, scope, reward) | owner and the platform; whether bounties are listed publicly is TBD | a public bounty hints the target may be exploitable |
| Attack submission (scenario text, entry point, claimed success) | the **finder** and the **platform**; the owner sees the verdict, run logs (all or part — TBD) | stored encrypted at rest: TBD (`PRD.md` Q4) |
| Run logs (tool calls, outputs) | the platform; the owner (to understand the fix, or after payout — TBD); the finder | contain the attack, so they are as sensitive as the submission |
| Verdict, duplicate decision | the parties to the bounty; public summary (optional) | code output |
| Payout, receipt | the finder gets the receipt; the platform stores it | the receipt names no payer |
| Audit log | platform (and an export) | hash-chained; contains references, not scenario text (design intent, TBD) |

**Who we are, honestly:** the runner operator is a trusted party. Users have to trust us to run the attack fairly, not to leak the report, and not to use the exploit elsewhere. `THREAT_MODEL.md` T6 lists what we do to make that trust checkable (open harness, stored logs, re-run the same pinned version, hash-chained audit log) — and that independent verification is TBD.

## 2. What NEAR hides and what stays public (the payout rail)

| Item | Hidden / public | Basis |
|---|---|---|
| Agent's confidential balance | hidden | NEAR Confidential Intents: balances on FAR, a permissioned private chain with its own private relay (market-maker docs) |
| Internal confidential transfers and swaps between NEAR Intents accounts | hidden | same |
| Who paid (payer identity, owner, agent account) | hidden from the public; a receipt "names no agent, account or key" and omits tenant, wallet id, grant, fees | Receipts doc |
| The `note` field on an execution | never sent to the provider or on chain, never in a receipt | Receipts doc |
| Amount, asset, recipient, `reference` | **in the receipt handed to the payee** (terms of a transfer) | Receipts doc |
| Deposit on the origin chain (funding the bounty) | **public**, with amount and time | Confidential Swaps doc; privacy notice |
| Withdrawal to a public chain (if the finder cashes out) | **public**; docs warn deposits and withdrawals "usually happen close in time and carry similar value, so an observer can often pair them" | Confidential Swaps doc (ToS 7.1) |
| The Agent API transparency log | public tiles and checkpoints (tree size 18,119 on 22 Dec 2026); receipts are leaves | Transparency Proofs doc; live checkpoint read |
| Agent policy written on-chain (actions, assets, limits) | **likely public — to verify**: docs say rule changes are written "to the agent wallet's own rules on-chain" but not whether the record is plaintext or a hash | Policies & Limits doc |
| Quote path to 1Click (pricing of a swap) | reaches the service, not the private FAR relay — what it sees per tier (`basic` / `advanced`) **to verify** | Confidential Swaps doc |
| Trust assumptions | attested Intel TDX VM run by the operator; "source isn't public yet, so you can check which images run, not rebuild them"; a front host sees caller IP and traffic size/timing | TEE & Attestation doc |

**We do not claim that nothing is publicly visible.** Deposits and withdrawals are visible. What confidentiality buys is: the payout does not name the payer and does not appear on the public chain as a bounty settlement.

## 3. What we can see

The platform sees, for every bounty: the owner and finder accounts, the bounty text and reward, the submission and its scenario text, the target version and every run log, the verdict, the duplicate decision, the payout it made and its receipt, and who funded the bounty and when. It holds the NEAR partner API key server-side. We do **not** see the finder's legal identity unless they give it; we do not ask for identity documents and make no promise about ID checks elsewhere.

## 4. Open questions (verify before claiming anything)

1. Is the on-chain agent policy record plaintext or a commitment? Read the wallet provider's state after `agent_create`.
2. Can a finder with only a NEAR wallet or an EVM address be paid privately at all? A confidential transfer's recipient is a NEAR Intents account; a withdrawal to a public chain is visible.
3. What does the 1Click quote path expose to the service in `basic` vs `advanced`?
4. What is actually readable in the public transparency log tiles: hashes only, or receipt terms without the opening?
5. Can a deposit be linked to a finder's withdrawal in practice (the docs say it often can)?
6. Submission and run-log encryption at rest; retention period; what the owner may see and when — TBD.
