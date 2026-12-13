from pathlib import Path

from thai_bot.financas_config import load_financas_config
from thai_bot.financas_panel import build_month_snapshot, render_financas_html, write_panel
from thai_bot.nubank_fatura import parse_nubank_fatura_text

ROOT = Path(__file__).resolve().parents[1]


def test_build_month_snapshot_ignores_marcos_card_and_splits():
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    text = (ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_nubank_fatura_text(text, default_year=2025)
    snap = build_month_snapshot(cfg, txs, year=2025, month=11)
    assert snap["income_total"] == 8000.0
    # Extra cartao 5607 ignored; ifood/uber half; padaria full
    assert snap["variable_total"] == round(28.90 + 64.50 * 0.5 + 22.10 * 0.5, 2)
    assert any(g["description"] == "Padaria Central" for g in snap["gastos"])
    assert not any("Extra" in g["description"] for g in snap["gastos"])
    assert snap["previsao_proximo"]["month"] == 12
    assert "Minhas finanças" in render_financas_html(snap)


def test_write_panel(tmp_path: Path):
    cfg = load_financas_config(ROOT / "config" / "financas.yaml")
    snap = build_month_snapshot(cfg, [], year=2025, month=11)
    html = tmp_path / "index.html"
    state = tmp_path / "state.json"
    exc = tmp_path / "exceptions"
    write_panel(snap, html, state, exc)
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
