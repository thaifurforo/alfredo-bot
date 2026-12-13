from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime

from thai_bot.nubank_fatura import Transaction, _parse_br_amount

_LINE_RE = re.compile(
    r"(?P<day>\d{1,2})/(?P<mon>\d{1,2})(?:/(?P<year>\d{2,4}))?\s+"
    r"(?P<desc>.+?)\s+"
    r"(?P<minus>-\s*)?R\$\s*(?P<amount>\d+[.,]\d{2})",
    re.IGNORECASE,
)


def parse_itau_fatura_text(
    text: str, *, default_year: int | None = None
) -> list[Transaction]:
    text = text.strip()
    if not text:
        return []
    if _looks_like_csv(text):
        return _parse_csv(text)
    year = default_year or date.today().year
    out: list[Transaction] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE_RE.search(line)
        if not m:
            continue
        mon = int(m.group("mon"))
        day = int(m.group("day"))
        y_raw = m.group("year")
        y = year
        if y_raw:
            y = int(y_raw)
            if y < 100:
                y += 2000
        abs_amount = _parse_br_amount(m.group("amount"))
        desc = m.group("desc").strip()
        if m.group("minus") or re.search(r"-\s*R\$", line, re.I):
            amount = -abs_amount
        elif re.search(r"pagamento|cr[eé]dito", desc, re.I):
            amount = abs_amount
        else:
            amount = -abs_amount
        out.append(
            Transaction(
                date=date(y, mon, day),
                description=desc,
                amount=amount,
                source="itau",
            )
        )
    return out


def _looks_like_csv(text: str) -> bool:
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    lower = first.lower()
    return "," in first and "date" in lower and "amount" in lower


def _parse_csv(text: str) -> list[Transaction]:
    reader = csv.DictReader(io.StringIO(text))
    out: list[Transaction] = []
    for row in reader:
        raw_date = (row.get("date") or "").strip()
        desc = (row.get("title") or row.get("description") or "").strip()
        raw_amount = (row.get("amount") or "0").strip().replace(",", ".")
        dt = datetime.strptime(raw_date, "%Y-%m-%d").date()
        out.append(
            Transaction(
                date=dt,
                description=desc,
                amount=float(raw_amount),
                source="itau",
            )
        )
    return out
