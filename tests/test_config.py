import pytest
from thai_bot.config import load_settings


def test_load_settings_requires_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2")
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        load_settings()


def test_load_settings_ok(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2")
    s = load_settings()
    assert s.telegram_bot_token == "123:abc"
    assert s.ollama_base_url == "http://127.0.0.1:11434"
    assert s.ollama_model == "llama3.2"


def test_load_settings_optional_telegram_chat_id(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "   ")
    assert load_settings().telegram_chat_id is None
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "  99  ")
    assert load_settings().telegram_chat_id == "99"
