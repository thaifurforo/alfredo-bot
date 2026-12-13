from pathlib import Path

from thai_bot.financas_config import load_financas_config
from thai_bot.financas_panel import build_month_snapshot, render_financas_html, write_panel
from thai_bot.nubank_fatura import parse_nubank_fatura_text

ROOT = Path(__file__).resolve().parents[1]


def test_build_month_snapshot_splits_shared_cards():
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    text = (ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_nubank_fatura_text(text, default_year=2025)
    snap = build_month_snapshot(cfg, txs, year=2025, month=11)
    assert snap["income_total"] == 8000.0
    # padaria 100%; ifood/uber 50%; Extra 5607 50%; thaicos 50%
    expected_var = round(
        28.90 + 64.50 * 0.5 + 22.10 * 0.5 + 150.0 * 0.5 + 60.0 * 0.5, 2
    )
    assert snap["variable_total"] == expected_var
    # Marcos share from variables only (fixas also contribute to a_receber)
    var_marcos = round(64.50 * 0.5 + 22.10 * 0.5 + 150.0 * 0.5 + 60.0 * 0.5, 2)
    fixed_marcos = round((300 + 150 + 100) * 0.5, 2)  # faxina, luz, internet
    assert snap["a_receber_marcos"] == round(var_marcos + fixed_marcos, 2)
    extra = next(g for g in snap["gastos"] if "Extra" in g["description"])
    assert extra["her_share"] == 75.0
    assert extra["marcos_share"] == 75.0
    assert extra["shared_card"] is True
    thaicos = next(g for g in snap["gastos"] if "Spot" in g["description"])
    assert thaicos["her_share"] == 30.0
    assert thaicos["shared_card"] is True
    html = render_financas_html(snap)
    assert "Minhas finanças" in html
    assert "A receber do Marcos" in html


def test_write_panel(tmp_path: Path):
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    snap = build_month_snapshot(cfg, [], year=2025, month=11)
    html = tmp_path / "index.html"
    state = tmp_path / "state.json"
    exc = tmp_path / "exceptions"
    write_panel(snap, html, state, exc, exceptions_root=tmp_path / "queue")
    assert "Minhas finanças" in html.read_text(encoding="utf-8")
    assert "2025-11" in state.read_text(encoding="utf-8")


def test_psicologa_starts_on():
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    before = build_month_snapshot(cfg, [], year=2026, month=11)
    after = build_month_snapshot(cfg, [], year=2026, month=12)
    names_before = [f["name"] for f in before["fixas"]]
    names_after = [f["name"] for f in after["fixas"]]
    assert "psicologa" not in names_before
    assert "psicologa" in names_after
