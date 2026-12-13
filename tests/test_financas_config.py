from pathlib import Path

from thai_bot.financas_config import load_financas_config

ROOT = Path(__file__).resolve().parents[1]


def test_load_financas_config_salary_and_fixed():
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    assert cfg.income.salary_liquido == 8000.0
    names = [e.name for e in cfg.fixed_expenses]
    assert "psicologa" in names
    assert "5607" in cfg.marcos.split_card_last4
    assert "thaicos" in cfg.marcos.split_card_tags
    assert cfg.nubank.lookback_days == 45
    assert "ifood" in cfg.split_patterns


def test_load_financas_config_legacy_ignore_key(tmp_path: Path):
    path = tmp_path / "legacy.yaml"
    path.write_text(
        "income:\n  salary_liquido: 1\n"
        "marcos:\n  nubank_card_last4_ignore: '9999'\n",
        encoding="utf-8",
    )
    cfg = load_financas_config(path)
    assert cfg.marcos.split_card_last4 == ["9999"]


def test_load_financas_config_requires_salary(tmp_path: Path):
    path = tmp_path / "bad.yaml"
    path.write_text("income: {}\n", encoding="utf-8")
    try:
        load_financas_config(path)
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "salary_liquido" in str(exc)
