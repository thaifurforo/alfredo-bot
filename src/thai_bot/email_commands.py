from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from thai_bot.email_rules import EmailMessageView, RuleAction, is_trash_forbidden
from thai_bot.email_summary import write_summary

ActionName = Literal["conclude", "archive", "trash"]

_VERB = re.compile(r"(?i)\b(conclu[ií]|arquiva|apaga)\b")
_NUMBER = re.compile(r"\d+")
_REPLY = {
    "conclude": "concluído",
    "archive": "arquivado",
    "trash": "apagado",
}


@dataclass(frozen=True)
class CommandRequest:
    action: ActionName
    ids: list[int]


def parse_email_commands(text: str) -> list[CommandRequest]:
    """Split one Telegram message into conclude, archive, and trash requests."""
    if not text or not str(text).strip():
        return []
    matches = list(_VERB.finditer(text))
    requests: list[CommandRequest] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        ids = _ids_in(text[match.end() : end])
        if not ids:
            continue
        requests.append(CommandRequest(action=_action_for(match.group(1)), ids=ids))
    return requests


def parse_email_command(text: str) -> CommandRequest | None:
    """Return the only command in the message.

    Mixed verbs (``arquiva … apaga …``) return None. Use ``parse_email_commands``.
    """
    found = parse_email_commands(text)
    if len(found) == 1:
        return found[0]
    return None


def apply_commands(
    requests,
    *,
    state: dict,
    gmail,
    dry_run: bool = False,
    html_path: Path | None = None,
    state_path: Path | None = None,
) -> str:
    """Apply summary commands and return a short PT-BR reply.

    Conclude only updates status. Archive applies the suggested label, then
    archives. Trash uses ``is_trash_forbidden`` and skips protected mail:
    a stored ``category``, plus Contabilizei, vencimento, or fatura in the
    from or subject even when the row has no category.
    When both paths are set, the summary page and state file are rewritten.
    """
    by_id = {
        int(item["id"]): item
        for item in (state.get("items") or [])
        if isinstance(item, dict) and item.get("id") is not None
    }
    label_ids: dict[str, str] = {}
    fragments: list[str] = []
    for request in requests:
        done: list[int] = []
        blocked: list[int] = []
        missing: list[int] = []
        for raw_id in request.ids:
            item_id = int(raw_id)
            item = by_id.get(item_id)
            if item is None:
                missing.append(item_id)
                continue
            if request.action == "trash" and _trash_blocked(item):
                blocked.append(item_id)
                continue
            if not dry_run:
                _mutate(request.action, item, gmail, label_ids)
            done.append(item_id)
        if done:
            fragments.append(f"{_REPLY[request.action]}: {_fmt(done)}")
        if blocked:
            fragments.append(f"não apaguei {_fmt(blocked)} (protegido)")
        if missing:
            fragments.append(f"não achei: {_fmt(missing)}")
    reply = "; ".join(fragments) if fragments else "nada a fazer"
    if dry_run:
        reply = f"simulação: {reply}"
    if html_path is not None and state_path is not None:
        write_summary(state, Path(html_path), Path(state_path))
    return reply


def _action_for(verb: str) -> ActionName:
    key = verb.casefold()
    if key in {"conclui", "concluí"}:
        return "conclude"
    if key == "arquiva":
        return "archive"
    if key == "apaga":
        return "trash"
    raise ValueError(f"unknown email command: {verb}")


def _ids_in(chunk: str) -> list[int]:
    found: list[int] = []
    for raw in _NUMBER.findall(chunk):
        number = int(raw)
        if number not in found:
            found.append(number)
    return found


def _fmt(ids: list[int]) -> str:
    return ", ".join(str(item_id) for item_id in ids)


def _trash_blocked(item: dict) -> bool:
    raw_category = item.get("category")
    category = str(raw_category).strip() if raw_category else None
    label = str(item.get("suggested_label") or "").strip() or None
    action = RuleAction(
        kind="trash",
        label=label,
        reason=str(item.get("reason") or ""),
        category=category or None,
    )
    return is_trash_forbidden(_view(item), action)


def _view(item: dict) -> EmailMessageView:
    return EmailMessageView(
        id=str(item.get("message_id") or ""),
        thread_id=str(item.get("thread_id") or ""),
        from_addr=str(item.get("from_addr") or ""),
        subject=str(item.get("subject") or ""),
        snippet="",
        label_ids=[],
        internal_date=0,
    )


def _mutate(action: ActionName, item: dict, gmail, label_ids: dict[str, str]) -> None:
    message_id = str(item.get("message_id") or "")
    if action == "conclude":
        item["status"] = "concluído"
        return
    if action == "archive":
        label = str(item.get("suggested_label") or "").strip()
        if label:
            if label not in label_ids:
                label_ids[label] = gmail.ensure_label(label)
            gmail.apply_label(message_id, label_ids[label])
        gmail.archive_message(message_id)
        item["status"] = "arquivado"
        return
    gmail.trash_message(message_id)
    item["status"] = "apagado"
