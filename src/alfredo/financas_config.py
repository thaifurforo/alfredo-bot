from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from alfredo.config_paths import resolve_config_file


@dataclass(frozen=True)
class Income:
    salary_liquido: float
    decimo_terceiro: float = 0.0
    bonus_marco: float = 0.0


@dataclass(frozen=True)
class FixedExpense:
    name: str
    amount: float
    cadence: str = "monthly"
    split_with_partner: bool = False
    starts_on: str | None = None


@dataclass(frozen=True)
class Caixinha:
    name: str
    monthly_amount: float
    rule: str = ""


@dataclass(frozen=True)
class PartnerRules:
    """Shared cards: owner share in gastos; partner share in a_receber (owner pays the bill)."""

    name: str = "Partner"
    split_card_last4: list[str] = field(default_factory=list)
    split_card_tags: list[str] = field(default_factory=list)
    default_split_ratio: float = 0.5


@dataclass(frozen=True)
class NubankSource:
    gmail_query: str = "from:nubank subject:fatura newer_than:45d"
    lookback_days: int = 45


@dataclass(frozen=True)
class GmailSource:
    gmail_query: str
    enabled: bool = True


@dataclass(frozen=True)
class SplitwiseConfig:
    export_path: str = "data/financas/splitwise_export.csv"
    partner_name: str = "Partner"
    enabled: bool = True


@dataclass(frozen=True)
class FinancasConfig:
    income: Income
    fixed_expenses: list[FixedExpense] = field(default_factory=list)
    caixinhas: list[Caixinha] = field(default_factory=list)
    partner: PartnerRules = field(default_factory=PartnerRules)
    nubank: NubankSource = field(default_factory=NubankSource)
    itau: GmailSource = field(
        default_factory=lambda: GmailSource(
            gmail_query="from:itau subject:fatura newer_than:45d"
        )
    )
    bradescard: GmailSource = field(
        default_factory=lambda: GmailSource(
            gmail_query="from:bradescard OR subject:bradescard newer_than:45d"
        )
    )
    mercado_pago: GmailSource = field(
        default_factory=lambda: GmailSource(
            gmail_query="from:mercadopago OR from:mercadolivre newer_than:45d"
        )
    )
    splitwise: SplitwiseConfig = field(default_factory=SplitwiseConfig)
    split_patterns: list[str] = field(default_factory=list)


def load_financas_config(path: Path | None = None) -> FinancasConfig:
    cfg_path = resolve_config_file("financas.yaml", path)
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    income_raw = raw.get("income") or {}
    if "salary_liquido" not in income_raw:
        raise ValueError("financas config requires income.salary_liquido")
    income = Income(
        salary_liquido=float(income_raw["salary_liquido"]),
        decimo_terceiro=float(income_raw.get("decimo_terceiro", 0) or 0),
        bonus_marco=float(income_raw.get("bonus_marco", 0) or 0),
    )
    fixed: list[FixedExpense] = []
    for item in raw.get("fixed_expenses") or []:
        split = bool(
            item.get("split_with_partner", item.get("split_with_marcos", False))
        )
        fixed.append(
            FixedExpense(
                name=str(item["name"]),
                amount=float(item["amount"]),
                cadence=str(item.get("cadence", "monthly")),
                split_with_partner=split,
                starts_on=(str(item["starts_on"]) if item.get("starts_on") else None),
            )
        )
    caixinhas = [
        Caixinha(
            name=str(c["name"]),
            monthly_amount=float(c["monthly_amount"]),
            rule=str(c.get("rule", "")),
        )
        for c in (raw.get("caixinhas") or [])
    ]
    partner_raw = raw.get("partner") or raw.get("marcos") or {}
    partner = _load_partner(partner_raw)
    nubank_raw = raw.get("nubank") or {}
    nubank = NubankSource(
        gmail_query=str(
            nubank_raw.get(
                "gmail_query", "from:nubank subject:fatura newer_than:45d"
            )
        ),
        lookback_days=int(nubank_raw.get("lookback_days", 45)),
    )
    patterns = [str(p) for p in (raw.get("split_patterns") or [])]
    return FinancasConfig(
        income=income,
        fixed_expenses=fixed,
        caixinhas=caixinhas,
        partner=partner,
        nubank=nubank,
        itau=_load_gmail_source(
            raw.get("itau"),
            default_query="from:itau subject:fatura newer_than:45d",
        ),
        bradescard=_load_gmail_source(
            raw.get("bradescard"),
            default_query="from:bradescard OR subject:bradescard newer_than:45d",
        ),
        mercado_pago=_load_gmail_source(
            raw.get("mercado_pago"),
            default_query="from:mercadopago OR from:mercadolivre newer_than:45d",
        ),
        splitwise=_load_splitwise(raw.get("splitwise") or {}, partner.name),
        split_patterns=patterns,
    )


def _load_gmail_source(raw: dict | None, *, default_query: str) -> GmailSource:
    raw = raw or {}
    return GmailSource(
        gmail_query=str(raw.get("gmail_query") or default_query),
        enabled=bool(raw.get("enabled", True)),
    )


def _load_splitwise(raw: dict, default_partner: str) -> SplitwiseConfig:
    return SplitwiseConfig(
        export_path=str(raw.get("export_path") or "data/financas/splitwise_export.csv"),
        partner_name=str(
            raw.get("partner_name") or raw.get("marcos_name") or default_partner
        ),
        enabled=bool(raw.get("enabled", True)),
    )


def _load_partner(raw: dict) -> PartnerRules:
    last4s: list[str] = []
    if raw.get("split_card_last4"):
        last4s = [str(x).strip() for x in raw["split_card_last4"] if str(x).strip()]
    elif raw.get("nubank_card_last4_ignore"):
        last4s = [str(raw["nubank_card_last4_ignore"]).strip()]
    tags = [
        str(t).strip().casefold()
        for t in (raw.get("split_card_tags") or [])
        if str(t).strip()
    ]
    name = str(raw.get("name") or raw.get("partner_name") or "Partner")
    return PartnerRules(
        name=name,
        split_card_last4=last4s,
        split_card_tags=tags,
        default_split_ratio=float(raw.get("default_split_ratio", 0.5)),
    )
