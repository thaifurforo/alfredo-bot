from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "config" / "financas.yaml"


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
    split_with_marcos: bool = False
    starts_on: str | None = None


@dataclass(frozen=True)
class Caixinha:
    name: str
    monthly_amount: float
    rule: str = ""


@dataclass(frozen=True)
class MarcosRules:
    """Shared cards: her share in gastos; Marcos share in a_receber (she pays the bill)."""

    split_card_last4: list[str] = field(default_factory=lambda: ["5607"])
    split_card_tags: list[str] = field(default_factory=lambda: ["thaicos"])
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
    marcos_name: str = "Marcos"
    enabled: bool = True


@dataclass(frozen=True)
class FinancasConfig:
    income: Income
    fixed_expenses: list[FixedExpense] = field(default_factory=list)
    caixinhas: list[Caixinha] = field(default_factory=list)
    marcos: MarcosRules = field(default_factory=MarcosRules)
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
    cfg_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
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
        fixed.append(
            FixedExpense(
                name=str(item["name"]),
                amount=float(item["amount"]),
                cadence=str(item.get("cadence", "monthly")),
                split_with_marcos=bool(item.get("split_with_marcos", False)),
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
    marcos = _load_marcos(raw.get("marcos") or {})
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
        marcos=marcos,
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
        splitwise=_load_splitwise(raw.get("splitwise") or {}),
        split_patterns=patterns,
    )


def _load_gmail_source(raw: dict | None, *, default_query: str) -> GmailSource:
    raw = raw or {}
    return GmailSource(
        gmail_query=str(raw.get("gmail_query") or default_query),
        enabled=bool(raw.get("enabled", True)),
    )


def _load_splitwise(raw: dict) -> SplitwiseConfig:
    return SplitwiseConfig(
        export_path=str(raw.get("export_path") or "data/financas/splitwise_export.csv"),
        marcos_name=str(raw.get("marcos_name") or "Marcos"),
        enabled=bool(raw.get("enabled", True)),
    )


def _load_marcos(marcos_raw: dict) -> MarcosRules:
    last4s: list[str] = []
    if marcos_raw.get("split_card_last4"):
        last4s = [str(x).strip() for x in marcos_raw["split_card_last4"] if str(x).strip()]
    elif marcos_raw.get("nubank_card_last4_ignore"):
        # Legacy key: was "ignore"; now means shared 50/50 card.
        last4s = [str(marcos_raw["nubank_card_last4_ignore"]).strip()]
    else:
        last4s = ["5607"]
    tags = [
        str(t).strip().casefold()
        for t in (marcos_raw.get("split_card_tags") or ["thaicos"])
        if str(t).strip()
    ]
    return MarcosRules(
        split_card_last4=last4s,
        split_card_tags=tags,
        default_split_ratio=float(marcos_raw.get("default_split_ratio", 0.5)),
    )
