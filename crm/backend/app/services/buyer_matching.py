"""Rule-based Buyer Matching: ranks buyers whose needs and district match a Released lot."""

from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Block, Buyer, Site
from app.schemas.crm import BuyerMatchOut, BuyerOut


async def match_buyers_for_block(
    db: AsyncSession,
    *,
    site: Site,
    block_id: uuid.UUID,
) -> list[BuyerMatchOut]:
    block = (
        await db.execute(select(Block).where(Block.id == block_id, Block.site_id == site.id))
    ).scalar_one_or_none()
    if block is None:
        raise HTTPException(status_code=404, detail="Block lot not found.")
    if block.status != "Released":
        raise HTTPException(
            status_code=409,
            detail="Buyer matching is only available for 'Released' block lots.",
        )

    buyers = (
        await db.execute(
            select(Buyer).where(Buyer.site_id == site.id, Buyer.active.is_(True))
        )
    ).scalars().all()

    matches: list[BuyerMatchOut] = []
    for buyer in buyers:
        score = 0
        reasons: list[str] = []
        prefs = buyer.preferred_product_classes or []
        if block.product_class and block.product_class in prefs:
            score += 60
            reasons.append(f"Requests {block.product_class} blocks")
        elif not prefs:
            score += 20
            reasons.append("Accepts any certified product class")

        if buyer.delivery_district.strip().lower() == site.district.strip().lower():
            score += 30
            reasons.append(f"Local delivery district ({site.district})")

        if buyer.whatsapp_opt_in:
            score += 10
            reasons.append("WhatsApp dispatch alerts enabled")

        if score > 0:
            matches.append(
                BuyerMatchOut(
                    buyer=BuyerOut.model_validate(buyer),
                    match_score=score,
                    reasons=reasons,
                )
            )

    matches.sort(key=lambda m: (-m.match_score, m.buyer.organization_name))
    return matches
