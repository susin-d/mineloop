from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.conftest import SeedData, as_user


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
        "/api/v1/edge/sms-jobs",
        headers={"X-Device-Key": "ml_edge_invalid"},
    )
    assert r_bad_key.status_code == 401
