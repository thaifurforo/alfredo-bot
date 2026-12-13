from thai_bot.doctor import run_doctor
from thai_bot.github_secrets import missing_secrets_report


def test_doctor_missing_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    code = run_doctor(check_ollama_live=False)
    assert code == 1


def test_doctor_ok_with_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    code = run_doctor(check_ollama_live=False)
    assert code == 0


def test_missing_secrets_report_mock(monkeypatch):
    monkeypatch.setattr(
        "thai_bot.github_secrets.list_github_secret_names",
        lambda: {"GOOGLE_TOKEN_JSON", "TELEGRAM_BOT_TOKEN"},
    )
    missing_req, missing_opt, err = missing_secrets_report()
    assert err is None
    assert "TELEGRAM_CHAT_ID" in missing_req
    assert "GOOGLE_TOKEN_JSON" not in missing_req


def test_doctor_gh_secrets_flags_missing(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setattr(
        "thai_bot.github_secrets.list_github_secret_names",
        lambda: set(),
    )
    code = run_doctor(check_ollama_live=False, check_gh_secrets=True)
    assert code == 1