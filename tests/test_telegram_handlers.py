import httpx
import pytest

from thai_bot.config import Settings
from thai_bot.telegram_app import OLLAMA_GENERATE_ERROR, ollama_reply, ping_text, start_text


def test_ping_text():
    assert ping_text() == "pong"


def test_start_text_mentions_commands():
    text = start_text()
    assert "/ping" in text
    assert "/ollama" in text


@pytest.mark.asyncio
async def test_ollama_reply_on_generate_http_error(monkeypatch):
    request = httpx.Request("POST", "http://127.0.0.1:11434/api/generate")
    response = httpx.Response(404, request=request)

    async def raise_status(*_args, **_kwargs):
        raise httpx.HTTPStatusError("model missing", request=request, response=response)

    monkeypatch.setattr("thai_bot.telegram_app.generate", raise_status)
    settings = Settings(
        telegram_bot_token="token",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="missing",
    )
    text = await ollama_reply(settings)
    assert text == OLLAMA_GENERATE_ERROR
    assert "ollama pull" in text
    assert "OLLAMA_MODEL" in text
