from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from tests.conftest import SeedData, as_user


@pytest.mark.asyncio
async def test_edge_telemetry_idempotency_and_sms_outbox(
    client: AsyncClient, seeded: SeedData
) -> None:
    site_id = str(seeded.site_a.id)

    # OrgAdmin provisions a Raspberry Pi edge device key
    r_dev = await client.post(
        f"/api/v1/sites/{site_id}/edge-devices",
        headers=as_user(seeded.admin.email),
        json={"device_name": "Pi3-Quarry-Alpha"},
    )
    assert r_dev.status_code == 201
    api_key = r_dev.json()["raw_api_key"]
    assert api_key.startswith("ml_edge_")

    # Create a batch to bind telemetry to
    r_batch = await client.post(
        f"/api/v1/sites/{site_id}/batches",
        headers=as_user(seeded.operator.email),
        json={"batch_code": "BCH-TN01-SYNC-01"},
    )
    batch = r_batch.json()

    payload = {
        "records": [
            {
                "idempotency_key": "pi3-20261208-0001",
                "batch_code": "BCH-TN01-SYNC-01",
                "recorded_at": datetime.now(UTC).isoformat(),
                "grade_a_litres": "100.000",
                "grade_b_litres": "40.000",
                "grade_c_litres": "5.000",
                "turbidity_health": "OK",
                "failsafe_triggered": False,
                "fault_codes": [],
            },
            {
                "idempotency_key": "pi3-20261208-0002",
                "batch_code": "BCH-TN01-SYNC-01",
                "recorded_at": datetime.now(UTC).isoformat(),
                "grade_a_litres": "0.000",
                "grade_b_litres": "0.000",
                "grade_c_litres": "15.000",
                "turbidity_health": "Fault",
                "failsafe_triggered": True,
                "fault_codes": ["TURB_FROZEN"],
            },
        ]
    }

    # First sync inserts both and queues 1 fail-safe SMS alert
    r_sync1 = await client.post(
        "/api/v1/edge/telemetry/sync",
        headers={"X-Device-Key": api_key},
        json=payload,
    )
    assert r_sync1.status_code == 200
    assert r_sync1.json() == {
        "inserted": 2,
        "duplicates_skipped": 0,
        "failsafe_alerts_queued": 1,
    }

    # Re-sending identical batch after network retry skips all duplicates cleanly
    r_sync2 = await client.post(
        "/api/v1/edge/telemetry/sync",
        headers={"X-Device-Key": api_key},
        json=payload,
    )
    assert r_sync2.status_code == 200
    assert r_sync2.json() == {
        "inserted": 0,
        "duplicates_skipped": 2,
        "failsafe_alerts_queued": 0,
    }

    # Verify water summary reflects exact non-duplicated totals
    r_sum = await client.get(
        f"/api/v1/sites/{site_id}/batches/{batch['id']}/water-summary",
        headers=as_user(seeded.operator.email),
    )
    assert r_sum.status_code == 200
    summary = r_sum.json()
    assert float(summary["grade_a_litres"]) == pytest.approx(100.0)
    assert float(summary["grade_c_litres"]) == pytest.approx(20.0)
    assert summary["failsafe_events"] == 1

    # Pi polls SMS Outbox, claims the alert, and ACKs delivery
    r_outbox = await client.get(
        "/api/v1/edge/sms-outbox",
        headers={"X-Device-Key": api_key},
    )
    assert r_outbox.status_code == 200
    jobs = r_outbox.json()
    assert len(jobs) == 1
    assert jobs[0]["category"] == "failsafe_alert"
    assert "Grade C" in jobs[0]["message_text"]

    r_ack = await client.post(
        f"/api/v1/edge/sms-outbox/{jobs[0]['id']}/ack",
        headers={"X-Device-Key": api_key},
        json={"status": "Sent"},
    )
    assert r_ack.status_code == 200
    assert r_ack.json()["status"] == "Sent"


@pytest.mark.asyncio
async def test_rbac_and_cross_site_isolation(client: AsyncClient, seeded: SeedData) -> None:
    site_a_id = str(seeded.site_a.id)

    # Site B operator cannot read or write Site A
    r_cross = await client.get(
        f"/api/v1/sites/{site_a_id}/batches",
        headers=as_user(seeded.site_b_operator.email),
    )
    assert r_cross.status_code == 403

    # PlantOperator cannot operate the Quality Release Gate
    r_qa_forbidden = await client.post(
        f"/api/v1/sites/{site_a_id}/quality-tests",
        headers=as_user(seeded.operator.email),
        json={
            "block_id": "00000000-0000-0000-0000-000000000001",
            "outcome": "Pass",
            "assigned_product_class": "Landscaping",
        },
    )
    assert r_qa_forbidden.status_code == 403

    # PlantOperator cannot create buyers/orders
    r_buyer_forbidden = await client.post(
        f"/api/v1/sites/{site_a_id}/buyers",
        headers=as_user(seeded.operator.email),
        json={
            "organization_name": "Unauthorized",
            "contact_name": "Test",
            "delivery_district": "Krishnagiri",
            "sms_phone": "+919000000999",
        },
    )
    assert r_buyer_forbidden.status_code == 403

    # Invalid edge key rejected
    r_bad_key = await client.get(
        "/api/v1/edge/sms-outbox",
        headers={"X-Device-Key": "ml_edge_invalid"},
    )
    assert r_bad_key.status_code == 401
