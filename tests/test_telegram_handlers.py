import json
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from telegram import Chat, Message, MessageEntity, Update, User
from telegram.ext import MessageHandler

from thai_bot.config import Settings
from thai_bot.jobs.base import JobResult
from thai_bot.exceptions_queue import write_exception
from thai_bot.telegram_app import (
    OLLAMA_GENERATE_ERROR,
    TELEGRAM_CHAT_ID_REQUIRED,
    build_application,
    cmd_email,
    cmd_ollama,
    cmd_ping,
    cmd_start,
    email_reply,
    exceptions_reply,
    handle_message,
    ollama_reply,
    ping_text,
    review_exception_reply,
    start_text,
)
from test_email_job import FakeGmail


def test_ping_text():
    assert ping_text() == "pong"


def test_start_text_mentions_commands():
    text = start_text()
    assert "M7" in text
    assert "/ping" in text
    assert "/ollama" in text
    assert "/email" in text
    assert "/excecoes" in text
    assert "/revisar" in text


def test_start_text_mentions_natural_email_commands():
    text = start_text().casefold()
    assert "concluí" in text or "conclui" in text
    assert "arquiva" in text
    assert "apaga" in text


def test_exceptions_reply_empty(tmp_path):
    assert "Nenhuma" in exceptions_reply(root=tmp_path)


def test_exceptions_reply_lists_items(tmp_path):
    write_exception(
        "financas",
        kind="duvida",
        summary="teste",
        root=tmp_path,
    )
    text = exceptions_reply(root=tmp_path)
    assert "financas/exc-0001" in text
    assert "/revisar" in text


@pytest.mark.asyncio
async def test_review_exception_reply_with_fake_ollama(tmp_path, monkeypatch):
    write_exception(
        "financas",
        kind="duvida",
        summary="merchant x",
        root=tmp_path,
    )

    async def ok_check(_url):
        return True

    async def fake_generate(base_url, model, prompt):
        return "Ok.\n```yaml\nsplit_patterns:\n  - x\n```\nPronto."

    monkeypatch.setattr("thai_bot.telegram_app.check_ollama", ok_check)
    monkeypatch.setattr("thai_bot.telegram_app.generate", fake_generate)
    settings = Settings(
        telegram_bot_token="token",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="llama3.2",
        telegram_chat_id="1",
    )
    reply = await review_exception_reply(settings, 1, root=tmp_path)
    assert "Revisão financas/exc-0001" in reply
    assert "YAML detectado" in reply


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
    def __init__(self, chat_id: int, text: str = ""):
        self.chat = SimpleNamespace(id=chat_id)
        self.text = text
        self.replies: list[str] = []

    async def reply_text(self, text: str) -> None:
        self.replies.append(text)


def _context(chat_id: str | None, **extra):
    settings = Settings(
        telegram_bot_token="token",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="llama3.2",
        telegram_chat_id=chat_id,
    )
    bot_data = {"settings": settings, **extra}
    return SimpleNamespace(application=SimpleNamespace(bot_data=bot_data))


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


def _summary_item(item_id, **overrides):
    base = {
        "id": item_id,
        "thread_id": f"t{item_id}",
        "message_id": f"m{item_id}",
        "from_addr": "pessoa@example.com",
        "subject": "Assunto",
        "reason": "motivo",
        "suggested_action": "manter",
        "suggested_label": "Dev/GitHub",
        "status": "em aberto",
        "gmail_url": f"https://mail.google.com/mail/mu/mp/441/#cv/Entrada/t{item_id}",
    }
    base.update(overrides)
    return base


def _write_state(path, *items):
    path.write_text(
        json.dumps({"next_id": len(items) + 1, "items": list(items)}, ensure_ascii=False),
        encoding="utf-8",
    )


def _email_paths(tmp_path):
    state_path = tmp_path / "summary_state.json"
    html_path = tmp_path / "index.html"
    return state_path, html_path


