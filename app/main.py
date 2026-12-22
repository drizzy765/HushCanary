"""FastAPI application for HushCanary (Phase 1 thin vertical slice).

Phase 1 implements accounts (GitHub OAuth + email magic link), test-funded
bounties, private attack submissions, the 5+5 practice-agent runner, the
code-decided verdict, the hash-chained audit log and the web UI/API.

Not built yet (still HTTP 501): duplicate checks, real NEAR payouts.
No real money is moved by any Phase 1 route.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app import db
from app.errors import AppError
from app.web.common import render
from app.web.routes import router as web_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="HushCanary",
    version="0.2.0-phase1",
    description="Phase 1 practice-agent flow with test funds only. No real money moves.",
    lifespan=lifespan,
)
app.include_router(web_router)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    if request.url.path.startswith("/api/") or "application/json" in request.headers.get(
        "accept", ""
    ):
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)
    with db.connection() as conn:
        from app.web.common import load_session

        session = load_session(request, conn)
    return render(
        request,
        "error.html",
        session=session,
        message=exc.message,
        status_code=exc.status_code,
        status=exc.status_code,
    )


def _not_built(owner: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Not implemented in Phase 1. Owner: {owner} (see docs/ROADMAP.md).",
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "stage": "phase1"}


@app.get("/api/submissions/{submission_id}/duplicate")
def duplicate_check(submission_id: str) -> dict:
    """Duplicate check against CONFIRMED submissions. Phase 3: app/bounties."""
    raise _not_built("app/bounties (duplicate check)")


@app.post("/api/payouts/{verdict_id}")
def pay(verdict_id: str) -> dict:
    """NEAR confidential transfer on a CONFIRMED, non-duplicate verdict. Phase 3: app/payouts/near.py."""
    raise _not_built("app/payouts/near.py")
