"""Read-only JSON endpoint for the verified NEAR mainnet Gate 2 proof."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.mainnet_proof import load_mainnet_proof

router = APIRouter(prefix="/api/receipts")


@router.get("/mainnet-proof")
def mainnet_proof() -> JSONResponse:
    payload = load_mainnet_proof()
    return JSONResponse(payload, headers={"Cache-Control": "public, max-age=300"})
