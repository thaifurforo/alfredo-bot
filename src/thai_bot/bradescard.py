from __future__ import annotations

import io
import re
from datetime import date

from thai_bot.nubank_fatura import Transaction, _parse_br_amount

_LINE_RE = re.compile(
    r"(?P<day>\d{1,2})/(?P<mon>\d{1,2})\s+"
    r"(?P<desc>.+?)\s+"
    r"(?P<minus>-\s*)?R\$\s*(?P<amount>\d+[.,]\d{2})",
    re.IGNORECASE,
)


class BradescardPasswordError(Exception):
    """PDF unlock failed. Message must never include the password."""


def extract_pdf_text(data: bytes, password: str | None = None) -> str:
    """Decrypt (if needed) and extract text. Never include password in exceptions."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pypdf is required for Bradescard PDF parsing") from exc

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        if not password:
            raise BradescardPasswordError("Bradescard PDF is encrypted; set BRADESCARD_PDF_PASSWORD")
        ok = reader.decrypt(password)
        if ok == 0:
            raise BradescardPasswordError("Bradescard PDF password rejected")
    parts: list[str] = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


def parse_bradescard_text(
    text: str, *, default_year: int | None = None
) -> list[Transaction]:
    text = text.strip()
    if not text:
        return []
    year = default_year or date.today().year
    out: list[Transaction] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE_RE.search(line)
        if not m:
            continue
        day = int(m.group("day"))
        mon = int(m.group("mon"))
        abs_amount = _parse_br_amount(m.group("amount"))
        desc = m.group("desc").strip()
        if m.group("minus") or re.search(r"-\s*R\$", line, re.I):
            amount = -abs_amount
        else:
            amount = -abs_amount
        out.append(
            Transaction(
                date=date(year, mon, day),
                description=desc,
                amount=amount,
                source="bradescard",
            )
        )
    return out


def parse_bradescard_pdf(
    data: bytes, password: str | None = None, *, default_year: int | None = None
) -> list[Transaction]:
    text = extract_pdf_text(data, password)
    return parse_bradescard_text(text, default_year=default_year)
