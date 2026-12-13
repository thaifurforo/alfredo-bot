from pathlib import Path

from thai_bot.itau_fatura import parse_itau_fatura_text

ROOT = Path(__file__).resolve().parents[1]


def test_parse_itau_fatura():
    text = (ROOT / "fixtures" / "financas" / "itau_fatura_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_itau_fatura_text(text)
    assert len(txs) == 2
    assert txs[0].source == "itau"
    assert txs[0].amount == -45.90
    assert txs[1].date.month == 11
