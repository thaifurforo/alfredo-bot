from __future__ import annotations

import os
from pathlib import Path

from thai_bot.bradescard import BradescardPasswordError, parse_bradescard_pdf, parse_bradescard_text
from thai_bot.financas_config import FinancasConfig
from thai_bot.itau_fatura import parse_itau_fatura_text
from thai_bot.mercado_pago import parse_mercado_pago_text
from thai_bot.nubank_fatura import Transaction, parse_nubank_fatura_text
from thai_bot.splitwise_import import SplitwiseExpense, parse_splitwise_csv


def collect_financas_transactions(
    *,
    cfg: FinancasConfig,
    year: int,
    texts: dict[str, str] | None = None,
    pdfs: dict[str, bytes] | None = None,
    bradescard_password: str | None = None,
) -> tuple[list[Transaction], list[dict]]:
    """
    Build transaction list from injected texts/pdfs (tests) or empty.

    Live Gmail fetch is done by the job before calling this with `texts`.
    Returns (transactions, errors) — errors never include secrets.
    """
    texts = texts or {}
    pdfs = pdfs or {}
    errors: list[dict] = []
    txs: list[Transaction] = []

    if "nubank" in texts:
        txs.extend(parse_nubank_fatura_text(texts["nubank"], default_year=year))

    if cfg.itau.enabled and "itau" in texts:
        txs.extend(parse_itau_fatura_text(texts["itau"], default_year=year))

    if cfg.bradescard.enabled:
        if "bradescard_pdf" in pdfs:
            password = bradescard_password
            if password is None:
                password = os.environ.get("BRADESCARD_PDF_PASSWORD") or None
            try:
                txs.extend(
                    parse_bradescard_pdf(
                        pdfs["bradescard_pdf"], password, default_year=year
                    )
                )
            except BradescardPasswordError as exc:
                errors.append({"kind": "bradescard_pdf", "error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                errors.append({"kind": "bradescard_pdf", "error": type(exc).__name__})
        elif "bradescard" in texts:
            txs.extend(parse_bradescard_text(texts["bradescard"], default_year=year))

    if cfg.mercado_pago.enabled and "mercado_pago" in texts:
        txs.extend(parse_mercado_pago_text(texts["mercado_pago"], default_year=year))

    return txs, errors


def load_splitwise_expenses(
    cfg: FinancasConfig, *, text: str | None = None, path: Path | None = None
) -> list[SplitwiseExpense]:
    if not cfg.splitwise.enabled:
        return []
    if text is not None:
        return parse_splitwise_csv(text, marcos_name=cfg.splitwise.marcos_name)
    export = Path(path) if path is not None else Path(cfg.splitwise.export_path)
    if not export.is_file():
        return []
    return parse_splitwise_csv(
        export.read_text(encoding="utf-8"), marcos_name=cfg.splitwise.marcos_name
    )
