from __future__ import annotations

import json

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from thai_bot.config import Settings
from thai_bot.ollama_client import check_ollama, generate

OLLAMA_PROMPT = (
    "Responda em português do Brasil, uma frase curta: confirme que você está online."
)
OLLAMA_GENERATE_ERROR = (
    "Falha ao gerar a resposta. Confira o modelo, rode `ollama pull` e OLLAMA_MODEL."
)


def start_text() -> str:
    return (
        "Olá, sou o thai-bot (M1).\n"
        "1. /ping — testa o bot\n"
        "2. /ollama — hello no LLM local"
    )


def ping_text() -> str:
    return "pong"


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(start_text())


async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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


def build_application(settings: Settings) -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("ollama", cmd_ollama))
    return app
