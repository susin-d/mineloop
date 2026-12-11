from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import StageRecord, WaterTelemetry
from tests.conftest import SeedData, as_user


@pytest.mark.asyncio
async def test_public_qr_passport_and_tamper_detection(
    client: AsyncClient, db_session: AsyncSession, seeded: SeedData
) -> None:
    site_id = str(seeded.site_a.id)

    # Register provisional CO2 emission factor (D-18)
    r_co2 = await client.post(
        f"/api/v1/sites/{site_id}/co2-factors",
        headers=as_user(seeded.qa_verifier.email),
        json={
            "product_line_id": str(seeded.geopolymer_line.id),
            "kg_co2_per_block": "0.8200",
            "verification_status": "Provisional",
            "proof_ref": "PRF-CO2-01",
            "source_citation": "Provisional literature factor pending site LCA proof",
        },
    )
    assert r_co2.status_code == 201

    # Create batch + add water telemetry
    r_batch = await client.post(
        f"/api/v1/sites/{site_id}/batches",
        headers=as_user(seeded.operator.email),
        json={"dewatering_status": "CakeReady"},
    )
    batch = r_batch.json()

    db_session.add(
        WaterTelemetry(
            site_id=seeded.site_a.id,
            batch_id=uuid.UUID(batch["id"]),
            idempotency_key="tel-passport-1",
            recorded_at=datetime.now(UTC),
            grade_a_litres="420.500",
            grade_b_litres="180.250",
            grade_c_litres="35.000",
            turbidity_health="OK",
            failsafe_triggered=False,
        )
    )
    await db_session.commit()

    # Press -> Curing -> PendingTest -> Released
    r_lot = await client.post(
        f"/api/v1/sites/{site_id}/blocks",
        headers=as_user(seeded.operator.email),
        json={
            "batch_id": batch["id"],
            "product_line_id": str(seeded.geopolymer_line.id),
            "quantity": 100,
        },
    )
    lot = r_lot.json()
    for target in ("Curing", "PendingTest"):
        await client.post(
            f"/api/v1/sites/{site_id}/blocks/{lot['id']}/advance",
            headers=as_user(seeded.operator.email),
            json={"target_stage": target},
        )
    await client.post(
        f"/api/v1/sites/{site_id}/quality-tests",
        headers=as_user(seeded.qa_verifier.email),
        json={
            "block_id": lot["id"],
            "outcome": "Pass",
            "assigned_product_class": "Paver_IS15658",
            "compression_mpa": "32.500",
            "proof_ref": "PRF-015",
        },
    )

    # Fetch public QR Block Passport WITHOUT any authentication headers
    r_pub = await client.get(f"/api/v1/public/passports/{lot['qr_token']}")
    assert r_pub.status_code == 200
    passport = r_pub.json()
    assert passport["lot_code"] == lot["lot_code"]
    assert passport["status"] == "Released"
    assert passport["binder_type"] == "geopolymer"
    assert passport["product_class"] == "Paver_IS15658"
    assert passport["grade_b_curing_confirmed"] is True
    assert float(passport["water_recovery"]["grade_a_litres"]) == pytest.approx(420.5)
    assert passport["co2_estimate"]["verification_status"] == "Provisional"
    assert passport["chain_verified"] is True
    assert len(passport["stage_records"]) == 4

    # Simulate database tampering on stage #2 -> chain_verified MUST flip to False
    rec2 = (
        await db_session.execute(
            select(StageRecord).where(
                StageRecord.block_id == uuid.UUID(lot["id"]),
                StageRecord.seq_no == 2,
            )
        )
    ).scalar_one()
    rec2.payload_json = {"tampered": True}
    await db_session.commit()

    r_tampered = await client.get(f"/api/v1/public/passports/{lot['qr_token']}")
    assert r_tampered.status_code == 200
    tampered = r_tampered.json()
    assert tampered["chain_verified"] is False
    assert any("tampering detected" in err for err in tampered["chain_errors"])
