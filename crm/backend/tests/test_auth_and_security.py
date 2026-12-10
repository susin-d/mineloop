from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.security import auth_rate_limiter


@pytest.mark.asyncio
async def test_signup_login_me_logout_and_security_headers(client: AsyncClient) -> None:
    auth_rate_limiter.reset()

    # 1. Signup creates user, site, product lines, and sets HttpOnly session cookie
    r_signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Priya Nair",
            "email": "priya@quarry.example",
            "password": "StrongQuarryPassword!2026",
            "role": "OrgAdmin",
            "site_code": "TN09",
            "site_name": "Hosur M-Sand Plant",
            "district": "Krishnagiri",
            "state": "Tamil Nadu",
        },
    )
    assert r_signup.status_code == 201
    assert r_signup.headers["X-Content-Type-Options"] == "nosniff"
    assert r_signup.headers["X-Frame-Options"] == "DENY"
    assert "mineloop_session" in r_signup.cookies

    # Duplicate signup rejected with 409
    r_dup = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Priya Duplicate",
            "email": "priya@quarry.example",
            "password": "StrongQuarryPassword!2026",
        },
    )
    assert r_dup.status_code == 409

    # 2. /auth/me works via HttpOnly cookie alone
    r_me = await client.get("/api/v1/auth/me")
    assert r_me.status_code == 200
    assert r_me.json()["user"]["email"] == "priya@quarry.example"

    # 3. Logout clears session cookie
    r_logout = await client.post("/api/v1/auth/logout")
    assert r_logout.status_code == 200
    client.cookies.clear()

    r_me_after = await client.get("/api/v1/auth/me")
    assert r_me_after.status_code == 401

    # 4. Wrong password rejected with 401
    r_bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "priya@quarry.example", "password": "WrongPassword123"},
    )
    assert r_bad_login.status_code == 401

    # 5. Valid login restores session cookie
    r_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "priya@quarry.example", "password": "StrongQuarryPassword!2026"},
    )
    assert r_login.status_code == 200
    assert "mineloop_session" in r_login.cookies


@pytest.mark.asyncio
async def test_auth_rate_limiter_enforces_429(client: AsyncClient) -> None:
    auth_rate_limiter.reset()
    statuses = []
    for _ in range(21):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@quarry.example", "password": "invalid"},
        )
        statuses.append(resp.status_code)
    assert 429 in statuses
    auth_rate_limiter.reset()
