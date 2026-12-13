import httpx
import pytest

from thai_bot.notify import send_telegram_message


def test_send_telegram_message_posts_send_message(monkeypatch):
    captured: dict = {}

    def fake_post(url, json=None, **kwargs):
        captured["url"] = url
        captured["json"] = json
        request = httpx.Request("POST", url)
        return httpx.Response(200, request=request, json={"ok": True})

    monkeypatch.setattr("thai_bot.notify.httpx.post", fake_post)
    send_telegram_message("TOKEN", "42", "olá")
    assert captured["url"] == "https://api.telegram.org/botTOKEN/sendMessage"
    assert captured["json"] == {"chat_id": "42", "text": "olá"}


def test_send_telegram_message_raises_on_http_error(monkeypatch):
    def fake_post(url, json=None, **kwargs):
        request = httpx.Request("POST", url)
        return httpx.Response(400, request=request, json={"ok": False})

    monkeypatch.setattr("thai_bot.notify.httpx.post", fake_post)
    with pytest.raises(httpx.HTTPStatusError):
        send_telegram_message("TOKEN", "42", "olá")
