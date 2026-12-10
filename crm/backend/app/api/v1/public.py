"""Unauthenticated Public QR Block Passport endpoints (D-17, D-18)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import public_rate_limiter
from app.schemas.crm import PublicPassportOut
from app.services.passport import build_public_passport

router = APIRouter(prefix="/public", tags=["public-passport"])


@router.get(
    "/passports/{qr_token}",
    response_model=PublicPassportOut,
    dependencies=[Depends(public_rate_limiter)],
)
async def get_public_passport(
    qr_token: str,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> PublicPassportOut:
    # Short public cache header; stage records are append-only
    response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
    return await build_public_passport(db, qr_token)
