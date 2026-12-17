import base64
import io

import pytest
from PIL import Image

from tests.conftest import as_user


@pytest.mark.asyncio
async def test_operator_proof_and_load(client, seeded):
    root = f"/api/v1/sites/{seeded.site_a.id}"
    op = as_user(seeded.operator.email)
    qa = as_user(seeded.qa_verifier.email)
    dispatch = as_user(seeded.dispatcher.email)
    batch = (
        await client.post(root + "/batches", headers=op, json={"dewatering_status": "CakeReady"})
    ).json()
    lot = (
        await client.post(
            root + "/blocks",
            headers=op,
            json={
                "batch_id": batch["id"],
                "product_line_id": str(seeded.cement_line.id),
                "quantity": 1,
            },
        )
    ).json()
    path = root + "/blocks/" + lot["id"]
    photo = "/api/v1/public/passports/" + lot["qr_token"] + "/display"
    data = {"kind": "strength", "cube": 2, "value": "18.5"}
    for stage in ["Curing", "PendingTest"]:
        assert (
            await client.post(path + "/advance", headers=op, json={"target_stage": stage})
        ).status_code == 200
    assert (await client.post(path + "/readings", headers=qa, json=data)).status_code == 422
    buf = io.BytesIO()
    Image.new("RGB", (12, 10)).save(buf, "JPEG")
    data["photo"] = base64.b64encode(buf.getvalue()).decode()
    assert (await client.post(path + "/readings", headers=op, json=data)).status_code == 403
    assert (await client.post(path + "/readings", headers=qa, json=data)).status_code == 200
    assert (await client.get(photo)).status_code == 404
    readings = (await client.get(path + "/readings", headers=qa)).json()
    decision = {"outcome": "Pass", "product": "Landscaping"}
    assert (await client.post(path + "/decision", headers=qa, json=decision)).status_code == 409
    decision["reading"] = readings[0]["id"]
    assert (await client.post(path + "/decision", headers=qa, json=decision)).status_code == 200
    assert (await client.get(photo)).headers["content-type"] == "image/jpeg"
    ids = []
    for i in range(2):
        buyer = await client.post(
            root + "/buyers",
            headers=dispatch,
            json={
                "organization_name": f"Test {i}",
                "contact_name": "Test",
                "delivery_district": "Test",
                "sms_phone": "+91" + "0" * 9 + str(i),
            },
        )
        ids.append(buyer.json()["id"])
    load = {"buyer_id": ids[0], "due": "2026-12-17T11:00:00Z"}
    assert (await client.post(path + "/load", headers=dispatch, json=load)).status_code == 200
    assert len((await client.get(root + "/loads", headers=dispatch)).json()) == 1
    for buyer_id, code in [(ids[1], 409), (ids[0], 201)]:
        order = await client.post(
            root + "/orders",
            headers=dispatch,
            json={"buyer_id": buyer_id, "block_ids": [lot["id"]]},
        )
        assert order.status_code == code
    assert (await client.get(root + "/loads", headers=dispatch)).json() == []
    assert (await client.get(photo)).status_code == 200


@pytest.mark.asyncio
async def test_bag_status_is_scoped_and_timestamped(client, seeded):
    from tests.test_edge_events import Hub, _provision, _push

    hub = Hub(await _provision(client, seeded))
    event = hub.ev("bag.status", {"bag": 2, "weight_kg": 2.34, "hours_to_ready": None}, batch=None)
    response = await _push(client, hub, [event])
    assert response.is_success
    path = f"/api/v1/sites/{seeded.site_a.id}/bags/"
    qa = as_user(seeded.qa_verifier.email)
    result = (await client.get(path + "2", headers=qa)).json()
    assert result["weight_kg"] == 2.34 and result["hours_to_ready"] is None
    assert result["event_time"]
    assert (await client.get(path + "3", headers=qa)).json() is None
    assert (
        await client.get(path + "2", headers=as_user(seeded.site_b_operator.email))
    ).status_code == 403
