from __future__ import annotations

import re
from urllib.parse import urlparse, urlunparse

_DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")


def to_pdf_url(html_print_url: str) -> str:
    """Replace notaprint.aspx with notaprintpdf.aspx, keeping query params."""
    parsed = urlparse(html_print_url.strip())
    path = parsed.path.replace("notaprint.aspx", "notaprintpdf.aspx")
    if "notaprintpdf.aspx" not in path and path.endswith("notaprint.aspx"):
        path = path[: -len("notaprint.aspx")] + "notaprintpdf.aspx"
    # Also handle case-insensitive / alternate casing in the raw string
    if "notaprintpdf.aspx" not in path.lower():
        lowered = html_print_url.replace("notaprint.aspx", "notaprintpdf.aspx")
        lowered = lowered.replace("NotaPrint.aspx", "notaprintpdf.aspx")
        return lowered
    return urlunparse(parsed._replace(path=path))


def parse_atendimento_competencias(text: str) -> list[tuple[int, int]]:
    """Return unique (year, month) pairs from atendimento dates, sorted."""
    found: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for match in _DATE_RE.finditer(text or ""):
        day_s, month_s, year_s = match.groups()
        year, month = int(year_s), int(month_s)
        if not (1 <= month <= 12):
            continue
        key = (year, month)
        if key not in seen:
            seen.add(key)
            found.append(key)
    return found


def session_count_from_amount(amount_reais: float, price: float = 150.0) -> int | None:
    if price <= 0:
        return None
    sessions = amount_reais / price
    if abs(sessions - round(sessions)) > 1e-6:
        return None
    count = int(round(sessions))
    return count if count > 0 else None


def validate_amount(
    amount_reais: float, expected_sessions: int | None, price: float = 150.0
) -> bool:
    if expected_sessions is None:
        return session_count_from_amount(amount_reais, price) is not None
    return abs(amount_reais - expected_sessions * price) < 1e-6
