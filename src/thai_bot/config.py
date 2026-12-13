from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    ollama_base_url: str
    ollama_model: str
    telegram_chat_id: str | None = None


def load_settings() -> Settings:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is required")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or None
    return Settings(
        telegram_bot_token=token,
        ollama_base_url=os.environ.get(
            "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
        ).rstrip("/"),
        ollama_model=os.environ.get("OLLAMA_MODEL", "llama3.2"),
        telegram_chat_id=chat_id,
    )
