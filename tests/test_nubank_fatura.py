from datetime import date
from pathlib import Path

from alfredo.nubank_fatura import filter_ignored_card, parse_nubank_fatura_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt"


def test_parse_nubank_fatura_text_lines():
    txs = parse_nubank_fatura_text(FIXTURE.read_text(encoding="utf-8"), default_year=2025)
    assert len(txs) == 6
    spends = [t for t in txs if t.amount < 0]
    assert len(spends) == 5
    assert txs[0].description == "Padaria Central"
    assert txs[0].amount == -28.90
    assert txs[3].card_last4 == "0000"
    assert txs[4].card_tag == "shared-card"
    assert txs[5].amount == 500.0


def test_parse_nubank_csv():
    csv_text = (
        "date,title,amount,card_last4,card_tag\n"
        "2025-11-05,Padaria,-28.90,,\n"
        "2025-11-20,Extra,-150.00,0000,\n"
        "2025-11-22,Spot,-60.00,,shared-card\n"
    )
    txs = parse_nubank_fatura_text(csv_text)
    assert txs[0].date == date(2025, 11, 5)
    assert txs[1].card_last4 == "0000"
    assert txs[2].card_tag == "shared-card"


def test_filter_ignored_card():
    txs = parse_nubank_fatura_text(FIXTURE.read_text(encoding="utf-8"), default_year=2025)
    filtered = filter_ignored_card(txs, "0000")
    assert all(t.card_last4 != "0000" for t in filtered)
