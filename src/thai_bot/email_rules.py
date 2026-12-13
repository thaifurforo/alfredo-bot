from __future__ import annotations

import re
from dataclasses import dataclass
from email.utils import parseaddr
from pathlib import Path
from typing import Literal

import yaml

ActionKind = Literal["important_keep", "archive_label", "trash", "skip"]


@dataclass(frozen=True)
class EmailMessageView:
    id: str
    thread_id: str
    from_addr: str
    subject: str
    snippet: str
    label_ids: list[str]
    internal_date: int


@dataclass(frozen=True)
class RuleAction:
    kind: ActionKind
    label: str | None
    reason: str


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


def _matches(msg: EmailMessageView, rule: dict) -> bool:
    checks: list[bool] = []
    needle = rule.get("from_contains")
    if needle:
        checks.append(from_contains_matches(msg.from_addr, str(needle)))
    pattern = rule.get("subject_regex")
    if pattern:
        checks.append(re.search(str(pattern), msg.subject or "") is not None)
    if not checks:
        return False
    if rule.get("match", "all") == "any":
        return any(checks)
    return all(checks)


def classify(msg: EmailMessageView, rules: list[dict]) -> RuleAction:
    for rule in rules:
        if _matches(msg, rule):
            return RuleAction(
                kind=rule["kind"],
                label=rule.get("label"),
                reason=str(rule.get("reason", "")),
            )
    return RuleAction(kind="skip", label=None, reason="no matching rule")
