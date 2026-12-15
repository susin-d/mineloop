from httpx import AsyncClient

from tests.conftest import SeedData, as_user


async def test_dashboard_site_scope(client: AsyncClient, seeded: SeedData) -> None:
    url = f"/api/v1/sites/{seeded.site_a.id}/dashboard?days=7&tz_offset_min=330"
    result = await client.get(url, headers=as_user(seeded.operator.email))
    assert result.status_code == 200
    assert len(result.json()["water_by_day"]) == 7
    assert result.json()["batches_in_period"] == 0
    assert (await client.get(url, headers=as_user(seeded.site_b_operator.email))).status_code == 403
