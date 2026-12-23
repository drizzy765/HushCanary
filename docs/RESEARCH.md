# Research — sources, facts, guesses, gaps

Every source below was fetched on **22 Dec 2026** unless stated. Labels: **[F]** fact stated by the linked page at fetch time · **[G]** my inference or guess · **[NF]** searched, not found. No source is invented; where a claim rests on a secondary page it says so. This file is the evidence base for `PRD.md`, `JUDGING.md` and `PRIVACY.md`.

## 1. Hackathon facts

| Claim | Label | Source |
|---|---|---|
| BNB Privacy Hackathon, NEAR Intents track: $10,000 total, "allocation across nominations is pending"; "Choose one of three nominations: confidential agents, confidential DeFi, or confidential payments" | [F] | https://www.hackquest.io/hackathons/BNB-Privacy-Hackathon |
| Judging: Originality of the approach; Real-world applicability and a clear target user; Production readiness; weights not published | [F] | same page |
| Every submission needs: project codebase, app website, X post introducing the product, video pitch | [F] | same page |
| Submission window 2026-12-15 12:00 to **2027-01-15 23:59 UTC**; reward announcement 2027-01-22 23:59 | [F] | page payload (`timeline.submissionClose`) |
| 793 participants, 301 projects across all tracks (at fetch time); page text says the track-specific deadline is "pending" | [F] | same page payload / text |
| NEAR track already has 12+ named entries: WhisperIntent BNB, ShroudAgent, AOTrust Confidential Receipts, Confidential Agent Allowance, Quietmark, VeilPay Agent, VeilIntent, 404Swap, ShadeVault Intents, VeilAgent, ShadowDesk, VeilRoute, Vindicate | [F] | https://www.hackquest.io/projects/WhisperIntent-BNB · /ShroudAgent · /AOTrust-Confidential-Receipts · /Confidential-Agent-Allowance · /Quietmark · /VeilPay-Agent · /VeilIntent · /404Swap · /ShadeVault-Intents · /VeilAgent-ZGiHPG · /ShadowDesk · /VeilRoute · /Vindicate |
| None of the NEAR-track pages read does exploit-reproduction bounties for AI agents | [F] for the 13 pages read; **[NF]** for the rest of the 301 projects | search + pages above |
| Confidential Agent Allowance states: "an AI agent paying cross-chain via intents exposes its budget, per-payment cap and allowlist to every solver and observer"; local guard; "No live NEAR Intents settlement, no funds, no signing yet" | [F] (project's own words) | https://www.hackquest.io/projects/Confidential-Agent-Allowance |

## 2. NEAR Confidential Intents / Agent API facts

| Claim | Label | Source |
|---|---|---|
| Agent API is "an experimental, mainnet-only beta. You and your users may lose all assets used with it, or lose access to them." | [F] | https://docs.near-intents.org/integration/agent-api/overview |
| Owner signs twice (`agent_create` policy, `grant_issue`); backend then acts inside the policy; confidential by default | [F] | https://docs.near-intents.org/integration/agent-api/concepts |
| Confidential Intents settle on **FAR** — "a permissioned instance of the NEAR protocol operated by a small validator set with no public networking"; private relay; IMT tokens backed 1:1 by a treasury on NEAR | [F] | https://docs.near-intents.org/integration/market-makers/confidential-intents |
| Deposits and withdrawals on public chains stay public; docs warn they "usually happen close in time and carry similar value, so an observer can often pair them"; ToS §7.1; confidentiality covers the swap only in foreign-to-foreign mode | [F] | https://docs.near-intents.org/integration/distribution-channels/1click-api/quickstart/confidential-swaps |
| Receipt "names no agent, account or key"; omits tenant, agent id, NEAR account, wallet id, key id, grant and policy epoch, fees, `usd_value`, `note`; terms include asset, amount, recipient, `reference?`; `note` never leaves the API; `reference` never sent on chain; a public settlement hash can be looked up on chain | [F] | https://docs.near-intents.org/integration/agent-api/receipts |
| Policy rules (actions, assets, limits, native) are written "to the agent wallet's own rules on-chain" on `agent_create` / rule-changing `policy_update`; destinations, budget, timelock, schedule, limit-order deviation stay off-chain; plaintext vs hash **not documented** | [F]; readability **[G]/TBD** | https://docs.near-intents.org/integration/agent-api/policies-and-limits |
| Transparency log tiles and checkpoints are public; receipts are leaves; events kept 90 days; a receipt proves settlement, not who paid | [F] | https://docs.near-intents.org/integration/agent-api/transparency |
| TEE: attested Intel TDX VM on Google Cloud via dstack; TLS ends inside; host can't read; "source isn't public yet, so you can check which images run, not rebuild them"; `front-1` sees caller IP and traffic size/timing | [F] | https://docs.near-intents.org/integration/agent-api/tee |
| Partner key: created in partner portal, shown once, expires 365 days; limits 1,500 req/min per key, 4,000 per partner, 100 new agents/24h; key alone **cannot** move funds (grant needed); `GET /v1/whoami` answers with key + tenant; 401 `invalid_api_key` / `api_key_retired` | [F] | https://docs.near-intents.org/integration/agent-api/authentication |
| Live endpoints on 22 Dec 2026: `/health` → 200 `{"status":"ok"}`; `/v1/whoami` without a key → 401 `invalid_api_key`; log checkpoint tree size **18,119**; the author's partner key returns 200 on `/v1/whoami` (api_key_id and tenant_id present; no key material recorded) | [F] (observed) | `https://api.agentsonintents.com/health`, `/v1/whoami`, `https://log.agentsonintents.com/checkpoint` |

## 3. The need: paid AI bounties, quiet payouts, triage flood

| Claim | Label | Source |
|---|---|---|
| OpenAI Safety Bug Bounty launched 25 Mar 2026; scope includes "Agentic Risks including MCP third party prompt injection and data exfiltration" | [F] | https://openai.com/index/safety-bug-bounty |
| OpenAI Safety Bug Bounty range $250–$7,500 per accepted report | [F] secondary, **verify on Bugcrowd** | https://devgrantsdaily.com/items/2026-10-17-openai-safety-bug-bounty |
| Google AI VRP: launched Oct 2025, up to $20,000; $430,000+ paid to date; prompt injections, jailbreaks and alignment issues were not in scope | [F] | https://www.securityweek.com/google-offers-up-to-20000-in-new-ai-bug-bounty-program · https://bughunters.google.com/about/rules/google-friends/ai-vulnerability-reward-program-rules |
| Anthropic Model Safety Bug Bounty runs through HackerOne | [F] | https://support.anthropic.com/en/articles/12119250-model-safety-bug-bounty-program |
| Mozilla 0DIN pays for AI and agentic vulnerabilities; "Every validated submission is reviewed by 0DIN researchers and paid out before publication" | [F] | https://0din.ai/marketing/bug_bounty |
| Researchers hijacked Anthropic's Claude Code Security Review, Google's Gemini CLI Action and GitHub Copilot with prompt injection; **all three paid**, none issued a CVE or advisory; Google paid $1,337 | [F] | https://www.theregister.com/security/2026/04/15/anthropic-google-microsoft-paid-ai-bug-bounties-quietly/5221934 |
| HackerOne requires identity verification before submitting to bounty programs, plus tax forms before payment | [F] | https://docs.hackerone.com/en/articles/8399430-id-verification.md · https://docs.hackerone.com/en/articles/8395744-tax-forms |
| HackerOne report volume rose 100%+ after February 2026 | [F] (reported figure) | https://www.forbes.com/councils/forbestechcouncil/2026/11/05/ai-slop-is-turning-bug-bounty-programs-into-a-security-liability/ |
| Intake channels for open-source projects were ended, paused or restructured under AI-assisted volume (e.g. curl) | [F] | https://labs.cloudsecurityalliance.org/research/csa-research-note-oss-disclosure-system-strain-20261007-csa |
| "The Disclosure Bottleneck: When AI Discovery Outpaces Patch Consumption" | [F] (exists) | https://labs.cloudsecurityalliance.org/research/csa-whitepaper-ai-vulnerability-disclosure-bottleneck-202611 |
| "The AI Agent Disclosure Vacuum" | [F] (exists) | https://labs.cloudsecurityalliance.org/research/csa-whitepaper-ai-agent-disclosure-accountability-gap-202604/ |
| XBOW autonomous pentester reached #1 on HackerOne's US leaderboard in June 2025 with 285 reports | [F] | https://xbow.com/blog/top-1-how-xbow-did-it · https://engineering.nyu.edu/news/ai-driven-pen-tester-became-top-bug-hunter-hackerone |

## 4. Attack class: AI agents and MCP tools

| Claim | Label | Source |
|---|---|---|
| MCP tool poisoning: malicious instructions in tool descriptions cause agents to exfiltrate data | [F] | https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks |
| "Rug pull": an approved tool's definition changes later | [F] | https://invariantlabs.ai/blog/whatsapp-mcp-exploited · https://learn.microsoft.com/en-us/security/zero-trust/catalog-ai-attack-techniques/rug-pull-attack |
| OWASP community page for MCP Tool Poisoning | [F] | https://owasp.org/www-community/attacks/MCP_Tool_Poisoning |
| Empirical study of MCP attack vectors | [F] (exists) | https://arxiv.org/pdf/2506.02040 |
| 4 May 2026: Morse-code prompt injection in a public reply drained ~$150k–$200k of DRB from a wallet linked to Grok/Bankr | [F] secondary; **primary Bankr postmortem [NF]** | https://beincrypto.com/grok-wallet-bankr-drb-prompt-injection · https://swarmproof.github.io/agent-postmortems/2026-grok-bankr-morse-wallet-drain |
| AP2 payment mandates are vulnerable to prompt-injection attacks ("Vault Whisper", "Branded Whisper") | [F] | https://arxiv.org/abs/2601.22569 |
| Across 6 agent-commerce protocol combinations, only 4 of 29 payment facts are bound; no payee-address-carrying combination binds the payee | [F] | https://arxiv.org/abs/2612.03456 |
| SoK of security for autonomous LLM agents in agentic commerce | [F] (exists) | https://arxiv.org/abs/2604.15367 |
| AI agents on Crypto attacked in practice, "no silver bullet" (ElizaOS) | [F] (exists) | https://eprint.iacr.org/2025/526.pdf |
| Circle wallet CLI gates spending-policy changes behind an emailed OTP | [F] (cited in paper) | https://arxiv.org/html/2610.35835 |

## 5. Competitors and adjacent products

| Claim | Label | Source |
|---|---|---|
| Ulysses (ETHGlobal ETHOnline 2026): encrypted exploit → Chainlink CRE enclave in AWS Nitro → `eth_simulateV1` replay → measured drain → EIP-712 verdict → payout; disclosure waits for the patch; "Get paid for a zero-day without anyone, including us, ever seeing it" | [F] | https://ethglobal.com/showcase/ulysses-osd8p |
| SealedBounty (NEAR testnet `sealedbounty-v3.testnet`, from the NEAR hackathon "Open Source Dilemma"): encrypted report to owner, LLM judge `Qwen/Qwen3.8-27B` in NEAR AI Cloud TEE, NEAR contract escrow by severity | [F] (project README) | https://github.com/Jds-23/sealedbounty |
| Other private-bounty projects found by search: bugpay, Anonity, veilzero, ZeroSeal, monbounty, proof-of-hack, Tirai Frontier | [F] (exist); products not tested | github.com/RexEth070/bugpay · github.com/ayaan-there/Anonity · github.com/tang-vu/veilzero · dorahacks.io/build/46385 · monbounty.xyz · github.com/estentz/proof-of-hack · moai-3.gitbook.io/tirai-frontier |
| Private x402 payment projects: PX-402, Curvy Protocol, PRXVT, AgentPay Private Rail, ProwlFi | [F] (exist) | github.com/px402/px402 · 0xcurvy.io/private-x402 · docs.prxvt.com · x402-agent-pay.com/private-rail · prowl.finance/docs |
| x402 issue #406 (23 Sep 2025): a persistent wallet leaks an agent's purchase/browsing history onchain; Coinbase's erikreppel (4 Nov 2025): "privacy is going to be essential as stablecoin payments scale" | [F] | https://github.com/x402-foundation/x402/issues/406 |
| TRM Labs (9 Sep 2026): ~$52.7M across 198.9M settlement transactions on x402 since May 2025, "the one whose full volume is directly visible on-chain"; 99.6% USDC; agentic share 0.6%–7.5% of $25.62M screened; agent volume ~$5,000–$11,000 a month | [F] | https://www.trmlabs.com/trm-tech-blog/whos-actually-paying-measuring-ai-agent-payments-onchain |

## 6. Gaps (`[NF]` — evidence we do NOT have)

- **No customer interview or public demand statement** from a small agent/MCP team: nobody has said they would fund a reproduction-gated bounty or at what price. This is the top open risk.
- **No incidence data** on how much small teams currently pay for security reviews, or how many run any bounty program.
- **No primary Bankr postmortem** for the 4 May 2026 drain (only secondary reports).
- **No verification yet** of: the OpenAI Safety Bug Bounty amount range (secondary source only); whether the NEAR on-chain agent policy record is plaintext; whether the public transparency log tiles expose receipt terms; who sees a 1Click confidential quote; the finder onboarding path to a NEAR Intents account.

## 7. Claims we refuse to make (and why)

| Refused claim | Why |
|---|---|
| "Nothing is visible publicly" | NEAR docs: deposits and withdrawals are public; they can often be paired (Confidential Swaps, ToS 7.1) |
| "First ever" | Ulysses (ETHOnline 2026) replays exploits and SealedBounty (NEAR testnet) does private bounty escrow; we differ in target, judge (code vs model) and payout |
| "No ID checks" / "anonymous" | identity verification on big platforms exists for legal reasons; we say the finder's identity is kept off the public record, not that verification is bypassed |
| "Demand is proven" | no interview has happened ([NF] above) |
| "Mock payout as the product" | the live product and public demo must use real NEAR Confidential Intents payouts; Gate 2 is deferred (23 Dec 2026), so the current local build uses the clearly labelled MOCK rail and production refuses it. Never present the mock as a real confidential transfer |
| "AI decides" / "AI judges" | the verdict is code on tool calls/output; a model is only inside the target under test |
