"""Buyers, Rule-Based Buyer Matching, and Released-Only Orders & Dispatch."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import Buyer, Order, OrderBlock, Site
from app.schemas.crm import BuyerCreate, BuyerMatchOut, BuyerOut, OrderCreate, OrderOut
from app.services.buyer_matching import match_buyers_for_block
from app.services.dispatch import create_dispatch_order

router = APIRouter(tags=["dispatch"])


@router.get("/sites/{site_id}/buyers", response_model=list[BuyerOut])
async def list_buyers(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[Buyer]:
    actor.require_site_role(site_id, ALL_ROLES)
    return list(
        (
            await db.execute(
                select(Buyer)
                .where(Buyer.site_id == site_id, Buyer.active.is_(True))
                .order_by(Buyer.organization_name.asc())
            )
        )
        .scalars()
        .all()
    )


@router.post(
    "/sites/{site_id}/buyers",
    response_model=BuyerOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_buyer(
    site_id: uuid.UUID,
    payload: BuyerCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Buyer:
    actor.require_site_role(site_id, {"OrgAdmin", "DispatchManager"})
    buyer = Buyer(
        site_id=site_id,
        organization_name=payload.organization_name,
        contact_name=payload.contact_name,
        delivery_district=payload.delivery_district,
        sms_phone=payload.sms_phone,
        whatsapp_phone=payload.whatsapp_phone,
        whatsapp_opt_in=payload.whatsapp_opt_in,
        preferred_product_classes=list(payload.preferred_product_classes),
    )
    db.add(buyer)
    await db.commit()
    await db.refresh(buyer)
    return buyer


@router.get("/sites/{site_id}/buyers/match", response_model=list[BuyerMatchOut])
async def match_buyers(
    site_id: uuid.UUID,
    block_id: uuid.UUID = Query(...),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[BuyerMatchOut]:
    actor.require_site_role(site_id, {"OrgAdmin", "DispatchManager"})
    site = (await db.execute(select(Site).where(Site.id == site_id))).scalar_one_or_none()
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found.")
    return await match_buyers_for_block(db, site=site, block_id=block_id)


@router.get("/sites/{site_id}/orders", response_model=list[OrderOut])
async def list_orders(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[OrderOut]:
    actor.require_site_role(site_id, ALL_ROLES)
    orders = (
        await db.execute(
            select(Order)
            .where(Order.site_id == site_id)
            .order_by(Order.dispatched_at.desc())
            .limit(100)
        )
    ).scalars().all()

    out: list[OrderOut] = []
    for order in orders:
        b_ids = (
            await db.execute(select(OrderBlock.block_id).where(OrderBlock.order_id == order.id))
        ).scalars().all()
        item = OrderOut.model_validate(order)
        item.block_ids = list(b_ids)
        out.append(item)
    return out


@router.post(
    "/sites/{site_id}/orders",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_order(
    site_id: uuid.UUID,
    payload: OrderCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> OrderOut:
    actor.require_site_role(site_id, {"OrgAdmin", "DispatchManager"})
    site = (await db.execute(select(Site).where(Site.id == site_id))).scalar_one_or_none()
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found.")

    order, block_ids = await create_dispatch_order(
        db,
        site=site,
        payload=payload,
        actor_user_id=actor.user.id,
    )
    res = OrderOut.model_validate(order)
    res.block_ids = block_ids
    return res
