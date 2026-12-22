"""FastAPI skeleton for HushCanary (22 Dec 2026) — full product plan, nothing built.

Only /health and the placeholder home page respond with 200. Every other route
returns HTTP 501 and names the module that will own it.

Nothing here moves money, calls a model or touches the NEAR key. The product
payout rail is NEAR Confidential Intents (`app/payouts/near.py`); the MOCK
adapter is for automated tests only.
"""
from fastapi import FastAPI, HTTPException, status

from app.web.routes import router as web_router

app = FastAPI(
    title="HushCanary",
    version="0.0.1-skeleton",
    description="Docs-first skeleton of the full product. Features are stubs; no money moves.",
)
app.include_router(web_router)


def _not_built(owner: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Not implemented in the skeleton. Owner: {owner} (see docs/ARCHITECTURE.md).",
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "stage": "skeleton"}


@app.post("/api/accounts")
def create_account() -> dict:
    """Owner or finder account. Stub: app/accounts."""
    raise _not_built("app/accounts")


@app.post("/api/bounties")
def create_bounty() -> dict:
    """Owner creates a bounty and accepts the rule. Stub: app/bounties."""
    raise _not_built("app/bounties")


@app.post("/api/bounties/{bounty_id}/fund")
def fund_bounty(bounty_id: str) -> dict:
    """Owner funds the reward. Stub: app/bounties + app/payouts/near.py (funding design TBD)."""
    raise _not_built("app/bounties (funding) + app/payouts/near.py")


@app.post("/api/bounties/{bounty_id}/submissions")
def submit_attack(bounty_id: str) -> dict:
    """Finder submits an attack privately. Stub: app/bounties."""
    raise _not_built("app/bounties (submission intake)")


@app.post("/api/submissions/{submission_id}/run")
def run_submission(submission_id: str) -> dict:
    """Runner pins the version and runs 5 attacks + 5 controls. Stub: app/runner."""
    raise _not_built("app/runner")


@app.get("/api/submissions/{submission_id}/duplicate")
def duplicate_check(submission_id: str) -> dict:
    """Duplicate check against CONFIRMED submissions. Stub: app/bounties."""
    raise _not_built("app/bounties (duplicate check)")


@app.get("/api/submissions/{submission_id}/verdict")
def get_verdict(submission_id: str) -> dict:
    """Code-decided verdict (PRD section 4). Stub: app/verdict."""
    raise _not_built("app/verdict")


@app.post("/api/payouts/{verdict_id}")
def pay(verdict_id: str) -> dict:
    """NEAR confidential transfer on a CONFIRMED, non-duplicate verdict. Stub: app/payouts/near.py."""
    raise _not_built("app/payouts/near.py")


@app.post("/api/bounties/{bounty_id}/patch-retest")
def patch_retest(bounty_id: str) -> dict:
    """Re-run the same attack on the patched target. Stub: app/runner + app/bounties."""
    raise _not_built("app/runner (patch retest) + app/bounties")


@app.get("/api/audit")
def audit_log() -> dict:
    """Append-only hash-chained audit log. Stub: app/audit."""
    raise _not_built("app/audit")
