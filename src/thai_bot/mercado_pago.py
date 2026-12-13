from __future__ import annotations

import re
from datetime import date, datetime

from thai_bot.nubank_fatura import Transaction, _parse_br_amount

_AMOUNT_RE = re.compile(r"R\$\s*(\d+[.,]\d{2})", re.IGNORECASE)
_DATE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{2,4})")
_TITLE_RE = re.compile(
    r"(?:compra|pagamento|pedido)\s*[:\-]?\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


def parse_mercado_pago_text(
    text: str, *, default_year: int | None = None, default_date: date | None = None
) -> list[Transaction]:
    """Parse Mercado Pago / ML order confirmation snippets into spends."""
    text = text.strip()
    if not text:
        return []
    year = default_year or date.today().year
    amounts = [_parse_br_amount(m.group(1)) for m in _AMOUNT_RE.finditer(text)]
    if not amounts:
        return []
    dmatch = _DATE_RE.search(text)
    if dmatch:
        d, m, y = int(dmatch.group(1)), int(dmatch.group(2)), int(dmatch.group(3))
        if y < 100:
            y += 2000
        tx_date = date(y, m, d)
    elif default_date is not None:
        tx_date = default_date
    else:
        tx_date = date(year, 1, 1)

    titles = [t.group(1).strip() for t in _TITLE_RE.finditer(text)]
    out: list[Transaction] = []
    for i, amount in enumerate(amounts):
        desc = titles[i] if i < len(titles) else f"Mercado Pago #{i + 1}"
        # Drop very short noise titles
        if len(desc) < 2:
            desc = f"Mercado Pago #{i + 1}"
        out.append(
            Transaction(
                date=tx_date,
                description=desc[:120],
                amount=-abs(amount),
                source="mercado_pago",
            )
        )
    return out


def parse_mercado_pago_csv_line(line: str) -> Transaction | None:
    """Optional single CSV: YYYY-MM-DD,description,amount"""
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 3:
        return None
    try:
        dt = datetime.strptime(parts[0], "%Y-%m-%d").date()
        amount = float(parts[2].replace(",", "."))
    except ValueError:
        return None
    return Transaction(
        date=dt,
        description=parts[1],
        amount=-abs(amount) if amount > 0 else amount,
        source="mercado_pago",
    )
