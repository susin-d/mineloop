import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.core.security import auth_rate_limiter, create_session_token
from tests.conftest import SeedData, as_user

URL = "/api/v1/admin/users"


async def test_admin_access(client: AsyncClient, seeded: SeedData, monkeypatch: pytest.MonkeyPatch):
    owner, target = seeded.admin, seeded.operator
    site = seeded.site_b.id
    path = f"{URL}/{target.id}"
    assert (await client.get(URL)).status_code == 401
    assert (await client.get(URL, headers=as_user(owner.email))).status_code == 403
    assert (
        await client.get(f"/api/v1/sites/{site}/dashboard", headers=as_user(owner.email))
    ).status_code == 403
    monkeypatch.setattr(get_settings(), "super_admin_id", owner.id)
    assert (await client.get(URL, headers=as_user(owner.email))).status_code == 403
    token = create_session_token(user_id=str(owner.id), email=owner.email)
    admin = {"Authorization": f"Bearer {token}", "X-Admin-Action": "access"}
    denied = {**as_user(target.email), "X-Admin-Action": "access"}
    assert (await client.patch(path, json={"active": False}, headers=denied)).status_code == 403
    users = await client.get(URL, headers=admin)
    assert users.status_code == 200 and "password" not in users.text
    assert len((await client.get("/api/v1/sites", headers=admin)).json()) == 2
    assert (
        await client.patch(f"{URL}/{owner.id}", headers=admin, json={"active": False})
    ).status_code == 403
    new_site = {"site_code": "NEW1", "name": "New site", "district": "Central", "state": "West"}
    assert (await client.post("/api/v1/sites", json=new_site, headers=denied)).status_code == 403
    created = await client.post("/api/v1/sites", json=new_site, headers=admin)
    assert created.status_code == 201
    lines = await client.get(f"/api/v1/sites/{created.json()['id']}/product-lines", headers=admin)
    assert len(lines.json()) == 2
    for role, expected in [("SuperAdmin", 422), ("OrgAdmin", 204), (None, 204)]:
        res = await client.patch(f"{path}?site_id={site}", headers=admin, json={"role": role})
        assert res.status_code == expected
        sites = await client.get("/api/v1/sites", headers=as_user(target.email))
        assert len(sites.json()) == (2 if role == "OrgAdmin" else 1)
    for active in (False, True):
        assert (await client.patch(path, headers=admin, json={"active": active})).status_code == 204
        me = await client.get("/api/v1/auth/me", headers=as_user(target.email))
        assert me.status_code == (200 if active else 403)


async def test_signup_isolation(client: AsyncClient, seeded: SeedData):
    auth_rate_limiter.reset()
    payload = {
        "full_name": "Site manager",
        "email": "site@example.test",
        "role": "OrgAdmin",
        "password": "test-only-long-password",
        "is_super_admin": True,
    }
    url = "/api/v1/auth/signup"
    assert (
        await client.post(url, json={**payload, "site_code": seeded.site_a.site_code})
    ).status_code == 409
    result = await client.post(url, json=payload)
    assert result.status_code == 201
    assert not result.json()["user"]["is_super_admin"]
    assert (await client.get("/api/v1/sites")).json() == []
    assert (await client.get(URL)).status_code == 403
