"""Raspberry Pi Edge Hub sync & GSM SMS Outbox endpoints (X-Device-Key auth)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_edge_device
from app.core.database import get_db
from app.models.entities import Batch, EdgeDevice, Order, SmsOutbox, WaterTelemetry
from app.schemas.crm import (
    SmsOutboxAckIn,
    SmsOutboxItemOut,
    TelemetrySyncRequest,
    TelemetrySyncResponse,
)
from app.services.notifications import enqueue_failsafe_alerts

router = APIRouter(prefix="/edge", tags=["edge"])


@router.post("/telemetry/sync", response_model=TelemetrySyncResponse)
async def sync_telemetry(
    payload: TelemetrySyncRequest,
    device: EdgeDevice = Depends(get_edge_device),
    db: AsyncSession = Depends(get_db),
) -> TelemetrySyncResponse:
    inserted = 0
    duplicates = 0
    alerts_queued = 0

    # Cache batch_code -> batch_id for this site
    batch_codes = {r.batch_code for r in payload.records if r.batch_code}
    batch_map: dict[str, uuid.UUID] = {}
    if batch_codes:
        rows = (
            await db.execute(
                select(Batch.batch_code, Batch.id).where(
                    Batch.site_id == device.site_id,
                    Batch.batch_code.in_(batch_codes),
                )
            )
        ).all()
        batch_map = {code: bid for code, bid in rows}

    # Check existing idempotency keys in one query
    incoming_keys = [r.idempotency_key for r in payload.records]
    existing_keys = set(
        (
            await db.execute(
                select(WaterTelemetry.idempotency_key).where(
                    WaterTelemetry.idempotency_key.in_(incoming_keys)
                )
            )
        )
        .scalars()
        .all()
    )

    seen_in_batch: set[str] = set()
    for rec in payload.records:
        if rec.idempotency_key in existing_keys or rec.idempotency_key in seen_in_batch:
            duplicates += 1
            continue
        seen_in_batch.add(rec.idempotency_key)

        db.add(
            WaterTelemetry(
                site_id=device.site_id,
                batch_id=batch_map.get(rec.batch_code) if rec.batch_code else None,
                edge_device_id=device.id,
                idempotency_key=rec.idempotency_key,
                recorded_at=rec.recorded_at,
                grade_a_litres=rec.grade_a_litres,
                grade_b_litres=rec.grade_b_litres,
                grade_c_litres=rec.grade_c_litres,
                turbidity_health=rec.turbidity_health,
                failsafe_triggered=rec.failsafe_triggered,
                fault_codes=list(rec.fault_codes),
                raw_snapshot=rec.raw_snapshot,
            )
        )
        inserted += 1

        if rec.failsafe_triggered:
            alerts_queued += await enqueue_failsafe_alerts(
                db, site_id=device.site_id, fault_codes=rec.fault_codes
            )

    await db.commit()
    return TelemetrySyncResponse(
        inserted=inserted,
        duplicates_skipped=duplicates,
        failsafe_alerts_queued=alerts_queued,
    )


@router.get("/sms-outbox", response_model=list[SmsOutboxItemOut])
async def claim_sms_outbox(
    limit: int = Query(default=10, ge=1, le=50),
    device: EdgeDevice = Depends(get_edge_device),
    db: AsyncSession = Depends(get_db),
) -> list[SmsOutbox]:
    """Claim pending SMS jobs for this quarry site's Raspberry Pi GSM modem."""
    items = (
        await db.execute(
            select(SmsOutbox)
            .where(SmsOutbox.site_id == device.site_id, SmsOutbox.status == "Pending")
            .order_by(SmsOutbox.created_at.asc())
            .limit(limit)
        )
    ).scalars().all()

    now = datetime.now(UTC)
    for item in items:
        item.status = "Claimed"
        item.claimed_by_device_id = device.id
        item.claimed_at = now

    await db.commit()
    return list(items)


@router.post("/sms-outbox/{outbox_id}/ack", response_model=SmsOutboxItemOut)
async def ack_sms_outbox(
    outbox_id: uuid.UUID,
    payload: SmsOutboxAckIn,
    device: EdgeDevice = Depends(get_edge_device),
    db: AsyncSession = Depends(get_db),
) -> SmsOutbox:
    item = (
        await db.execute(
            select(SmsOutbox).where(
                SmsOutbox.id == outbox_id,
                SmsOutbox.site_id == device.site_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="SMS outbox job not found.")

    item.status = payload.status
    item.error_detail = payload.error_detail
    if payload.status == "Sent":
        item.sent_at = datetime.now(UTC)

    if item.order_id is not None:
        order = (
            await db.execute(select(Order).where(Order.id == item.order_id))
        ).scalar_one_or_none()
        if order is not None:
            order.sms_status = "Sent" if payload.status == "Sent" else "Failed"

    await db.commit()
    await db.refresh(item)
    return item