@pytest.mark.asyncio
async def test_handle_message_applies_conclude_and_replies(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(1), _summary_item(4), _summary_item(6))
    message = _Message(7, text="concluí 1, 4 e 6")
    await handle_message(
        _update(7, message),
        _context(None, email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies == ["concluído: 1, 4, 6"]
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["status"] for item in saved["items"]] == ["concluído", "concluído", "concluído"]
    assert "concluído" in html_path.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_handle_message_ignores_other_chats(tmp_path):
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(1))
    message = _Message(1, text="concluí 1")
    await handle_message(
        _update(1, message),
        _context("99", email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies == []
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "em aberto"
    assert not html_path.exists()


@pytest.mark.asyncio
async def test_handle_message_does_not_steal_slash_commands(tmp_path):
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(1))
    message = _Message(7, text="/ping")
    await handle_message(
        _update(7, message),
        _context(None, email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies == []
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "em aberto"


@pytest.mark.asyncio
async def test_handle_message_ignores_text_that_is_not_an_email_command(tmp_path):
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(1))
    message = _Message(7, text="oi, tudo bem?")
    await handle_message(
        _update(7, message),
        _context(None, email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies == []


@pytest.mark.asyncio
async def test_archive_without_google_token_explains_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", " ")
    monkeypatch.setenv("GOOGLE_TOKEN_FILE", "")
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(2, message_id="m2"))
    message = _Message(7, text="arquiva 2")
    await handle_message(
        _update(7, message),
        _context("7", email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies
    text = message.replies[0]
    assert "GOOGLE_TOKEN_JSON" in text
    assert "GOOGLE_TOKEN_FILE" in text
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "em aberto"
    assert not html_path.exists()


@pytest.mark.asyncio
async def test_trash_without_google_token_explains_setup(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(3, from_addr="promo@loja.com", suggested_label=""))
    message = _Message(7, text="apaga 3")
    await handle_message(
        _update(7, message),
        _context("7", email_state_path=state_path, email_html_path=html_path),
    )
    assert "GOOGLE_TOKEN" in message.replies[0]
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "em aberto"


@pytest.mark.asyncio
async def test_handle_message_uses_injected_gmail_for_archive(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(2, message_id="m2", suggested_label="Dev/GitHub"))
    gmail = FakeGmail([])
    message = _Message(7, text="arquiva 2")
    await handle_message(
        _update(7, message),
        _context(
            "7",
            email_state_path=state_path,
            email_html_path=html_path,
            gmail=gmail,
        ),
    )
    assert message.replies == ["arquivado: 2"]
    assert ("archive_message", "m2") in gmail.events
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "arquivado"
    assert "arquivado" in html_path.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_archive_with_token_builds_live_gmail(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", '{"refresh_token": "x"}')
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    state_path, html_path = _email_paths(tmp_path)
    _write_state(state_path, _summary_item(2, message_id="m2", suggested_label=""))
    gmail = FakeGmail([])

    def live():
        return gmail

    monkeypatch.setattr("thai_bot.telegram_app._live_gmail", live)
    message = _Message(7, text="arquiva 2")
    await handle_message(
        _update(7, message),
        _context("7", email_state_path=state_path, email_html_path=html_path),
    )
    assert message.replies == ["arquivado: 2"]
    assert ("archive_message", "m2") in gmail.events


@pytest.mark.asyncio
async def test_archive_and_trash_require_telegram_chat_id(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", '{"refresh_token": "x"}')
    monkeypatch.delenv("GOOGLE_TOKEN_FILE", raising=False)
    state_path, html_path = _email_paths(tmp_path)
    _write_state(
        state_path,
        _summary_item(2, message_id="m2"),
        _summary_item(3, message_id="m3", subject="Oferta da loja"),
    )
    gmail = FakeGmail([])
    archive = _Message(7, text="arquiva 2")
    await handle_message(
        _update(7, archive),
        _context(
            None,
            email_state_path=state_path,
            email_html_path=html_path,
            gmail=gmail,
        ),
    )
    trash = _Message(7, text="apaga 3")
    await handle_message(
        _update(7, trash),
        _context(
            "   ",
            email_state_path=state_path,
            email_html_path=html_path,
            gmail=gmail,
        ),
    )
    assert archive.replies == [TELEGRAM_CHAT_ID_REQUIRED]
    assert trash.replies == [TELEGRAM_CHAT_ID_REQUIRED]
    assert gmail.events == []
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["status"] for item in saved["items"]] == ["em aberto", "em aberto"]
    assert not html_path.exists()


def _telegram_update(text: str, *, command: bool = False) -> Update:
    entities = None
    if command:
        command_text = text.split()[0]
        entities = (
            MessageEntity(
                type=MessageEntity.BOT_COMMAND,
                offset=0,
                length=len(command_text),
            ),
        )
    message = Message(
        message_id=1,
        date=datetime.now(timezone.utc),
        chat=Chat(id=1, type=Chat.PRIVATE),
        from_user=User(id=1, is_bot=False, first_name="Thai"),
        text=text,
        entities=entities,
    )
    return Update(update_id=1, message=message)


def test_message_handler_excludes_slash_commands():
    app = build_application(
        Settings(
            telegram_bot_token="token",
            ollama_base_url="http://127.0.0.1:11434",
            ollama_model="llama3.2",
        )
    )
    message_handlers = [
        handler
        for group in app.handlers.values()
        for handler in group
        if isinstance(handler, MessageHandler)
    ]
    assert len(message_handlers) == 1
    handler = message_handlers[0]
    assert handler.callback is handle_message
    assert handler.check_update(_telegram_update("concluí 1, 4 e 6"))
    assert not handler.check_update(_telegram_update("/ping", command=True))
    assert not handler.check_update(_telegram_update("/email", command=True))
