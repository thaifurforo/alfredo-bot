from pathlib import Path

from alfredo.financas_config import load_financas_config
from alfredo.financas_sources import collect_financas_transactions

ROOT = Path(__file__).resolve().parents[1]


def test_collect_multi_source():
    cfg = load_financas_config(ROOT / "config" / "examples" / "financas.yaml")
    texts = {
        "nubank": (ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt").read_text(
            encoding="utf-8"
        ),
        "itau": (ROOT / "fixtures" / "financas" / "itau_fatura_sample.txt").read_text(
            encoding="utf-8"
        ),
        "bradescard": (
            ROOT / "fixtures" / "financas" / "bradescard_sample.txt"
        ).read_text(encoding="utf-8"),
        "mercado_pago": (
            ROOT / "fixtures" / "financas" / "mercado_pago_sample.txt"
        ).read_text(encoding="utf-8"),
    }
    txs, errors = collect_financas_transactions(cfg=cfg, year=2025, texts=texts)
    assert not errors
    sources = {t.source for t in txs}
    assert sources >= {"nubank", "itau", "bradescard", "mercado_pago"}
