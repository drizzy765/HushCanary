"""FastAPI application for HushCanary (local end-to-end mock-payout build).

Accounts, test-funded bounties, private submissions, 5+5 practice-agent runs,
the code-decided verdict, an executed patch retest, duplicate checks, a clearly
labelled mock payout receipt (local development only) and the hash-chained audit log.

Live NEAR payout execution in the app adapter is deferred; the recorded Gate 2
mainnet proof is read-only at /api/receipts/mainnet-proof.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware

from app import config, db
from app.errors import AppError
from app.web.common import render
from app.web.judge import RateLimited
from app.web.routes import router as web_router


class JudgeCORSMiddleware(CORSMiddleware):
    """CORS allowlist read per request so tests and deploys can set CORS_ORIGINS."""

    def is_allowed_origin(self, origin: str) -> bool:
        return origin in config.cors_origins()


def prepare_runtime() -> None:
    """Open the database and, on the demo host, recreate the judge bounty."""
    db.init_db()
    if config.is_demo():
        from app.web.judge import seed_judge_demo

        seed_judge_demo()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    prepare_runtime()
    yield


app = FastAPI(
    title="HushCanary",
    version="0.3.0-local-mock",
    description="Local practice-agent flow with a clearly labelled mock payout rail. No real money moves.",
    lifespan=lifespan,
)
app.include_router(web_router)
app.add_middleware(
    JudgeCORSMiddleware,
    allow_origins=[],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
    allow_credentials=False,
    expose_headers=["Retry-After"],
    max_age=600,
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    if request.url.path.startswith("/api/") or "application/json" in request.headers.get(
        "accept", ""
    ):
        headers = {}
        if isinstance(exc, RateLimited):
            headers["Retry-After"] = str(exc.retry_after)
        return JSONResponse(
            {"detail": exc.message},
            status_code=exc.status_code,
            headers=headers,
        )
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


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    if request.url.path.startswith("/api/") or "application/json" in request.headers.get(
        "accept", ""
    ):
        return JSONResponse({"detail": "internal error"}, status_code=500)
    raise exc


@app.get("/health")
def health() -> dict:
    stage = "demo" if config.is_demo() else "phase1"
    return {"status": "ok", "stage": stage}
