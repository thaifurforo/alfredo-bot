from thai_bot.doctor import run_doctor


def test_doctor_missing_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    code = run_doctor(check_ollama_live=False)
    assert code == 1


def test_doctor_ok_with_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    code = run_doctor(check_ollama_live=False)
    assert code == 0