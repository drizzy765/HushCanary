"""FastAPI application for HushCanary (local end-to-end mock-payout build).

Accounts, test-funded bounties, private submissions, 5+5 practice-agent runs,
the code-decided verdict, an executed patch retest, duplicate checks, a clearly
labelled mock payout receipt (local development only) and the hash-chained audit log.

Live NEAR payouts are deferred.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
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
    version="0.3.0-local-mock",
    description="Local practice-agent flow with a clearly labelled mock payout rail. No real money moves.",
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


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "stage": "phase1"}
