from pathlib import Path

from thai_bot.mercado_pago import parse_mercado_pago_text

ROOT = Path(__file__).resolve().parents[1]


def test_parse_mercado_pago_text():
    text = (ROOT / "fixtures" / "financas" / "mercado_pago_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_mercado_pago_text(text)
    assert len(txs) >= 2
    assert all(t.source == "mercado_pago" for t in txs)
    assert all(t.amount < 0 for t in txs)
