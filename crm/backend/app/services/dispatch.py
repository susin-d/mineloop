"""Released-only Order Dispatch workflow (D-09, D-17, D-25)."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import Block, Buyer, DispatchLoad, Order, OrderBlock, Site
from app.schemas.crm import OrderCreate
from app.services.notifications import notify_order_dispatch
from app.services.release_gate import append_stage_record


async def create_dispatch_order(
    db: AsyncSession,
    *,
    site: Site,
    payload: OrderCreate,
    actor_user_id: uuid.UUID,
) -> tuple[Order, list[uuid.UUID]]:
    buyer = (
        await db.execute(
            select(Buyer).where(
                Buyer.id == payload.buyer_id,
                Buyer.site_id == site.id,
                Buyer.active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if buyer is None:
        raise HTTPException(status_code=404, detail="Active buyer not found in this site.")

    unique_ids = list(dict.fromkeys(payload.block_ids))
    blocks = (
        await db.execute(
            select(Block).where(Block.site_id == site.id, Block.id.in_(unique_ids)).with_for_update()
        )
    ).scalars().all()

    if len(blocks) != len(unique_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more block lots were not found in this site.",
        )

    # Strict Quality Release Gate Dispatch Guard (D-09)
    non_released = [f"{b.lot_code} ({b.status})" for b in blocks if b.status != "Released"]
    if non_released:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Dispatch Guard violation: only 'Released' block lots may be dispatched. "
                f"Blocked lots: {', '.join(non_released)}"
            ),
        )

    mismatch = await db.scalar(
        select(DispatchLoad.block_id).where(
            DispatchLoad.block_id.in_(unique_ids), DispatchLoad.buyer_id != buyer.id
        )
    )
    if mismatch:
        raise HTTPException(409, "A loaded lot belongs to another buyer.")

    now = datetime.now(UTC)
    date_part = now.strftime("%y%m%d")
    order_count = (
        await db.execute(select(func.count(Order.id)).where(Order.site_id == site.id))
    ).scalar_one()
    seq = order_count + 1
    order_code = f"ORD-{site.site_code}-{date_part}-{seq:03d}"
    dispatch_slip_code = f"DSP-{site.site_code}-{date_part}-{seq:03d}"
    delivery_code = f"{secrets.randbelow(900000) + 100000}"  # 6-digit buyer handover code

    order = Order(
        site_id=site.id,
        order_code=order_code,
        buyer_id=buyer.id,
        dispatch_slip_code=dispatch_slip_code,
        delivery_code=delivery_code,
        dispatched_at=now,
        dispatched_by_user_id=actor_user_id,
        notes=payload.notes,
    )
    db.add(order)
    await db.flush()

    settings = get_settings()
    base_url = settings.public_base_url.rstrip("/")
    lot_codes: list[str] = []
    passport_urls: list[str] = []

    for block in blocks:
        db.add(OrderBlock(order_id=order.id, block_id=block.id))
        block.status = "Dispatched"
        block.updated_at = now
        lot_codes.append(block.lot_code)
        passport_urls.append(f"{base_url}/passport/{block.qr_token}")

        await append_stage_record(
            db,
            block=block,
            stage="Dispatched",
            actor_user_id=actor_user_id,
            payload_json={
                "order_code": order_code,
                "dispatch_slip_code": dispatch_slip_code,
                "delivery_code": delivery_code,
                "buyer_org": buyer.organization_name,
            },
        )

    await notify_order_dispatch(
        db,
        site_id=site.id,
        order=order,
        buyer=buyer,
        lot_codes=lot_codes,
        passport_urls=passport_urls,
    )

    await db.commit()
    await db.refresh(order)
    return order, [b.id for b in blocks]
