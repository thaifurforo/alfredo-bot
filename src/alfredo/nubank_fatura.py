from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime

# Convention: negative amount = spend; positive = payment/credit.

_MONTHS_PT = {
    "jan": 1,
    "fev": 2,
    "mar": 3,
    "abr": 4,
    "mai": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "out": 10,
    "nov": 11,
    "dez": 12,
}

_LINE_RE = re.compile(
    r"(?P<day>\d{1,2})\s+(?P<mon>[A-Za-zçÇ]{3})\s+"
    r"(?P<desc>.+?)\s+"
    r"(?P<minus>-\s*)?R\$\s*(?P<amount>\d+[.,]\d{2})"
    r"(?:\s+cartao\s+(?P<card>\d{4}|[A-Za-z][\w-]*))?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Transaction:
    date: date
    description: str
    amount: float
    card_last4: str | None = None
    card_tag: str | None = None
    source: str = "nubank"


def parse_nubank_fatura_text(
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
        mon = _MONTHS_PT.get(m.group("mon").lower()[:3])
        if mon is None:
            continue
        day = int(m.group("day"))
        abs_amount = _parse_br_amount(m.group("amount"))
        desc = m.group("desc").strip()
        if m.group("minus") or re.search(r"-\s*R\$", line, re.I):
            amount = -abs_amount
        elif re.search(r"pagamento|cr[eé]dito", desc, re.I):
            amount = abs_amount
        else:
            amount = -abs_amount
        last4, tag = _card_fields(m.group("card"))
        out.append(
            Transaction(
                date=date(year, mon, day),
                description=desc,
                amount=amount,
                card_last4=last4,
                card_tag=tag,
                source="nubank",
            )
        )
    return out


def filter_ignored_card(txs: list[Transaction], last4: str) -> list[Transaction]:
    """Legacy helper: drop txs with this last4. Prefer shared-card split in panel."""
    last4 = (last4 or "").strip()
    if not last4:
        return list(txs)
    return [t for t in txs if (t.card_last4 or "") != last4]


def _card_fields(raw: str | None) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    raw = raw.strip()
    if raw.isdigit() and len(raw) == 4:
        return raw, None
    return None, raw.casefold()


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
        last4 = (row.get("card_last4") or row.get("last4") or "").strip() or None
        tag = (row.get("card_tag") or "").strip().casefold() or None
        if last4 and not last4.isdigit():
            tag = last4.casefold()
            last4 = None
        dt = datetime.strptime(raw_date, "%Y-%m-%d").date()
        amount = float(raw_amount)
        out.append(
            Transaction(
                date=dt,
                description=desc,
                amount=amount,
                card_last4=last4,
                card_tag=tag,
                source="nubank",
            )
        )
    return out


def _parse_br_amount(raw: str) -> float:
    raw = raw.strip()
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    return float(raw)
