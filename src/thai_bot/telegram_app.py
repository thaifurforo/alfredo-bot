from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from thai_bot.config import Settings
from thai_bot.email_commands import apply_commands, parse_email_commands
from thai_bot.email_summary import load_state
from thai_bot.gmail_client import (
    apply_label,
    archive_message,
    build_gmail_service,
    ensure_label,
    trash_message as trash_gmail_message,
)
from thai_bot.exception_review import suggest_rule
from thai_bot.exceptions_queue import format_exception_list, list_exceptions
from thai_bot.jobs.base import JobContext
from thai_bot.ollama_client import check_ollama, generate

OLLAMA_PROMPT = (
    "Responda em português do Brasil, uma frase curta: confirme que você está online."
)
OLLAMA_GENERATE_ERROR = (
    "Falha ao gerar a resposta. Confira o modelo, rode `ollama pull` e OLLAMA_MODEL."
)
EMAIL_SETUP_MESSAGE = (
    "Gmail ainda não está configurado. "
    "Defina GOOGLE_TOKEN_JSON ou GOOGLE_TOKEN_FILE e envie /email de novo."
)
EMAIL_RUN_ERROR = (
    "Não foi possível rodar o resumo de email. "
    "Confira GOOGLE_TOKEN_JSON ou GOOGLE_TOKEN_FILE."
)
TELEGRAM_CHAT_ID_REQUIRED = (
    "Defina TELEGRAM_CHAT_ID antes de usar arquiva ou apaga."
)


def start_text() -> str:
    return (
        "Olá, sou o thai-bot (M7).\n"
        "1. /ping — testa o bot\n"
        "2. /ollama — hello no LLM local\n"
        "3. /email — resumo dry-run do Gmail\n"
        "4. /excecoes — fila de dúvidas abertas\n"
        "5. /revisar N — Ollama sugere regra para a exceção N\n"
        "6. concluí, arquiva ou apaga — números do resumo "
        "(ex.: concluí 1, 4 e 6)"
    )


def ping_text() -> str:
    return "pong"


def chat_allowed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """When TELEGRAM_CHAT_ID is set, ignore every other chat.

    Unset allows every chat, which is insecure. ``arquiva`` and ``apaga``
    are refused until it is set. ``concluí`` still runs.
    """
    settings: Settings = context.application.bot_data["settings"]
    configured = (settings.telegram_chat_id or "").strip()
    if not configured:
        return True
    chat = update.effective_chat
    if chat is None:
        return False
    return str(chat.id) == configured


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    if update.message:
        await update.message.reply_text(start_text())


async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    if update.message:
        await update.message.reply_text(ping_text())


async def ollama_reply(settings: Settings) -> str:
    try:
        text = await generate(
            settings.ollama_base_url,
            settings.ollama_model,
            OLLAMA_PROMPT,
        )
    except (httpx.HTTPError, json.JSONDecodeError, ValueError):
        return OLLAMA_GENERATE_ERROR
    return text or "(resposta vazia)"


