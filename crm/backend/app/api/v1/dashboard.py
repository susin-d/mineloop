"""Dashboard summary for one site: one read-only call for the home screen.

Every number comes from stored records (water telemetry from hub events, block
lots, strength tests, orders, hub health). Nothing is estimated here.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import (
    Batch,
    Block,
    EdgeDevice,
    HubEvent,
    Order,
    QualityTest,
    WaterTelemetry,
)

router = APIRouter(tags=["dashboard"])

STAGES = ["Pressed", "Curing", "PendingTest", "Released", "Held", "Dispatched"]
ONLINE_S = 15 * 60


class WaterDay(BaseModel):
    date: str  # site-local date, YYYY-MM-DD
    weekday: str
    grade_a_litres: float
    grade_b_litres: float
    grade_c_litres: float


class PendingLot(BaseModel):
    id: uuid.UUID
    lot_code: str
    quantity: int
    since: datetime


class FeedItem(BaseModel):
    seq: int
    event_type: str
    event_time: datetime
    batch_code: str | None
    data: dict
    projection: str


class DashboardOut(BaseModel):
    days: int
    water_by_day: list[WaterDay]
    water_totals: dict[str, float]
    batches_in_period: int
    lots_by_status: dict[str, int]
    tests_in_period: dict[str, int]
    tests_all_time: dict[str, int]
    orders_in_period: int
    pending_tests: list[PendingLot]
    hubs_total: int
    hubs_online: int
    open_fault_events: int
    feed: list[FeedItem]


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


@router.get("/sites/{site_id}/dashboard", response_model=DashboardOut)
async def get_dashboard(
    site_id: uuid.UUID,
    days: int = Query(default=7, ge=1, le=31),
    tz_offset_min: int = Query(default=330, ge=-720, le=840, description="Site UTC offset"),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> DashboardOut:
    actor.require_site_role(site_id, ALL_ROLES)
    tz = timezone(timedelta(minutes=tz_offset_min))
    now = datetime.now(UTC)
    today = now.astimezone(tz).date()
    first_day = today - timedelta(days=days - 1)
    since = datetime.combine(first_day, datetime.min.time(), tzinfo=tz).astimezone(UTC)

    # Water per site-local day (from hub water.credited events, D-36).
    buckets = {
        (first_day + timedelta(days=i)).isoformat(): [Decimal(0), Decimal(0), Decimal(0)]
        for i in range(days)
    }
    rows = (
        await db.execute(
            select(
                WaterTelemetry.recorded_at,
                WaterTelemetry.grade_a_litres,
                WaterTelemetry.grade_b_litres,
                WaterTelemetry.grade_c_litres,
            ).where(WaterTelemetry.site_id == site_id, WaterTelemetry.recorded_at >= since)
        )
    ).all()
    for at, a, b, c in rows:
        key = _aware(at).astimezone(tz).date().isoformat()
        if key in buckets:
            bucket = buckets[key]
            bucket[0] += a or 0
            bucket[1] += b or 0
            bucket[2] += c or 0
    water_by_day = [
        WaterDay(
            date=k,
            weekday=datetime.fromisoformat(k).strftime("%a"),
            grade_a_litres=float(v[0]),
            grade_b_litres=float(v[1]),
            grade_c_litres=float(v[2]),
        )
        for k, v in buckets.items()
    ]
    totals = {
        "A": sum(d.grade_a_litres for d in water_by_day),
        "B": sum(d.grade_b_litres for d in water_by_day),
        "C": sum(d.grade_c_litres for d in water_by_day),
    }

    batches_in_period = (
        await db.execute(
            select(func.count(Batch.id)).where(Batch.site_id == site_id, Batch.intake_at >= since)
        )
    ).scalar_one()

    lots = dict(
        (
            await db.execute(
                select(Block.status, func.count(Block.id))
                .where(Block.site_id == site_id)
                .group_by(Block.status)
            )
        ).all()
    )
    lots_by_status = {s: int(lots.get(s, 0)) for s in STAGES}

    async def test_counts(after: datetime | None) -> dict[str, int]:
        q = select(QualityTest.outcome, func.count(QualityTest.id)).where(
            QualityTest.site_id == site_id
        )
        if after is not None:
            q = q.where(QualityTest.tested_at >= after)
        got = dict((await db.execute(q.group_by(QualityTest.outcome))).all())
        return {"Pass": int(got.get("Pass", 0)), "Fail": int(got.get("Fail", 0))}

    orders_in_period = (
        await db.execute(
            select(func.count(Order.id)).where(
                Order.site_id == site_id, Order.dispatched_at >= since
            )
        )
    ).scalar_one()

    pending = (
        (
            await db.execute(
                select(Block)
                .where(Block.site_id == site_id, Block.status == "PendingTest")
                .order_by(Block.updated_at.asc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )

    devices = (
        (await db.execute(select(EdgeDevice).where(EdgeDevice.site_id == site_id))).scalars().all()
    )
    online = sum(
        1 for d in devices if d.last_seen_at and (now - _aware(d.last_seen_at)).total_seconds() < ONLINE_S
    )

    # Faults raised and not yet cleared, across the site's hubs.
    fault_rows = (
        await db.execute(
            select(HubEvent.edge_device_id, HubEvent.event_type, HubEvent.data)
            .where(
                HubEvent.site_id == site_id,
                HubEvent.event_type.in_(["fault", "fault.cleared"]),
            )
            .order_by(HubEvent.event_time.asc(), HubEvent.seq.asc())
        )
    ).all()
    open_codes: set[tuple[uuid.UUID, str]] = set()
    for dev, etype, data in fault_rows:
        code = (data or {}).get("code")
        if not code:
            continue
        if etype == "fault":
            open_codes.add((dev, code))
        else:
            open_codes.discard((dev, code))

    feed = (
        (
            await db.execute(
                select(HubEvent)
                .where(HubEvent.site_id == site_id, HubEvent.event_type != "hub.status")
                .order_by(HubEvent.event_time.desc(), HubEvent.seq.desc())
                .limit(12)
            )
        )
        .scalars()
        .all()
    )

    return DashboardOut(
        days=days,
        water_by_day=water_by_day,
        water_totals=totals,
        batches_in_period=int(batches_in_period),
        lots_by_status=lots_by_status,
        tests_in_period=await test_counts(since),
        tests_all_time=await test_counts(None),
        orders_in_period=int(orders_in_period),
        pending_tests=[
            PendingLot(id=b.id, lot_code=b.lot_code, quantity=b.quantity, since=b.updated_at)
            for b in pending
        ],
        hubs_total=len(devices),
        hubs_online=online,
        open_fault_events=len(open_codes),
        feed=[
            FeedItem(
                seq=e.seq,
                event_type=e.event_type,
                event_time=e.event_time,
                batch_code=e.batch_code,
                data=e.data or {},
                projection=e.projection,
            )
            for e in reversed(feed)
        ],
    )
