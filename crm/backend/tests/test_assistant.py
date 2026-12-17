from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from app.api.v1 import assistant as api


@pytest.mark.asyncio
async def test_help_permissions_and_config(monkeypatch):
    actor = SimpleNamespace(memberships={}, is_super_admin=False)
    chat = api.Chat(message="Help")
    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(gemini_api_key=""))
    with pytest.raises(HTTPException) as exc:
        await api.assistant(chat, actor)
    assert exc.value.status_code == 403
    actor.is_super_admin = True
    with pytest.raises(HTTPException) as exc:
        await api.assistant(chat, actor)
    assert exc.value.status_code == 503


@pytest.mark.asyncio
async def test_help_reply(monkeypatch):
    async def post(self, url, headers, json):
        assert headers["x-goog-api-key"] == "stub"
        assert json["contents"] == [{"parts": [{"text": "Help"}]}]
        parts = [{"thought": True, "text": "omit"}, {"text": "Answer"}]
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"candidates": [{"content": {"parts": parts}}]},
        )

    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(gemini_api_key="stub"))
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    actor = SimpleNamespace(memberships={"site": "viewer"})
    assert await api.assistant(api.Chat(message="Help"), actor) == {"answer": "Answer"}
