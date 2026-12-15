import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/", "/healthz"])
async def test_public_liveness(client: AsyncClient, path: str) -> None:
    response = await client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "mineloop-crm-api"}


@pytest.mark.asyncio
async def test_vercel_without_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as api:
        assert (await api.get("/")).status_code == 200
        assert (await api.get("/readyz")).status_code == 503
