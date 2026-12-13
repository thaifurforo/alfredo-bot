from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from thai_bot.config import Settings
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


def start_text() -> str:
    return (
        "Olá, sou o thai-bot (M2).\n"
        "1. /ping — testa o bot\n"
        "2. /ollama — hello no LLM local\n"
        "3. /email — resumo dry-run do Gmail"
    )


def ping_text() -> str:
    return "pong"


def chat_allowed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """When TELEGRAM_CHAT_ID is set, ignore every other chat. Unset allows all."""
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


def build_application(settings: Settings) -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("ollama", cmd_ollama))
    app.add_handler(CommandHandler("email", cmd_email))
    return app
