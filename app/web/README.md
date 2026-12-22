# app/web

Minimal web UI and the API routes the demo clicks through: submit, run status,
verdict, payout record (MOCK in v1), patch check. Currently only a placeholder
home page and `/health` exist; everything else answers HTTP 501.

Interface: `docs/ARCHITECTURE.md` §4–5. Never holds the NEAR key in a browser.
