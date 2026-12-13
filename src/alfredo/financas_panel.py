from __future__ import annotations

import json
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

from alfredo.financas_config import FinancasConfig, FixedExpense
from alfredo.nubank_fatura import Transaction


def _expense_active(expense: FixedExpense, year: int, month: int) -> bool:
    if not expense.starts_on:
        return True
    start = date.fromisoformat(expense.starts_on)
    return date(year, month, 1) >= date(start.year, start.month, 1)


def _is_split_desc(desc: str, config: FinancasConfig) -> bool:
    low = desc.casefold()
    for pat in config.split_patterns:
        if pat.casefold() in low:
            return True
    for exp in config.fixed_expenses:
        if exp.split_with_partner and exp.name.casefold() in low:
            return True
    return False


def _is_shared_card(tx: Transaction, config: FinancasConfig) -> bool:
    """Partner shared cards: always 50/50; owner pays the bill, partner owes half."""
    if tx.card_last4 and tx.card_last4 in config.partner.split_card_last4:
        return True
    tag = (tx.card_tag or "").casefold()
    if tag and tag in config.partner.split_card_tags:
        return True
    low = tx.description.casefold()
    for t in config.partner.split_card_tags:
        if t and t in low:
            return True
    return False


def _should_split(tx: Transaction, config: FinancasConfig) -> bool:
    return _is_shared_card(tx, config) or _is_split_desc(tx.description, config)


def build_month_snapshot(
    config: FinancasConfig,
    transactions: list[Transaction],
    *,
    year: int,
    month: int,
) -> dict:
    month_txs = [
        t for t in transactions if t.date.year == year and t.date.month == month
    ]

    duvidas: list[dict] = []
    for raw in month_txs:
        if raw.amount == 0:
            duvidas.append(
                {
                    "kind": "zero_amount",
                    "description": raw.description,
                    "date": raw.date.isoformat(),
                }
            )

    spends = [t for t in month_txs if t.amount < 0]
    credits = [t for t in month_txs if t.amount > 0]
    ratio = config.partner.default_split_ratio

    gastos = []
    variable_total = 0.0
    a_receber = 0.0
    for t in spends:
        split = _should_split(t, config)
        total = abs(t.amount)
        her_share = total * (ratio if split else 1.0)
        partner_share = total - her_share if split else 0.0
        variable_total += her_share
        a_receber += partner_share
        gastos.append(
            {
                "date": t.date.isoformat(),
                "description": t.description,
                "amount": round(total, 2),
                "her_share": round(her_share, 2),
                "partner_share": round(partner_share, 2),
                "split_with_partner": split,
                "shared_card": _is_shared_card(t, config),
                "card_last4": t.card_last4,
                "card_tag": t.card_tag,
                "source": t.source,
            }
        )

    fixed_items = []
    fixed_total = 0.0
    for exp in config.fixed_expenses:
        if exp.cadence != "monthly":
            duvidas.append({"kind": "unsupported_cadence", "name": exp.name})
            continue
        if not _expense_active(exp, year, month):
            continue
        her = exp.amount * (ratio if exp.split_with_partner else 1.0)
        partner_part = exp.amount - her if exp.split_with_partner else 0.0
        fixed_total += her
        a_receber += partner_part
        fixed_items.append(
            {
                "name": exp.name,
                "amount": exp.amount,
                "her_share": round(her, 2),
                "partner_share": round(partner_part, 2),
                "split_with_partner": exp.split_with_partner,
            }
        )

    renda = [
        {"name": "salário líquido", "amount": config.income.salary_liquido},
    ]
    if month == 12 and config.income.decimo_terceiro:
        renda.append({"name": "13º", "amount": config.income.decimo_terceiro})
    if month == 3 and config.income.bonus_marco:
        renda.append({"name": "bônus março", "amount": config.income.bonus_marco})
    for c in credits:
        if re_small_pix(c.description):
            duvidas.append(
                {
                    "kind": "pix_streaming_rateio",
                    "description": c.description,
                    "amount": c.amount,
                    "note": "Pix pequeno = rateio streaming, não renda",
                }
            )
            continue
        if _is_card_payment(c.description):
            continue
        renda.append({"name": c.description, "amount": c.amount})

    income_total = sum(float(r["amount"]) for r in renda)
    caixinhas = [
        {
            "name": c.name,
            "monthly_amount": c.monthly_amount,
            "rule": c.rule,
        }
        for c in config.caixinhas
    ]
    caixinhas_total = sum(c["monthly_amount"] for c in caixinhas)

    next_year, next_month = _next_month(year, month)
    previsao = _forecast(config, next_year, next_month)

    return {
        "year": year,
        "month": month,
        "income_total": round(income_total, 2),
        "fixed_total": round(fixed_total, 2),
        "variable_total": round(variable_total, 2),
        "caixinhas_total": round(caixinhas_total, 2),
        "a_receber_partner": round(a_receber, 2),
        "gastos": gastos,
        "fixas": fixed_items,
        "renda": renda,
        "caixinhas": caixinhas,
        "previsao_proximo": previsao,
        "duvidas": duvidas,
        "splitwise_covered": 0.0,
        "splitwise_aberto": [],
        "sources": sorted({t.source for t in month_txs}),
        "partner_name": config.partner.name,
    }


