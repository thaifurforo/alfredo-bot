from pathlib import Path

from alfredo.financas_config import load_financas_config
from alfredo.financas_panel import build_month_snapshot
from alfredo.nubank_fatura import parse_nubank_fatura_text
from alfredo.splitwise_import import apply_splitwise_dedupe, parse_splitwise_csv

ROOT = Path(__file__).resolve().parents[1]


def test_parse_splitwise_csv():
    text = (ROOT / "fixtures" / "financas" / "splitwise_sample.csv").read_text(
        encoding="utf-8"
    )
    items = parse_splitwise_csv(text)
    assert len(items) == 3
    assert items[0].partner_owed == 75.0


def test_apply_splitwise_dedupe_covers_shared_card():
    cfg = load_financas_config(ROOT / "config" / "examples" / "financas.yaml")
    nubank = (ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_nubank_fatura_text(nubank, default_year=2025)
    snap = build_month_snapshot(cfg, txs, year=2025, month=11)
    before = snap["a_receber_partner"]
    sw = parse_splitwise_csv(
        (ROOT / "fixtures" / "financas" / "splitwise_sample.csv").read_text(
            encoding="utf-8"
        )
    )
    after = apply_splitwise_dedupe(snap, sw)
    # Extra 75 + Spot 30 covered; Jantar solto stays aberto
    assert after["splitwise_covered"] == 105.0
    assert after["a_receber_partner"] == round(before - 105.0, 2)
    assert len(after["splitwise_aberto"]) == 1
    assert "Jantar" in after["splitwise_aberto"][0]["description"]
