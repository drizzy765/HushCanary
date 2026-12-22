"""Placeholder home page for the HushCanary skeleton."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>HushCanary (skeleton)</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 42rem; margin: 3rem auto; line-height: 1.5">
  <h1>HushCanary — docs-first skeleton</h1>
  <p>No feature is built and no money is moved here. The product will pay finders with real NEAR Confidential Intents transfers;
  the mock payout exists only inside automated tests.</p>
  <p>Accounts, bounties, targets, runner, verdict, payouts, audit and this UI are stubs. See <code>docs/PRD.md</code>.</p>
  <p><a href="/health">/health</a> · <a href="/docs">API docs</a></p>
</body></html>"""


@router.get("/", response_class=HTMLResponse)
def home() -> str:
    return _PAGE
