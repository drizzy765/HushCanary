# app/web

Minimal web UI and the API routes the owner and the finder click through:
accounts, create/fund a bounty, private submission, run status, verdict,
duplicate check, payout record, patch retest, audit log. Currently only a
placeholder home page and `/health` exist; everything else answers HTTP 501.

Contracts: `docs/ARCHITECTURE.md` §4–5. Never holds the NEAR key in a browser.
