from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parseaddr
from pathlib import Path
from typing import Literal

import yaml

ActionKind = Literal["important_keep", "archive_label", "trash", "skip"]

_ORDER_SUBJECT = re.compile(
    r"(?i)(?:"
    r"\bcupom\s+fiscal\b|"
    r"\bnota\s+fiscal\b|"
    r"nfc-e|"
    r"\bboletos?\b|"
    r"\bvencimentos?\b|"
    r"\bnf-?e\b|"
    r"renegocia|"
    r"\banuidades?\b|"
    r"\bfaturas?\b|"
    r"\bpedidos?\b|"
    r"\bcompras?\b|"
    r"\brastreios?\b|"
    r"\bimpostos?\b|"
    r"\borders?\b"
    r")"
)
# From or subject, even when the summary row has no category.
_BILL_CONTEXT = re.compile(r"(?i)(?:contabilizei|\bvencimentos?\b|\bfaturas?\b)")
_PROTECTED_CATEGORIES = frozenset({"order_receipt", "laurinha", "duolingo"})


@dataclass(frozen=True)
class EmailMessageView:
    id: str
    thread_id: str
    from_addr: str
    subject: str
    snippet: str
    label_ids: list[str]
    internal_date: int
    age_days: float | None = None


@dataclass(frozen=True)
class RuleAction:
    kind: ActionKind
    label: str | None
    reason: str
    category: str | None = None


def load_rules(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data is None:
        return []
    if isinstance(data, dict):
        return list(data.get("rules", []))
    return list(data)


def from_contains_matches(from_addr: str, needle: str) -> bool:
    """Match the parsed addr-spec, never the display name.

    A rule that contains ``@`` must equal the address (case-insensitive).
    A rule with no ``@`` is a substring of that address only.
    """
    _display, address = parseaddr(from_addr or "")
    address = address.strip().casefold()
    rule = str(needle).strip().casefold()
    if not rule or not address:
        return False
    if "@" not in rule:
        return rule in address
    return address == rule


def message_age_days(
    msg: EmailMessageView, *, now: datetime | None = None
) -> float | None:
    """Age in days from ``internal_date`` (ms epoch), unless ``age_days`` is set."""
    if msg.age_days is not None:
        return msg.age_days
    if msg.internal_date <= 0:
        return None
    clock = now if now is not None else datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    sent = datetime.fromtimestamp(msg.internal_date / 1000, tz=timezone.utc)
    return (clock - sent).total_seconds() / 86400


def _matches(
    msg: EmailMessageView, rule: dict, *, now: datetime | None = None
) -> bool:
    checks: list[bool] = []
    needle = rule.get("from_contains")
    if needle:
        checks.append(from_contains_matches(msg.from_addr, str(needle)))
    pattern = rule.get("subject_regex")
    if pattern:
        checks.append(re.search(str(pattern), msg.subject or "") is not None)
    if not checks:
        return False
    matched = any(checks) if rule.get("match", "all") == "any" else all(checks)
    if not matched:
        return False
    return _age_allows(msg, rule, now=now)


def _age_allows(
    msg: EmailMessageView, rule: dict, *, now: datetime | None = None
) -> bool:
    minimum = rule.get("min_age_days")
    maximum = rule.get("max_age_days")
    if minimum is None and maximum is None:
        return True
    age = message_age_days(msg, now=now)
    if age is None:
        return False
    if minimum is not None and age < float(minimum):
        return False
    if maximum is not None and age >= float(maximum):
        return False
    return True


def classify(
    msg: EmailMessageView,
    rules: list[dict],
    *,
    now: datetime | None = None,
) -> RuleAction:
    for rule in rules:
        if _matches(msg, rule, now=now):
            return RuleAction(
                kind=rule["kind"],
                label=rule.get("label"),
                reason=str(rule.get("reason", "")),
                category=_rule_category(rule),
            )
    return RuleAction(kind="skip", label=None, reason="no matching rule")


def is_trash_forbidden(msg: EmailMessageView, action: RuleAction) -> bool:
    if action.kind != "trash":
        return False
    category = (action.category or "").strip().casefold()
    if category in _PROTECTED_CATEGORIES:
        return True
    subject = msg.subject or ""
    if _ORDER_SUBJECT.search(subject):
        return True
    blob = f"{msg.from_addr or ''}\n{subject}"
    if _BILL_CONTEXT.search(blob):
        return True
    if "laurinha" in blob.casefold():
        return True
    return not category and _is_duolingo_address(msg.from_addr)


def _is_duolingo_address(from_addr: str) -> bool:
    _display, address = parseaddr(from_addr or "")
    return address.strip().casefold().endswith("@duolingo.com")


def _rule_category(rule: dict) -> str | None:
    raw = rule.get("category")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None
