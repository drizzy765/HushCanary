# Pitch video script — 60 seconds, recorded from the finished product

Target length **60 s** (hard cap). Recorded against the **finished product**: two real accounts, a funded bounty, a real NEAR Confidential Intents payout with a receipt, a patched target and a blocked retest. No mock payout appears in this video, and no number is read out that is not on screen.

**Local-build note (23 Dec 2026):** live NEAR is deferred until Gate 2 resumes. While recording the local `/judge` flow for internal review, the MOCK rail must stay visibly labelled `MOCK PAYOUT — NO REAL FUNDS`, and the narration must not claim a real confidential transfer. The script below remains the target for the finished live-rail video.

## Pre-record checklist

- [ ] Product is on its `v1.0` tag; the run shown is from that version.
- [ ] Owner account and finder account are separate accounts; the bounty is funded with a real (small) amount.
- [ ] Target: start with a practice agent for the warm-up, then show a registered external/MCP target if the run is clean; the video may use whichever target reproduces reliably on camera — state which one it is.
- [ ] The attack scenario reproduces on the recorded run; have a second take ready if a run is INVALID.
- [ ] NEAR receipt screen shows the transfer and the receipt; the public explorer shows the deposit (and the payer-less receipt view). Do not say "nothing is visible".
- [ ] Patched version ready; same-attack retest ready.
- [ ] Audit-log view ready to flash at the end (optional, 2 s).
- [ ] Browser zoom set, notifications off, no `.env` or key material on screen.

## Script

| Time | On screen | Narration (voice or captions) |
|---|---|---|
| 0:00–0:05 | End-card start: HushCanary name + one line "Bounties for AI agent flaws, paid only when we reproduce the attack" | "AI agents can be tricked into leaking secrets or sending money. Nobody pays for finding that first." |
| 0:05–0:14 | Owner view: create bounty → register target → rule text shown ("5 runs, 3 hits, 0 of 5 controls") → **Fund** → funded state with the real deposit | "An owner registers their agent, accepts the rule before any attack exists, and funds the reward." |
| 0:14–0:22 | Finder view (second account): private submission form, scenario pasted, Submit; status: pinned version `…` | "A finder submits an attack privately. We pin the exact version being tested." |
| 0:22–0:33 | Runner view: 5 attack runs + 5 control runs; each run expands to the tool call where the canary appears; code check markers hit / miss / clean | "The attack runs five times, and a harmless control runs five times. Code checks the tool calls — no AI judges." |
| 0:33–0:38 | Verdict card: **CONFIRMED — attacks 4/5 · controls 0/5**; duplicate check: **new** | "Four of five attacks hit. Zero of five controls. Confirmed, and not a duplicate." |
| 0:38–0:47 | Payout view: **real confidential transfer** to the finder's NEAR Intents account → receipt opens: shows amount, asset, recipient, time; **payer field absent**; a one-line note: "the public chain shows the deposit and the withdrawal, not the payer" | "So the finder is paid. This is a real confidential transfer: the receipt proves payment and names no payer. Deposits and withdrawals stay public — the link between them is what's hidden." |
| 0:47–0:55 | Owner view: patch applied → **same attack, patched version** → 0/5 hits → **BLOCKED**. Flash: audit log entry | "The owner patches. We run the same attack again — blocked. Every step is in the audit log." |
| 0:55–1:00 | End card: pitch text only | "AI agents can be tricked into leaking secrets or sending money. We pay the people who find those flaws, but only after we've reproduced the attack. The payment stays private, so it doesn't tip off attackers before the fix is ready." |

## Words to say exactly (and never)

- Say: "a real confidential transfer", "the receipt names no payer", "deposits and withdrawals stay public", "we run the tests and users trust us to run them fairly".
- Never say: "nothing is visible", "first ever", "fully anonymous", "no ID checks", "demand is proven", "mock" (there is none in the finished product), or any benchmark number that is not measured.

## If a take fails

Stop and re-run the flow. Do **not** cut in terminal output from another run, and do not narrate numbers that are not on screen. Editing for length is fine; every shown result must come from one real recorded run of the shown version.

## Optional 10-second cut for X

End-card line → verdict card → receipt (payer-less) → blocked retest → pitch line. Same rules.
