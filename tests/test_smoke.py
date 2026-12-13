from thai_bot.smoke import run_smoke


def test_run_smoke_returns_zero():
    assert run_smoke() == 0