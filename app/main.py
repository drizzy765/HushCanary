"""FastAPI placeholder for HushCanary (docs-first skeleton, 22 Dec 2026).

Only /health and the placeholder home page respond with 200. Every other route
returns HTTP 501 and names the module that will own it.

Nothing here moves money, calls a model or touches the NEAR key. v1 payment is
MOCK (docs/PRD.md section 5).
"""
from fastapi import FastAPI, HTTPException, status

from app.web.routes import router as web_router

app = FastAPI(
    title="HushCanary",
    version="0.0.1-skeleton",
    description="Docs-first skeleton. Features are stubs. Payment is MOCK.",
)
app.include_router(web_router)


def _not_built(owner: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Not implemented in the v1 skeleton. Owner: {owner} (see docs/ARCHITECTURE.md).",
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "stage": "skeleton", "payment": "MOCK"}


@app.post("/api/submissions")
def submit_attack() -> dict:
    """Finder submits an attack scenario. Stub: app/agents + app/runner."""
    raise _not_built("app/agents (scenario format) + app/web")


@app.post("/api/submissions/{submission_id}/run")
def run_submission(submission_id: str) -> dict:
    """Runner pins the version and runs 5 attacks + 5 controls. Stub: app/runner."""
    raise _not_built("app/runner")


@app.get("/api/submissions/{submission_id}/verdict")
def get_verdict(submission_id: str) -> dict:
    """Code-decided verdict (PRD section 4). Stub: app/verdict."""
    raise _not_built("app/verdict")


@app.post("/api/payouts/mock")
def pay_mock() -> dict:
    """v1 payout is MOCK and labelled. Stub: app/payouts/mock.py."""
    raise _not_built("app/payouts/mock.py")


@app.post("/api/patch-check")
def patch_check() -> dict:
    """Re-run the same attack on the patched target. Stub: app/runner."""
    raise _not_built("app/runner (post-patch re-run)")