async def cmd_ollama(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    settings: Settings = context.application.bot_data["settings"]
    if not update.message:
        return
    ok = await check_ollama(settings.ollama_base_url)
    if not ok:
        await update.message.reply_text(
            "Ollama inacessível. Suba com `ollama serve` e confira OLLAMA_BASE_URL."
        )
        return
    await update.message.chat.send_action("typing")
    await update.message.reply_text(await ollama_reply(settings))


def _load_email_run():
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location(
        "email_job_run",
        root / "jobs" / "email" / "run.py",
    )
    if spec is None or spec.loader is None:
        raise ImportError("jobs/email/run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


_email_run = _load_email_run()


def _google_token_present() -> bool:
    json_token = os.environ.get("GOOGLE_TOKEN_JSON", "").strip()
    file_token = os.environ.get("GOOGLE_TOKEN_FILE", "").strip()
    return bool(json_token or file_token)


def email_reply() -> str:
    if not _google_token_present():
        return EMAIL_SETUP_MESSAGE
    try:
        result = _email_run(JobContext(dry_run=True, config={}))
    except Exception:
        return EMAIL_RUN_ERROR
    if not result.ok:
        return f"Falha no resumo de email: {result.summary}"
    return f"dry-run: {result.summary}"


async def cmd_email(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    if update.message:
        await update.message.reply_text(email_reply())


def exceptions_reply(*, root: Path | None = None) -> str:
    items = list_exceptions(status="open", root=root)
    return format_exception_list(items)


async def review_exception_reply(
    settings: Settings,
    index: int,
    *,
    root: Path | None = None,
) -> str:
    items = list_exceptions(status="open", root=root)
    if index < 1 or index > len(items):
        return f"Índice inválido. Há {len(items)} exceção(ões) aberta(s). Use /excecoes."
    item = items[index - 1]
    ok = await check_ollama(settings.ollama_base_url)
    if not ok:
        return (
            "Ollama inacessível. Suba com `ollama serve` e confira OLLAMA_BASE_URL "
            "antes de /revisar."
        )

    async def _gen(prompt: str) -> str:
        return await generate(
            settings.ollama_base_url, settings.ollama_model, prompt
        )

    try:
        return await suggest_rule(item, _gen)
    except (httpx.HTTPError, json.JSONDecodeError, ValueError):
        return OLLAMA_GENERATE_ERROR


async def cmd_excecoes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    if update.message:
        root = context.application.bot_data.get("exceptions_root")
        await update.message.reply_text(exceptions_reply(root=root))


async def cmd_revisar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not chat_allowed(update, context):
        return
    if not update.message:
        return
    settings: Settings = context.application.bot_data["settings"]
    if not (settings.telegram_chat_id or "").strip():
        await update.message.reply_text(TELEGRAM_CHAT_ID_REQUIRED)
        return
    args = context.args or []
    if not args or not str(args[0]).isdigit():
        await update.message.reply_text("Uso: /revisar <n>  (número de /excecoes)")
        return
    root = context.application.bot_data.get("exceptions_root")
    await update.message.chat.send_action("typing")
    await update.message.reply_text(
        await review_exception_reply(settings, int(args[0]), root=root)
    )


_REPO_ROOT = Path(__file__).resolve().parents[2]
_GMAIL_ACTIONS = frozenset({"archive", "trash"})


class _LiveGmail:
    """Same mutation surface as the email job, built from the local token."""

    def __init__(self, service):
        self._service = service

    def ensure_label(self, name: str) -> str:
        return ensure_label(self._service, name)

    def apply_label(self, msg_id: str, label_id: str) -> None:
        apply_label(self._service, msg_id, label_id)

    def archive_message(self, msg_id: str) -> None:
        archive_message(self._service, msg_id)

    def trash_message(self, msg_id: str) -> None:
        trash_gmail_message(self._service, msg_id)


def _live_gmail():
    return _LiveGmail(build_gmail_service())


def _summary_paths(context: ContextTypes.DEFAULT_TYPE) -> tuple[Path, Path]:
    bot_data = context.application.bot_data
    state_path = Path(
        bot_data.get("email_state_path")
        or _REPO_ROOT / "data" / "email" / "summary_state.json"
    )
    html_path = Path(
        bot_data.get("email_html_path")
        or _REPO_ROOT / "sites" / "email-summary" / "index.html"
    )
    return state_path, html_path


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Apply natural-language email commands. Slash commands stay with CommandHandler."""
    if not chat_allowed(update, context):
        return
    message = update.message
    if message is None:
        return
    text = message.text or ""
    if text.startswith("/"):
        return
    requests = parse_email_commands(text)
    if not requests:
        return
    settings: Settings = context.application.bot_data["settings"]
    needs_gmail = any(request.action in _GMAIL_ACTIONS for request in requests)
    if needs_gmail and not (settings.telegram_chat_id or "").strip():
        await message.reply_text(TELEGRAM_CHAT_ID_REQUIRED)
        return
    gmail = context.application.bot_data.get("gmail")
    if needs_gmail and gmail is None and not _google_token_present():
        await message.reply_text(EMAIL_SETUP_MESSAGE)
        return
    if needs_gmail and gmail is None:
        gmail = _live_gmail()
    state_path, html_path = _summary_paths(context)
    state = load_state(state_path)
    reply = apply_commands(
        requests,
        state=state,
        gmail=gmail,
        html_path=html_path,
        state_path=state_path,
    )
    await message.reply_text(reply)


def build_application(settings: Settings) -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("ollama", cmd_ollama))
    app.add_handler(CommandHandler("email", cmd_email))
    app.add_handler(CommandHandler("excecoes", cmd_excecoes))
    app.add_handler(CommandHandler("revisar", cmd_revisar))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    return app
