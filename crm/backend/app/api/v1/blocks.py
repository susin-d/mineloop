"""Blocks (Lots), Stage Transitions, Quality Release Gate & StageRecord audit chain."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.operator import router as operator_router
from app.core.auth import ALL_ROLES, ActorContext, get_current_actor
from app.core.database import get_db
from app.models.entities import Block, QualityTest, Site, StageRecord
from app.schemas.crm import (
    BlockCreate,
    BlockOut,
    BlockStageAdvance,
    QualityTestCreate,
    QualityTestOut,
    StageRecordOut,
)
from app.services.release_gate import (
    advance_block_stage,
    create_pressed_block_lot,
    record_quality_test_and_gate,
)

router = APIRouter(tags=["blocks"])
router.include_router(operator_router)


@router.get("/sites/{site_id}/blocks", response_model=list[BlockOut])
async def list_blocks(
    site_id: uuid.UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[Block]:
    actor.require_site_role(site_id, ALL_ROLES)
    stmt = select(Block).where(Block.site_id == site_id)
    if status_filter:
        stmt = stmt.where(Block.status == status_filter)
    stmt = stmt.order_by(Block.created_at.desc()).limit(200)
    return list((await db.execute(stmt)).scalars().all())


@router.post(
    "/sites/{site_id}/blocks",
    response_model=BlockOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_block(
    site_id: uuid.UUID,
    payload: BlockCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Block:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    site = (await db.execute(select(Site).where(Site.id == site_id))).scalar_one_or_none()
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found.")
    return await create_pressed_block_lot(
        db,
        site=site,
        payload=payload,
        actor_user_id=actor.user.id,
    )


@router.post("/sites/{site_id}/blocks/{block_id}/advance", response_model=BlockOut)
async def advance_stage(
    site_id: uuid.UUID,
    block_id: uuid.UUID,
    payload: BlockStageAdvance,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> Block:
    actor.require_site_role(site_id, {"OrgAdmin", "PlantOperator"})
    return await advance_block_stage(
        db,
        site_id=site_id,
        block_id=block_id,
        payload=payload,
        actor_user_id=actor.user.id,
    )


@router.post(
    "/sites/{site_id}/quality-tests",
    response_model=QualityTestOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_quality_test(
    site_id: uuid.UUID,
    payload: QualityTestCreate,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> QualityTest:
    # Only QA / Lab Verifier (or OrgAdmin) may operate the Quality Release Gate
    actor.require_site_role(site_id, {"OrgAdmin", "QALabVerifier"})
    qtest, _block = await record_quality_test_and_gate(
        db,
        site_id=site_id,
        payload=payload,
        verifier_user_id=actor.user.id,
    )
    return qtest


@router.get("/sites/{site_id}/blocks/{block_id}/stages", response_model=list[StageRecordOut])
async def list_stage_records(
    site_id: uuid.UUID,
    block_id: uuid.UUID,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> list[StageRecord]:
    actor.require_site_role(site_id, ALL_ROLES)
    return list(
        (
            await db.execute(
                select(StageRecord)
                .where(StageRecord.site_id == site_id, StageRecord.block_id == block_id)
                .order_by(StageRecord.seq_no.asc())
            )
        )
        .scalars()
        .all()
    )
