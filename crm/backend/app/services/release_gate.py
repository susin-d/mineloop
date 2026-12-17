"""Quality Release Gate state machine and append-only StageRecord hash chaining."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.hashing import GENESIS_HASH, compute_stage_hash
from app.models.entities import Batch, Block, ProductLine, QualityTest, Site, StageRecord
from app.schemas.crm import BlockCreate, BlockStageAdvance, QualityTestCreate

LEGAL_TRANSITIONS: dict[str, set[str]] = {
    "Pressed": {"Curing"},
    "Curing": {"PendingTest"},
    "PendingTest": {"Released", "Held"},
    "Released": {"Dispatched"},
    "Held": set(),  # Permanently terminal (D-09)
    "Dispatched": set(),
}


async def append_stage_record(
    db: AsyncSession,
    *,
    block: Block,
    stage: str,
    actor_user_id: uuid.UUID | None,
    evidence_photo_key: str | None = None,
    payload_json: dict[str, Any] | None = None,
) -> StageRecord:
    last = (
        await db.execute(
            select(StageRecord)
            .where(StageRecord.block_id == block.id)
            .order_by(StageRecord.seq_no.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    next_seq = 1 if last is None else last.seq_no + 1
    prev_hash = GENESIS_HASH if last is None else last.record_hash
    now = datetime.now(UTC)
    payload = payload_json or {}

    record_hash = compute_stage_hash(
        prev_hash=prev_hash,
        block_id=str(block.id),
        seq_no=next_seq,
        stage=stage,
        recorded_at=now,
        evidence_photo_key=evidence_photo_key,
        payload_json=payload,
    )

    rec = StageRecord(
        site_id=block.site_id,
        block_id=block.id,
        seq_no=next_seq,
        stage=stage,
        recorded_at=now,
        actor_user_id=actor_user_id,
        evidence_photo_key=evidence_photo_key,
        payload_json=payload,
        prev_hash=prev_hash,
        record_hash=record_hash,
    )
    db.add(rec)
    return rec


async def _generate_lot_code(
    db: AsyncSession,
    *,
    site: Site,
    product_line: ProductLine,
    now: datetime,
) -> str:
    date_part = now.strftime("%y%m%d")
    prefix = f"ML-{site.site_code}-{date_part}-"
    count = (
        await db.execute(
            select(func.count(Block.id)).where(
                Block.site_id == site.id,
                Block.lot_code.like(f"{prefix}%"),
            )
        )
    ).scalar_one()
    seq = count + 1
    return f"{prefix}{seq:02d}-{product_line.code}"


async def create_pressed_block_lot(
    db: AsyncSession,
    *,
    site: Site,
    payload: BlockCreate,
    actor_user_id: uuid.UUID,
) -> Block:
    batch = (
        await db.execute(
            select(Batch).where(Batch.id == payload.batch_id, Batch.site_id == site.id)
        )
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=404, detail="Parent batch not found in this site.")

    product_line = (
        await db.execute(
            select(ProductLine).where(
                ProductLine.id == payload.product_line_id,
                ProductLine.site_id == site.id,
                ProductLine.active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if product_line is None:
        raise HTTPException(status_code=404, detail="Active product line not found in this site.")

    now = datetime.now(UTC)
    lot_code = await _generate_lot_code(db, site=site, product_line=product_line, now=now)
    qr_token = secrets.token_urlsafe(16)

    block = Block(
        site_id=site.id,
        lot_code=lot_code,
        batch_id=batch.id,
        product_line_id=product_line.id,
        product_class=None,  # Assigned ONLY after compression-strength testing (D-11)
        quantity=payload.quantity,
        press_force_kn=payload.press_force_kn,
        avg_mass_kg=payload.avg_mass_kg,
        avg_density_kg_m3=payload.avg_density_kg_m3,
        curing_log={},
        qr_token=qr_token,
        status="Pressed",
        created_at=now,
        updated_at=now,
    )
    db.add(block)
    await db.flush()

    await append_stage_record(
        db,
        block=block,
        stage="Pressed",
        actor_user_id=actor_user_id,
        evidence_photo_key=payload.evidence_photo_key,
        payload_json={
            "lot_code": lot_code,
            "batch_code": batch.batch_code,
            "quantity": payload.quantity,
            "press_force_kn": str(payload.press_force_kn) if payload.press_force_kn is not None else None,
            "notes": payload.notes,
        },
    )
    await db.commit()
    await db.refresh(block)
    return block


async def advance_block_stage(
    db: AsyncSession,
    *,
    site_id: uuid.UUID,
    block_id: uuid.UUID,
    payload: BlockStageAdvance,
    actor_user_id: uuid.UUID,
) -> Block:
    block = (
        await db.execute(select(Block).where(Block.id == block_id, Block.site_id == site_id))
    ).scalar_one_or_none()
    if block is None:
        raise HTTPException(status_code=404, detail="Block lot not found.")

    allowed = LEGAL_TRANSITIONS.get(block.status, set())
    if payload.target_stage not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Quality Release Gate violation: cannot transition {block.status} -> {payload.target_stage}.",
        )

    if payload.curing_log:
        merged = dict(block.curing_log or {})
        merged.update(payload.curing_log)
        block.curing_log = merged

    block.status = payload.target_stage
    block.updated_at = datetime.now(UTC)

    await append_stage_record(
        db,
        block=block,
        stage=payload.target_stage,
        actor_user_id=actor_user_id,
        evidence_photo_key=payload.evidence_photo_key,
        payload_json={
            "curing_log": payload.curing_log or {},
            "notes": payload.notes,
        },
    )
    await db.commit()
    await db.refresh(block)
    return block


async def record_quality_test_and_gate(
    db: AsyncSession,
    *,
    site_id: uuid.UUID,
    payload: QualityTestCreate,
    verifier_user_id: uuid.UUID,
) -> tuple[QualityTest, Block]:
    block = (
        await db.execute(
            select(Block).where(Block.id == payload.block_id, Block.site_id == site_id).with_for_update()
        )
    ).scalar_one_or_none()
    if block is None:
        raise HTTPException(status_code=404, detail="Block lot not found.")

    if block.status != "PendingTest":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Quality Release Gate violation: lot {block.lot_code} is in status '{block.status}'. "
                "Only 'PendingTest' lots can be evaluated at the Release Gate."
            ),
        )

    if payload.outcome == "Pass" and not payload.assigned_product_class:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Passing lots must be assigned a product_class based on test strength (D-11).",
        )

    now = datetime.now(UTC)
    qtest = QualityTest(
        site_id=site_id,
        block_id=block.id,
        tested_at=now,
        outcome=payload.outcome,
        assigned_product_class=payload.assigned_product_class if payload.outcome == "Pass" else None,
        compression_mpa=payload.compression_mpa,
        moisture_pct=payload.moisture_pct,
        verifier_user_id=verifier_user_id,
        lab_certificate_key=payload.lab_certificate_key,
        proof_ref=payload.proof_ref,
        notes=payload.notes,
    )
    db.add(qtest)
    await db.flush()

    target_status = "Released" if payload.outcome == "Pass" else "Held"
    block.status = target_status
    if payload.outcome == "Pass":
        block.product_class = payload.assigned_product_class
    block.updated_at = now

    await append_stage_record(
        db,
        block=block,
        stage=target_status,
        actor_user_id=verifier_user_id,
        evidence_photo_key=payload.lab_certificate_key,
        payload_json={
            "quality_test_id": str(qtest.id),
            "outcome": payload.outcome,
            "assigned_product_class": block.product_class,
            "compression_mpa": str(payload.compression_mpa) if payload.compression_mpa is not None else None,
            "moisture_pct": str(payload.moisture_pct) if payload.moisture_pct is not None else None,
            "proof_ref": payload.proof_ref,
        },
    )
    await db.commit()
    await db.refresh(qtest)
    await db.refresh(block)
    return qtest, block
