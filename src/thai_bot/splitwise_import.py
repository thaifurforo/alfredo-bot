from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class SplitwiseExpense:
    date: date
    description: str
    cost: float
    marcos_owed: float


def parse_splitwise_csv(text: str, *, marcos_name: str = "Marcos") -> list[SplitwiseExpense]:
    """
    Parse a Splitwise CSV export.

    Accepts standard-ish export columns or simplified:
    date,description,cost,marcos_owed
    """
    text = text.strip()
    if not text:
        return []
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []

    field_map = {f.casefold().strip(): f for f in reader.fieldnames}
    date_key = _pick(field_map, ("date",))
    desc_key = _pick(field_map, ("description", "desc", "title"))
    cost_key = _pick(field_map, ("cost", "amount", "total"))
    marcos_key = _pick(
        field_map,
        (
            "marcos_owed",
            f"{marcos_name.casefold()} owed",
            marcos_name.casefold(),
            f"{marcos_name.casefold()} owe",
        ),
    )
    # Also accept any column that equals marcos name
    if marcos_key is None:
        for fk, orig in field_map.items():
            if marcos_name.casefold() in fk and "owed by" not in fk:
                marcos_key = orig
                break

    out: list[SplitwiseExpense] = []
    for row in reader:
        if not date_key:
            continue
        raw_date = (row.get(date_key) or "").strip()
        if not raw_date:
            continue
        desc = (row.get(desc_key) or "").strip() if desc_key else ""
        cost = _to_float(row.get(cost_key) if cost_key else "0")
        if marcos_key and (row.get(marcos_key) not in (None, "")):
            marcos_owed = _to_float(row.get(marcos_key))
        else:
            marcos_owed = round(abs(cost) * 0.5, 2)
        try:
            dt = _parse_date(raw_date)
        except ValueError:
            continue
        out.append(
            SplitwiseExpense(
                date=dt,
                description=desc,
                cost=abs(cost),
                marcos_owed=abs(marcos_owed),
            )
        )
    return out


def apply_splitwise_dedupe(snapshot: dict, expenses: list[SplitwiseExpense]) -> dict:
    """
    Reduce a_receber_marcos when a gasto already appears in Splitwise.

    Marks matching gastos with covered_by_splitwise=True.
    Leaves unmatched Splitwise items listed under splitwise_aberto.
    """
    snap = dict(snapshot)
    gastos = [dict(g) for g in (snap.get("gastos") or [])]
    used: set[int] = set()
    covered_total = 0.0

    for g in gastos:
        if not g.get("split_with_marcos"):
            continue
        marcos_share = float(g.get("marcos_share") or 0)
        if marcos_share <= 0:
            continue
        g_date = date.fromisoformat(str(g["date"]))
        match_idx = _find_match(
            g_date, str(g.get("description") or ""), marcos_share, expenses, used
        )
        if match_idx is None:
            continue
        used.add(match_idx)
        g["covered_by_splitwise"] = True
        covered_total += marcos_share
        g["marcos_share"] = 0.0

    a_receber = float(snap.get("a_receber_marcos") or 0) - covered_total
    snap["gastos"] = gastos
    snap["a_receber_marcos"] = round(max(0.0, a_receber), 2)
    snap["splitwise_covered"] = round(covered_total, 2)
    snap["splitwise_aberto"] = [
        {
            "date": e.date.isoformat(),
            "description": e.description,
            "marcos_owed": e.marcos_owed,
        }
        for i, e in enumerate(expenses)
        if i not in used and e.marcos_owed > 0
    ]
    return snap


def _pick(field_map: dict[str, str], names: tuple[str, ...]) -> str | None:
    for name in names:
        if name in field_map:
            return field_map[name]
    return None


def _find_match(
    g_date: date,
    desc: str,
    marcos_share: float,
    expenses: list[SplitwiseExpense],
    used: set[int],
) -> int | None:
    best: int | None = None
    best_score = 0.0
    for i, e in enumerate(expenses):
        if i in used:
            continue
        if abs((e.date - g_date).days) > 2:
            continue
        amount_ok = (
            abs(e.marcos_owed - marcos_share) <= 0.05
            or abs(e.cost - marcos_share * 2) <= 0.05
            or abs(e.cost - marcos_share) <= 0.05
        )
        if not amount_ok:
            continue
        score = _token_overlap(desc, e.description) + 1.0
        if score > best_score:
            best_score = score
            best = i
    return best


def _token_overlap(a: str, b: str) -> float:
    ta = set(re.findall(r"[a-z0-9]+", a.casefold()))
    tb = set(re.findall(r"[a-z0-9]+", b.casefold()))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta | tb), 1)


def _to_float(raw: str | None) -> float:
    s = (raw or "0").strip().replace("R$", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_date(raw: str) -> date:
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(raw)
