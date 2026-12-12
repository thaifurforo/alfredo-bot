from thai_bot.telegram_app import ping_text, start_text


def test_ping_text():
    assert ping_text() == "pong"


def test_start_text_mentions_commands():
    text = start_text()
    assert "/ping" in text
    assert "/ollama" in text
