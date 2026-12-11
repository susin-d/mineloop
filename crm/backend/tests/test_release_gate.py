from __future__ import annotations

import re

import pytest
from httpx import AsyncClient

from tests.conftest import SeedData, as_user


@pytest.mark.asyncio
async def test_quality_release_gate_and_dispatch_lifecycle(
    client: AsyncClient, seeded: SeedData
) -> None:
    site_id = str(seeded.site_a.id)

    # 1. Plant Operator starts a dewatering batch
    r_batch = await client.post(
        f"/api/v1/sites/{site_id}/batches",
        headers=as_user(seeded.operator.email),
        json={"dewatering_status": "CakeReady", "notes": "Cake moisture checked"},
    )
    assert r_batch.status_code == 201
    batch = r_batch.json()

    # 2. Plant Operator presses two lots (cement -C and geopolymer -G)
    r_lot_pass = await client.post(
        f"/api/v1/sites/{site_id}/blocks",
        headers=as_user(seeded.operator.email),
        json={
            "batch_id": batch["id"],
            "product_line_id": str(seeded.cement_line.id),
            "quantity": 120,
            "press_force_kn": "42.50",
        },
    )
    assert r_lot_pass.status_code == 201
    lot_pass = r_lot_pass.json()
    assert re.match(r"^ML-TN01-\d{6}-01-C$", lot_pass["lot_code"])
    assert lot_pass["status"] == "Pressed"
    assert lot_pass["product_class"] is None  # Assigned only after testing (D-11)

    r_lot_fail = await client.post(
        f"/api/v1/sites/{site_id}/blocks",
        headers=as_user(seeded.operator.email),
        json={
            "batch_id": batch["id"],
            "product_line_id": str(seeded.geopolymer_line.id),
            "quantity": 80,
        },
    )
    assert r_lot_fail.status_code == 201
    lot_fail = r_lot_fail.json()
    assert lot_fail["lot_code"].endswith("-02-G")

    # 3. Create buyers (one local matching Masonry, one distant matching Landscaping)
    r_buyer_local = await client.post(
        f"/api/v1/sites/{site_id}/buyers",
        headers=as_user(seeded.dispatcher.email),
        json={
            "organization_name": "Krishnagiri Builders",
            "contact_name": "Arun",
            "delivery_district": "Krishnagiri",
            "sms_phone": "+919000000101",
            "whatsapp_opt_in": True,
            "preferred_product_classes": ["Masonry_IS2185"],
        },
    )
    assert r_buyer_local.status_code == 201
    buyer_local = r_buyer_local.json()

    r_buyer_far = await client.post(
        f"/api/v1/sites/{site_id}/buyers",
        headers=as_user(seeded.dispatcher.email),
        json={
            "organization_name": "Salem Landscape Co",
            "contact_name": "Meena",
            "delivery_district": "Salem",
            "sms_phone": "+919000000102",
            "whatsapp_opt_in": False,
            "preferred_product_classes": ["Landscaping"],
        },
    )
    assert r_buyer_far.status_code == 201

    # 4. Dispatch MUST reject Pressed lot (Quality Release Gate guard)
    r_early_dispatch = await client.post(
        f"/api/v1/sites/{site_id}/orders",
        headers=as_user(seeded.dispatcher.email),
        json={"buyer_id": buyer_local["id"], "block_ids": [lot_pass["id"]]},
    )
    assert r_early_dispatch.status_code == 409
    assert "only 'Released' block lots may be dispatched" in r_early_dispatch.json()["detail"]

    # 5. Advance both lots: Pressed -> Curing -> PendingTest
    for lot in (lot_pass, lot_fail):
        r_cure = await client.post(
            f"/api/v1/sites/{site_id}/blocks/{lot['id']}/advance",
            headers=as_user(seeded.operator.email),
            json={"target_stage": "Curing", "curing_log": {"grade_b_water_used": True}},
        )
        assert r_cure.status_code == 200
        assert r_cure.json()["status"] == "Curing"

        r_pt = await client.post(
            f"/api/v1/sites/{site_id}/blocks/{lot['id']}/advance",
            headers=as_user(seeded.operator.email),
            json={"target_stage": "PendingTest"},
        )
        assert r_pt.status_code == 200
        assert r_pt.json()["status"] == "PendingTest"

    # 6. QA Verifier Pass without assigned_product_class MUST fail (D-11)
    r_bad_pass = await client.post(
        f"/api/v1/sites/{site_id}/quality-tests",
        headers=as_user(seeded.qa_verifier.email),
        json={"block_id": lot_pass["id"], "outcome": "Pass"},
    )
    assert r_bad_pass.status_code == 422

    # 7. QA Verifier records Pass on lot_pass -> Released + Masonry_IS2185
    r_pass = await client.post(
        f"/api/v1/sites/{site_id}/quality-tests",
        headers=as_user(seeded.qa_verifier.email),
        json={
            "block_id": lot_pass["id"],
            "outcome": "Pass",
            "assigned_product_class": "Masonry_IS2185",
            "compression_mpa": "6.400",
            "proof_ref": "PRF-010",
        },
    )
    assert r_pass.status_code == 201

    # 8. QA Verifier records Fail on lot_fail -> Held (permanently terminal)
    r_fail = await client.post(
        f"/api/v1/sites/{site_id}/quality-tests",
        headers=as_user(seeded.qa_verifier.email),
        json={
            "block_id": lot_fail["id"],
            "outcome": "Fail",
            "compression_mpa": "2.100",
            "notes": "Below minimum strength",
        },
    )
    assert r_fail.status_code == 201

    # Attempt to re-test or dispatch Held lot MUST be blocked
    r_retest = await client.post(
        f"/api/v1/sites/{site_id}/quality-tests",
        headers=as_user(seeded.qa_verifier.email),
        json={
            "block_id": lot_fail["id"],
            "outcome": "Pass",
            "assigned_product_class": "Landscaping",
        },
    )
    assert r_retest.status_code == 409

    r_dispatch_held = await client.post(
        f"/api/v1/sites/{site_id}/orders",
        headers=as_user(seeded.dispatcher.email),
        json={"buyer_id": buyer_local["id"], "block_ids": [lot_fail["id"]]},
    )
    assert r_dispatch_held.status_code == 409

    # 9. Buyer matching ranks Krishnagiri Builders #1 for Masonry_IS2185
    r_match = await client.get(
        f"/api/v1/sites/{site_id}/buyers/match",
        params={"block_id": lot_pass["id"]},
        headers=as_user(seeded.dispatcher.email),
    )
    assert r_match.status_code == 200
    matches = r_match.json()
    assert len(matches) >= 1
    assert matches[0]["buyer"]["id"] == buyer_local["id"]
    assert matches[0]["match_score"] == 100

    # 10. Dispatch Released lot succeeds and queues WhatsApp wa.me link + SMS Outbox
    r_order = await client.post(
        f"/api/v1/sites/{site_id}/orders",
        headers=as_user(seeded.dispatcher.email),
        json={"buyer_id": buyer_local["id"], "block_ids": [lot_pass["id"]]},
    )
    assert r_order.status_code == 201
    order = r_order.json()
    assert order["whatsapp_status"] == "ManualLink"
    assert order["whatsapp_link"].startswith("https://wa.me/919000000101?text=")
    assert order["sms_status"] == "Queued"
    assert len(order["delivery_code"]) == 6
