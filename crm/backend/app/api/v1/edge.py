"""Site hub endpoints (X-Device-Key auth): event outbox ingest and SMS job list.

Contract: crm/iot/contract/hub_events.schema.json (D-26, D-36). The CRM only
receives events and hands out messages to send; it never sends a command to site
hardware (D-27).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_edge_device
from app.core.database import get_db
from app.models.entities import EdgeDevice, SmsOutbox
from app.schemas.edge import EventBatchIn, EventBatchOut, SmsJobOut
from app.services.edge_ingest import IngestRejected, ingest_events

router = APIRouter(prefix="/edge", tags=["edge"])

SMS_LEASE_S = 600  # a claimed job is offered again if no sms.status arrives in this time


@router.post("/events", response_model=EventBatchOut)
async def post_events(
    payload: EventBatchIn,
    device: EdgeDevice = Depends(get_edge_device),
    db: AsyncSession = Depends(get_db),
) -> EventBatchOut:
    """Store a run of outbox events from one hub stream, idempotently."""
    try:
        return await ingest_events(db, device, payload.events)
    except IngestRejected as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except IntegrityError as exc:
        # Two pushes from the same hub raced; the hub simply retries.
        await db.rollback()
        raise HTTPException(status_code=409, detail="Concurrent push; retry.") from exc


@router.get("/sms-jobs", response_model=list[SmsJobOut])
async def get_sms_jobs(
    limit: int = Query(default=5, ge=1, le=20),
    claim: bool = Query(
        default=True,
        description="false = look without taking (hub in dry-run mode, nothing is sent).",
    ),
    device: EdgeDevice = Depends(get_edge_device),
    db: AsyncSession = Depends(get_db),
) -> list[SmsJobOut]:
    """SMS messages for this site's hub modem to send (buyer updates, D-34).

    The hub reports each result back as an `sms.status` event in its outbox.
    """
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=SMS_LEASE_S)
    jobs = list(
        (
            await db.execute(
                select(SmsOutbox)
                .where(
                    SmsOutbox.site_id == device.site_id,
                    or_(
                        SmsOutbox.status == "Pending",
                        and_(SmsOutbox.status == "Claimed", SmsOutbox.claimed_at < cutoff),
                    ),
                )
                .order_by(SmsOutbox.created_at.asc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    device.last_seen_at = now
    out: list[SmsJobOut] = []
    for job in jobs:
        lease = None
        if claim:
            job.status = "Claimed"
            job.claimed_by_device_id = device.id
            job.claimed_at = now
            job.attempts = (job.attempts or 0) + 1
            lease = now + timedelta(seconds=SMS_LEASE_S)
        out.append(
            SmsJobOut(
                id=job.id,
                to=job.recipient_phone,
                text=job.message_text,
                category=job.category,
                attempt=job.attempts or 0,
                lease_expires_at=lease,
            )
        )
    await db.commit()
    return out
