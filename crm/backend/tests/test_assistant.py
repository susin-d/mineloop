from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from app.api.v1 import assistant as api


class _FakeRequest:
    def __init__(self, body: bytes, content_type: str = "audio/webm"):
        self._body = body
        self.headers = {"content-type": content_type}

    async def body(self) -> bytes:
        return self._body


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


@pytest.mark.asyncio
async def test_deepgram_stt_permissions_and_reply(monkeypatch):
    actor = SimpleNamespace(memberships={}, is_super_admin=False)
    req = _FakeRequest(b"webm-audio", "audio/webm;codecs=opus")
    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(deepgram_api_key=""))
    with pytest.raises(HTTPException) as exc:
        await api.assistant_stt(req, actor)
    assert exc.value.status_code == 403

    actor.is_super_admin = True
    with pytest.raises(HTTPException) as exc:
        await api.assistant_stt(req, actor)
    assert exc.value.status_code == 503

    monkeypatch.setattr(
        api,
        "get_settings",
        lambda: SimpleNamespace(deepgram_api_key="dg-stub", deepgram_stt_model="nova-3"),
    )
    with pytest.raises(HTTPException) as exc:
        await api.assistant_stt(_FakeRequest(b"not-audio", "text/plain"), actor)
    assert exc.value.status_code == 400

    async def post(self, url, params=None, headers=None, content=None):
        assert url == api.DEEPGRAM_STT_URL
        assert params["model"] == "nova-3"
        assert params["detect_language"] == "true"
        assert headers["Authorization"] == "Token dg-stub"
        assert headers["Content-Type"] == "audio/webm"
        assert content == b"webm-audio"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "results": {
                    "channels": [
                        {
                            "detected_language": "en",
                            "alternatives": [{"transcript": "Check station two"}],
                        }
                    ]
                }
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    res = await api.assistant_stt(req, actor)
    assert res == {"transcript": "Check station two", "language": "en"}


@pytest.mark.asyncio
async def test_deepgram_tts_permissions_and_reply(monkeypatch):
    actor = SimpleNamespace(memberships={"site": "viewer"}, is_super_admin=False)
    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(deepgram_api_key=""))
    with pytest.raises(HTTPException) as exc:
        await api.assistant_tts(api.SpeakRequest(text="Hello"), actor)
    assert exc.value.status_code == 503

    async def post(self, url, params=None, headers=None, json=None):
        assert url == api.DEEPGRAM_TTS_URL
        assert params == {"model": "aura-2-thalia-en"}
        assert headers["Authorization"] == "Token dg-stub"
        assert json == {"text": "Hello"}
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            content=b"ID3-fake-mp3",
            headers={"content-type": "audio/mpeg"},
        )

    monkeypatch.setattr(
        api,
        "get_settings",
        lambda: SimpleNamespace(deepgram_api_key="dg-stub", deepgram_tts_model="aura-2-thalia-en"),
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    resp = await api.assistant_tts(api.SpeakRequest(text="Hello"), actor)
    assert resp.media_type == "audio/mpeg"
    assert resp.body == b"ID3-fake-mp3"
