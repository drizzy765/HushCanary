"""Aggregates the web routers for the FastAPI app."""
from __future__ import annotations

from fastapi import APIRouter

from app.web.api import router as api_router
from app.web.auth import router as auth_router
from app.web.judge import router as judge_router
from app.web.judge_api import router as judge_api_router
from app.web.pages import router as pages_router
from app.web.receipts_api import router as receipts_api_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(judge_router)
router.include_router(judge_api_router)
router.include_router(receipts_api_router)
router.include_router(pages_router)
router.include_router(api_router)
