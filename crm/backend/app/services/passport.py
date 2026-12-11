"""Public QR Block Passport assembly & SHA-256 chain verification (D-17, D-18)."""

from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.hashing import verify_stage_chain
from app.models.entities import (
    Batch,
    Block,
    CO2EmissionFactor,
    Order,
    OrderBlock,
    ProductLine,
    QualityTest,
    Site,
    StageRecord,
    WaterTelemetry,
)
from app.schemas.crm import (
    PassportCO2Out,
    PublicPassportOut,
    QualityTestOut,
    StageRecordOut,
    WaterSummaryOut,
)


async def build_public_passport(db: AsyncSession, qr_token: str) -> PublicPassportOut:
    block = (
        await db.execute(select(Block).where(Block.qr_token == qr_token))
    ).scalar_one_or_none()
    if block is None:
        raise HTTPException(status_code=404, detail="QR Block Passport not found.")

    site = (await db.execute(select(Site).where(Site.id == block.site_id))).scalar_one()
    batch = (await db.execute(select(Batch).where(Batch.id == block.batch_id))).scalar_one()
    pline = (
        await db.execute(select(ProductLine).where(ProductLine.id == block.product_line_id))
    ).scalar_one()

    # Aggregate water recovery telemetry for parent batch
    wt_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(WaterTelemetry.grade_a_litres), 0),
                func.coalesce(func.sum(WaterTelemetry.grade_b_litres), 0),
                func.coalesce(func.sum(WaterTelemetry.grade_c_litres), 0),
                func.count(WaterTelemetry.id),
            ).where(WaterTelemetry.batch_id == batch.id)
        )
    ).one()
    failsafe_count = (
        await db.execute(
            select(func.count(WaterTelemetry.id)).where(
                WaterTelemetry.batch_id == batch.id,
                WaterTelemetry.failsafe_triggered.is_(True),
            )
        )
    ).scalar_one()

    water_summary = WaterSummaryOut(
        grade_a_litres=Decimal(str(wt_row[0])),
        grade_b_litres=Decimal(str(wt_row[1])),
        grade_c_litres=Decimal(str(wt_row[2])),
        failsafe_events=int(failsafe_count),
        sample_count=int(wt_row[3]),
    )

    latest_test = (
        await db.execute(
            select(QualityTest)
            .where(QualityTest.block_id == block.id)
            .order_by(QualityTest.tested_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    co2_factor = (
        await db.execute(
            select(CO2EmissionFactor)
            .where(
                CO2EmissionFactor.product_line_id == pline.id,
                CO2EmissionFactor.active.is_(True),
            )
            .order_by(CO2EmissionFactor.effective_from.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    stages = (
        await db.execute(
            select(StageRecord)
            .where(StageRecord.block_id == block.id)
            .order_by(StageRecord.seq_no.asc())
        )
    ).scalars().all()
    chain_ok, chain_errors = verify_stage_chain(stages)

    # Optional delivery code if dispatched
    delivery_code: str | None = None
    ob = (
        await db.execute(select(OrderBlock).where(OrderBlock.block_id == block.id))
    ).scalar_one_or_none()
    if ob is not None:
        order = (await db.execute(select(Order).where(Order.id == ob.order_id))).scalar_one_or_none()
        if order is not None:
            delivery_code = order.delivery_code

    curing_confirmed = any(s.stage == "Curing" for s in stages) or bool(
        (block.curing_log or {}).get("grade_b_water_used")
    )

    return PublicPassportOut(
        lot_code=block.lot_code,
        status=block.status,
        site_code=site.site_code,
        site_name=site.name,
        site_district=site.district,
        batch_code=batch.batch_code,
        production_date=block.created_at,
        product_line_code=pline.code,
        binder_type=pline.binder_type,
        product_line_name=pline.name,
        product_class=block.product_class,
        quantity=block.quantity,
        press_force_kn=block.press_force_kn,
        avg_mass_kg=block.avg_mass_kg,
        avg_density_kg_m3=block.avg_density_kg_m3,
        grade_b_curing_confirmed=curing_confirmed,
        water_recovery=water_summary,
        quality_verification=QualityTestOut.model_validate(latest_test) if latest_test else None,
        co2_estimate=(
            PassportCO2Out(
                kg_co2_per_block=co2_factor.kg_co2_per_block,
                verification_status=co2_factor.verification_status,
                proof_ref=co2_factor.proof_ref,
                source_citation=co2_factor.source_citation,
            )
            if co2_factor
            else None
        ),
        chain_verified=chain_ok,
        chain_errors=chain_errors,
        stage_records=[StageRecordOut.model_validate(s) for s in stages],
        delivery_code=delivery_code,
    )
