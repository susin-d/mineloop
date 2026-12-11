"""Pit-sludge Batches and Water Telemetry summary endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import Batch, Site, WaterTelemetry
from app.schemas.crm import BatchCreate, BatchOut, BatchUpdate, WaterSummaryOut

router = APIRouter(tags=["batches"])


@router.get("/sites/{site_id}/batches", response_model=list[BatchOut])
async def list_batches(
    site_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[Batch]:
    actor.require_site_role(site_id, ALL_ROLES)
    return list(
        (
            await db.execute(
                select(Batch)
                .where(Batch.site_id == site_id)
                .order_by(Batch.intake_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )


@router.post(
    "/sites/{site_id}/batches",
    response_model=BatchOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_batch(
    site_id: uuid.UUID,
    payload: BatchCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Batch:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    site = (await db.execute(select(Site).where(Site.id == site_id))).scalar_one_or_none()
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found.")

    now = datetime.now(UTC)
    if payload.batch_code:
        batch_code = payload.batch_code
    else:
        date_part = now.strftime("%y%m%d")
        prefix = f"BCH-{site.site_code}-{date_part}-"
        cnt = (
            await db.execute(
                select(func.count(Batch.id)).where(
                    Batch.site_id == site_id,
                    Batch.batch_code.like(f"{prefix}%"),
                )
            )
        ).scalar_one()
        batch_code = f"{prefix}{cnt + 1:02d}"

    batch = Batch(
        site_id=site_id,
        batch_code=batch_code,
        intake_at=now,
        flocculation_log=payload.flocculation_log,
        dewatering_status=payload.dewatering_status,
        operator_user_id=actor.user.id,
        evidence_photo_key=payload.evidence_photo_key,
        notes=payload.notes,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)
    return batch


@router.patch("/sites/{site_id}/batches/{batch_id}", response_model=BatchOut)
async def update_batch(
    site_id: uuid.UUID,
    batch_id: uuid.UUID,
    payload: BatchUpdate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Batch:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    batch = (
        await db.execute(select(Batch).where(Batch.id == batch_id, Batch.site_id == site_id))
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found.")

    if payload.dewatering_status is not None:
        batch.dewatering_status = payload.dewatering_status
    if payload.flocculation_log is not None:
        merged = dict(batch.flocculation_log or {})
        merged.update(payload.flocculation_log)
        batch.flocculation_log = merged
    if payload.cake_ready is True:
        batch.dewatering_status = "CakeReady"
        batch.cake_ready_at = datetime.now(UTC)
    if payload.evidence_photo_key is not None:
        batch.evidence_photo_key = payload.evidence_photo_key
    if payload.notes is not None:
        batch.notes = payload.notes

    await db.commit()
    await db.refresh(batch)
    return batch


@router.get("/sites/{site_id}/batches/{batch_id}/water-summary", response_model=WaterSummaryOut)
async def get_batch_water_summary(
    site_id: uuid.UUID,
    batch_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> WaterSummaryOut:
    actor.require_site_role(site_id, ALL_ROLES)
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(WaterTelemetry.grade_a_litres), 0),
                func.coalesce(func.sum(WaterTelemetry.grade_b_litres), 0),
                func.coalesce(func.sum(WaterTelemetry.grade_c_litres), 0),
                func.count(WaterTelemetry.id),
            ).where(WaterTelemetry.site_id == site_id, WaterTelemetry.batch_id == batch_id)
        )
    ).one()
    failsafe_cnt = (
        await db.execute(
            select(func.count(WaterTelemetry.id)).where(
                WaterTelemetry.site_id == site_id,
                WaterTelemetry.batch_id == batch_id,
                WaterTelemetry.failsafe_triggered.is_(True),
            )
        )
    ).scalar_one()
    return WaterSummaryOut(
        grade_a_litres=Decimal(str(row[0])),
        grade_b_litres=Decimal(str(row[1])),
        grade_c_litres=Decimal(str(row[2])),
        failsafe_events=int(failsafe_cnt),
        sample_count=int(row[3]),
    )
