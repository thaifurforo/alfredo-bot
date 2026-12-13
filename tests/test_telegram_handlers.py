from types import SimpleNamespace

import httpx
import pytest

from thai_bot.config import Settings
from thai_bot.jobs.base import JobResult
from thai_bot.telegram_app import (
    OLLAMA_GENERATE_ERROR,
    cmd_email,
    cmd_ollama,
    cmd_ping,
    cmd_start,
    email_reply,
    ollama_reply,
    ping_text,
    start_text,
)


def test_ping_text():
    assert ping_text() == "pong"


def test_start_text_mentions_commands():
    text = start_text()
    assert "M2" in text
    assert "/ping" in text
    assert "/ollama" in text
    assert "/email" in text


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


def test_email_reply_asks_for_google_token_setup(monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", "  ")
    monkeypatch.setenv("GOOGLE_TOKEN_FILE", "")
    text = email_reply()
    assert "GOOGLE_TOKEN_JSON" in text
    assert "GOOGLE_TOKEN_FILE" in text
    assert "configur" in text.lower()


def test_email_reply_dry_run_when_google_token_present(monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", '{"refresh_token": "x"}')
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    seen = {}

    def fake_run(ctx):
        seen["dry_run"] = ctx.dry_run
        return JobResult(ok=True, summary="email: 1 importantes, 0 arquivados, 2 ignorados")

    monkeypatch.setattr("thai_bot.telegram_app._email_run", fake_run)
    assert email_reply() == "dry-run: email: 1 importantes, 0 arquivados, 2 ignorados"
    assert seen["dry_run"] is True


def test_email_reply_accepts_google_token_file(monkeypatch):
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.setenv("GOOGLE_TOKEN_FILE", "token.json")
    monkeypatch.setattr(
        "thai_bot.telegram_app._email_run",
        lambda ctx: JobResult(ok=True, summary="email: 0 importantes, 0 arquivados, 0 ignorados"),
    )
    assert email_reply().startswith("dry-run:")


def test_email_reply_wraps_unsuccessful_job_in_portuguese(monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_FILE", "token.json")
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.setattr(
        "thai_bot.telegram_app._email_run",
        lambda ctx: JobResult(ok=False, summary="token inválido"),
    )
    text = email_reply()
    assert text.startswith("Falha")
    assert "token inválido" in text


def test_email_reply_reports_job_failure_in_portuguese(monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", "token")
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)

    def boom(_ctx):
        raise RuntimeError("gmail down")

    monkeypatch.setattr("thai_bot.telegram_app._email_run", boom)
    text = email_reply()
    assert "resumo de email" in text.lower()
    assert "gmail down" not in text


class _Message:
    def __init__(self, chat_id: int):
        self.chat = SimpleNamespace(id=chat_id)
        self.replies: list[str] = []

    async def reply_text(self, text: str) -> None:
        self.replies.append(text)


def _context(chat_id: str | None):
    settings = Settings(
        telegram_bot_token="token",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="llama3.2",
        telegram_chat_id=chat_id,
    )
    return SimpleNamespace(application=SimpleNamespace(bot_data={"settings": settings}))


def _update(chat_id: int, message: _Message | None = None):
    message = message or _Message(chat_id)
    return SimpleNamespace(message=message, effective_chat=SimpleNamespace(id=chat_id))


@pytest.mark.asyncio
async def test_commands_ignore_other_chats_when_telegram_chat_id_is_set(monkeypatch):
    async def ollama_called(*_args, **_kwargs):
        raise AssertionError("ollama should not run for another chat")

    monkeypatch.setattr("thai_bot.telegram_app.check_ollama", ollama_called)
    called = {}
    monkeypatch.setattr(
        "thai_bot.telegram_app.email_reply",
        lambda: called.setdefault("email", True),
    )
    context = _context("99")
    start_message = _Message(1)
    ping_message = _Message(1)
    ollama_message = _Message(1)
    email_message = _Message(1)
    await cmd_start(_update(1, start_message), context)
    await cmd_ping(_update(1, ping_message), context)
    await cmd_ollama(_update(1, ollama_message), context)
    await cmd_email(_update(1, email_message), context)
    assert start_message.replies == []
    assert ping_message.replies == []
    assert ollama_message.replies == []
    assert email_message.replies == []
    assert called == {}


@pytest.mark.asyncio
async def test_configured_chat_still_receives_commands():
    message = _Message(99)
    context = _context("99")
    await cmd_ping(_update(99, message), context)
    await cmd_start(_update(99, message), context)
    assert message.replies[0] == "pong"
    assert "/email" in message.replies[1]


@pytest.mark.asyncio
async def test_commands_allow_any_chat_when_telegram_chat_id_unset():
    message = _Message(7)
    await cmd_ping(_update(7, message), _context(None))
    assert message.replies == ["pong"]


def test_email_job_loaded_from_jobs_path():
    import inspect

    import thai_bot.telegram_app as app

    source = inspect.getfile(app._email_run).replace("\\", "/")
    assert source.endswith("jobs/email/run.py")