def re_small_pix(description: str) -> bool:
    return "pix" in description.casefold()


def _is_card_payment(description: str) -> bool:
    low = description.casefold()
    return "pagamento" in low or "payment" in low


def _next_month(year: int, month: int) -> tuple[int, int]:
    if month == 12:
        return year + 1, 1
    return year, month + 1


def _forecast(config: FinancasConfig, year: int, month: int) -> dict:
    ratio = config.partner.default_split_ratio
    fixed_total = 0.0
    a_receber = 0.0
    for exp in config.fixed_expenses:
        if exp.cadence != "monthly":
            continue
        if not _expense_active(exp, year, month):
            continue
        her = exp.amount * (ratio if exp.split_with_partner else 1.0)
        fixed_total += her
        if exp.split_with_partner:
            a_receber += exp.amount - her
    renda = [{"name": "salário líquido", "amount": config.income.salary_liquido}]
    if month == 12 and config.income.decimo_terceiro:
        renda.append({"name": "13º", "amount": config.income.decimo_terceiro})
    if month == 3 and config.income.bonus_marco:
        renda.append({"name": "bônus março", "amount": config.income.bonus_marco})
    caixinhas_total = sum(c.monthly_amount for c in config.caixinhas)
    return {
        "year": year,
        "month": month,
        "income_total": round(sum(r["amount"] for r in renda), 2),
        "fixed_total": round(fixed_total, 2),
        "variable_total": 0.0,
        "caixinhas_total": round(caixinhas_total, 2),
        "a_receber_partner": round(a_receber, 2),
        "renda": renda,
        "note": "previsão sem fatura variável ainda; Splitwise ainda não cruzado",
    }


