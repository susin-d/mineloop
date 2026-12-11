"""Read-only IoT views for CRM users: hub health, received events, weight curve (D-37).

These endpoints only read what hubs have reported. There is deliberately no
endpoint that changes anything on a hub or a station (D-27).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import Batch, EdgeDevice, EdgeStream, HubEvent
from app.schemas.edge import HubEventOut, StreamOut, WeightPointOut

router = APIRouter(tags=["iot"])

STALE_AFTER_S = 15 * 60  # no contact for this long -> shown as "offline"


class HubHealthOut(BaseModel):
    id: uuid.UUID
    device_name: str
    active: bool
    online: bool
    last_seen_at: datetime | None
    agent_version: str | None
    status_at: datetime | None
    status: dict[str, Any]
    streams: list[StreamOut]
    pending_gaps: int
    quarantined_events: int
    open_faults: list[str]


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


@router.get("/sites/{site_id}/iot/hubs", response_model=list[HubHealthOut])
async def list_hub_health(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[HubHealthOut]:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    now = datetime.now(UTC)
    devices = (
        (
            await db.execute(
                select(EdgeDevice)
                .where(EdgeDevice.site_id == site_id)
                .order_by(EdgeDevice.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    out: list[HubHealthOut] = []
    for d in devices:
        streams = (
            (
                await db.execute(
                    select(EdgeStream)
                    .where(EdgeStream.edge_device_id == d.id)
                    .order_by(EdgeStream.first_seen_at.desc())
                )
            )
            .scalars()
            .all()
        )
        quarantined = (
            await db.execute(
                select(func.count(HubEvent.id)).where(
                    HubEvent.edge_device_id == d.id, HubEvent.projection == "quarantined"
                )
            )
        ).scalar_one()
        out.append(
            HubHealthOut(
                id=d.id,
                device_name=d.device_name,
                active=d.active,
                online=bool(
                    d.last_seen_at
                    and (now - _aware(d.last_seen_at)).total_seconds() < STALE_AFTER_S
                ),
                last_seen_at=d.last_seen_at,
                agent_version=d.agent_version,
                status_at=d.status_at,
                status=d.status_snapshot or {},
                streams=[StreamOut.model_validate(s) for s in streams],
                pending_gaps=sum(1 for s in streams if s.max_seq > s.acked_seq),
                quarantined_events=int(quarantined),
                open_faults=await _open_faults(db, d.id),
            )
        )
    return out


async def _open_faults(db: AsyncSession, device_id: uuid.UUID) -> list[str]:
    """Fault codes raised by this hub and not yet followed by a fault.cleared."""
    rows = (
        await db.execute(
            select(HubEvent.event_type, HubEvent.data)
            .where(
                HubEvent.edge_device_id == device_id,
                HubEvent.event_type.in_(["fault", "fault.cleared"]),
            )
            .order_by(HubEvent.event_time.asc(), HubEvent.seq.asc())
        )
    ).all()
    open_codes: dict[str, None] = {}
    for etype, data in rows:
        code = (data or {}).get("code")
        if not code:
            continue
        if etype == "fault":
            open_codes[code] = None
        else:
            open_codes.pop(code, None)
    return list(open_codes)


@router.get("/sites/{site_id}/iot/events", response_model=list[HubEventOut])
async def list_hub_events(
    site_id: uuid.UUID,
    device_id: uuid.UUID | None = None,
    event_type: str | None = Query(default=None, alias="type"),
    batch_code: str | None = None,
    projection: str | None = Query(default=None, pattern="^(applied|stored|quarantined)$"),
    limit: int = Query(default=100, ge=1, le=500),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[HubEvent]:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    q = select(HubEvent).where(HubEvent.site_id == site_id)
    if device_id:
        q = q.where(HubEvent.edge_device_id == device_id)
    if event_type:
        q = q.where(HubEvent.event_type == event_type)
    if batch_code:
        q = q.where(HubEvent.batch_code == batch_code)
    if projection:
        q = q.where(HubEvent.projection == projection)
    q = q.order_by(HubEvent.received_at.desc(), HubEvent.seq.desc()).limit(limit)
    return list((await db.execute(q)).scalars().all())


@router.get(
    "/sites/{site_id}/batches/{batch_id}/weight-curve", response_model=list[WeightPointOut]
)
async def get_weight_curve(
    site_id: uuid.UUID,
    batch_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[WeightPointOut]:
    actor.require_site_role(site_id, ALL_ROLES)
    batch = await db.get(Batch, batch_id)
    if batch is None or batch.site_id != site_id:
        raise HTTPException(status_code=404, detail="Batch not found.")
    rows = (
        await db.execute(
            select(HubEvent.event_time, HubEvent.data)
            .where(
                HubEvent.site_id == site_id,
                HubEvent.batch_code == batch.batch_code,
                HubEvent.event_type == "weight.sample",
            )
            .order_by(HubEvent.event_time.asc())
        )
    ).all()
    return [
        WeightPointOut(time=t, grams=float(d["grams"]))
        for t, d in rows
        if isinstance(d, dict) and isinstance(d.get("grams"), (int, float))
    ]