def render_financas_html(snapshot: dict) -> str:
    y, m = snapshot["year"], snapshot["month"]
    title = "Minhas finanças: gastos, renda e caixinhas"
    prev = snapshot.get("previsao_proximo") or {}
    partner = snapshot.get("partner_name") or "Partner"
    a_receber = float(snapshot.get("a_receber_partner") or 0)

    def rows(items: list[dict], cols: list[tuple[str, str]]) -> str:
        if not items:
            return "<tr><td colspan='99'>—</td></tr>"
        parts = []
        for item in items:
            cells = "".join(
                f"<td>{escape(str(item.get(key, '')))}</td>" for key, _ in cols
            )
            parts.append(f"<tr>{cells}</tr>")
        return "\n".join(parts)

    duvidas_ol = ""
    for i, d in enumerate(snapshot.get("duvidas") or [], start=1):
        duvidas_ol += f"<li>{i}. {escape(json.dumps(d, ensure_ascii=False))}</li>\n"

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{escape(title)}</title>
<style>
body {{ font-family: Georgia, serif; margin: 1.5rem; color: #1a1a1a; background: #f7f3ee; }}
h1 {{ font-size: 1.6rem; }}
h2 {{ font-size: 1.15rem; margin-top: 1.5rem; }}
table {{ border-collapse: collapse; width: 100%; max-width: 48rem; background: #fff; }}
th, td {{ border: 1px solid #ddd; padding: 0.4rem 0.55rem; text-align: left; }}
th {{ background: #efe8df; }}
.meta {{ color: #555; }}
</style>
</head>
<body>
<h1>{escape(title)}</h1>
<p class="meta">Competência {m:02d}/{y} · atualizado {escape(snapshot.get("updated_at") or "")}</p>

<h2>Resumo do mês</h2>
<ul>
<li>Renda: R$ {snapshot["income_total"]:.2f}</li>
<li>Fixas (sua parte): R$ {snapshot["fixed_total"]:.2f}</li>
<li>Variáveis (sua parte): R$ {snapshot["variable_total"]:.2f}</li>
<li>Caixinhas: R$ {snapshot["caixinhas_total"]:.2f}</li>
<li>A receber de {escape(partner)}: R$ {a_receber:.2f}</li>
<li>Splitwise já coberto: R$ {float(snapshot.get("splitwise_covered") or 0):.2f}</li>
<li>Fontes: {escape(", ".join(snapshot.get("sources") or []) or "—")}</li>
</ul>
<p class="meta">Cartões compartilhados e itens 50/50: você paga o total; a metade de {escape(partner)} entra em “a receber”, menos o que já está no Splitwise.</p>

<h2>Renda</h2>
<table>
<thead><tr><th>Nome</th><th>Valor</th></tr></thead>
<tbody>
{rows(snapshot.get("renda") or [], [("name", ""), ("amount", "")])}
</tbody>
</table>

<h2>Despesas fixas</h2>
<table>
<thead><tr><th>Nome</th><th>Valor</th><th>Sua parte</th><th>{escape(partner)}</th><th>50/50</th></tr></thead>
<tbody>
{rows(snapshot.get("fixas") or [], [("name", ""), ("amount", ""), ("her_share", ""), ("partner_share", ""), ("split_with_partner", "")])}
</tbody>
</table>

<h2>Gastos variáveis</h2>
<table>
<thead><tr><th>Data</th><th>Fonte</th><th>Descrição</th><th>Valor</th><th>Sua parte</th><th>{escape(partner)}</th><th>50/50</th></tr></thead>
<tbody>
{rows(snapshot.get("gastos") or [], [("date", ""), ("source", ""), ("description", ""), ("amount", ""), ("her_share", ""), ("partner_share", ""), ("split_with_partner", "")])}
</tbody>
</table>

<h2>Splitwise em aberto (não casado com fatura)</h2>
<table>
<thead><tr><th>Data</th><th>Descrição</th><th>{escape(partner)} deve</th></tr></thead>
<tbody>
{rows(snapshot.get("splitwise_aberto") or [], [("date", ""), ("description", ""), ("partner_owed", "")])}
</tbody>
</table>

<h2>Caixinhas</h2>
<table>
<thead><tr><th>Nome</th><th>Mensal</th><th>Regra</th></tr></thead>
<tbody>
{rows(snapshot.get("caixinhas") or [], [("name", ""), ("monthly_amount", ""), ("rule", "")])}
</tbody>
</table>

<h2>Previsão {prev.get("month", 0):02d}/{prev.get("year", 0)}</h2>
<ul>
<li>Renda: R$ {float(prev.get("income_total") or 0):.2f}</li>
<li>Fixas: R$ {float(prev.get("fixed_total") or 0):.2f}</li>
<li>Caixinhas: R$ {float(prev.get("caixinhas_total") or 0):.2f}</li>
<li>A receber de {escape(partner)} (fixas): R$ {float(prev.get("a_receber_partner") or 0):.2f}</li>
<li>{escape(str(prev.get("note") or ""))}</li>
</ul>

<h2>Dúvidas</h2>
<ol>
{duvidas_ol or "<li>Nenhuma</li>"}
</ol>
</body>
</html>
"""


def write_panel(
    snapshot: dict,
    html_path: Path,
    state_path: Path,
    exceptions_dir: Path,
    *,
    exceptions_root: Path | None = None,
) -> None:
    from alfredo.exceptions_queue import write_many

    snap = dict(snapshot)
    snap["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    html_path = Path(html_path)
    state_path = Path(state_path)
    exceptions_dir = Path(exceptions_dir)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    exceptions_dir.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_financas_html(snap), encoding="utf-8")
    state_path.write_text(
        json.dumps(
            {
                "month": f"{snap['year']:04d}-{snap['month']:02d}",
                "updated_at": snap["updated_at"],
                "income_total": snap["income_total"],
                "fixed_total": snap["fixed_total"],
                "variable_total": snap["variable_total"],
                "a_receber_partner": snap.get("a_receber_partner", 0),
                "duvidas_count": len(snap.get("duvidas") or []),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    duvidas = list(snap.get("duvidas") or [])
    for i, d in enumerate(duvidas, start=1):
        (exceptions_dir / f"duvida-{i:03d}.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    # Unified M7 queue (sanitized); skip if empty
    if duvidas:
        write_many(
            "financas",
            [
                {
                    "kind": str(d.get("kind") or "duvida"),
                    "summary": str(
                        d.get("description")
                        or d.get("name")
                        or d.get("error")
                        or d.get("kind")
                        or "dúvida financas"
                    ),
                    **{k: v for k, v in d.items() if k not in ("kind",)},
                }
                for d in duvidas
            ],
            root=exceptions_root,
        )


def month_bounds_today(today: date | None = None) -> tuple[int, int]:
    today = today or date.today()
    return today.year, today.month
