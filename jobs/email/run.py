from __future__ import annotations

import sys
from pathlib import Path

from googleapiclient.errors import HttpError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from alfredo.email_rules import classify, is_trash_forbidden, load_rules
from alfredo.email_summary import (
    append_important,
    load_state,
    refresh_item_statuses,
    write_summary,
)
from alfredo.gmail_client import (
    apply_label,
    archive_message,
    build_gmail_service,
    ensure_label,
    list_inbox,
    list_unread_inbox,
    trash_message as trash_gmail_message,
)
from alfredo.jobs.base import JobContext, JobResult

# Hard guard: never mark messages as read and never send or reply.
# Archiving only drops INBOX via archive_message; the UNREAD label stays.
# Trash moves the message; it does not delete it. Do not read the body.


class _LiveGmail:
    """Module helpers need a service; tests inject an object with the same methods."""

    def __init__(self, service):
        self._service = service

    def list_unread_inbox(self):
        return list_unread_inbox(self._service)

    def list_read_inbox(self):
        return list_inbox(self._service, unread_only=False)

    def ensure_label(self, name: str) -> str:
        return ensure_label(self._service, name)

    def apply_label(self, msg_id: str, label_id: str) -> None:
        apply_label(self._service, msg_id, label_id)

    def archive_message(self, msg_id: str) -> None:
        # archive_message removes INBOX only and leaves UNREAD in place.
        archive_message(self._service, msg_id)

    def trash_message(self, msg_id: str) -> None:
        trash_gmail_message(self._service, msg_id)

    def message_statuses(self, ids: list[str]) -> dict[str, str]:
        found: dict[str, str] = {}
        for msg_id in ids:
            if msg_id in found:
                continue
            found[msg_id] = _place_from_gmail(self._service, msg_id)
        return found


def _place_from_gmail(service, msg_id: str) -> str:
    try:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_id, format="minimal")
            .execute()
        )
    except HttpError as exc:
        if getattr(exc.resp, "status", None) == 404:
            return "archived"
        raise
    labels = set(msg.get("labelIds") or [])
    if "TRASH" in labels:
        return "trash"
    if "INBOX" in labels:
        return "inbox"
    return "archived"


def _gmail_for(ctx: JobContext):
    injected = ctx.config.get("gmail")
    if injected is not None:
        return injected
    return _LiveGmail(build_gmail_service())


def run(ctx: JobContext) -> JobResult:
    from alfredo.config_paths import resolve_patterns_file

    patterns_path = resolve_patterns_file(
        "email.yaml", ctx.config.get("patterns_path")
    )
    state_path = Path(
        ctx.config.get("state_path") or ROOT / "data" / "email" / "summary_state.json"
    )
    html_path = Path(
        ctx.config.get("html_path") or ROOT / "sites" / "email-summary" / "index.html"
    )
    rules = load_rules(patterns_path)
    gmail = _gmail_for(ctx)
    dry_run = ctx.dry_run or bool(ctx.config.get("dry_run"))
    state = load_state(state_path)
    importantes = 0
    arquivados = 0
    lixeira = 0
    ignorados = 0
    faxina = 0
    label_ids: dict[str, str] = {}

    def handle(msg, *, from_read: bool) -> None:
        nonlocal importantes, arquivados, lixeira, ignorados, faxina
        action = classify(msg, rules)
        if action.kind == "important_keep":
            # Read mail is already seen. Faxina does not re-list it as attention.
            if from_read:
                return
            importantes += 1
            if not dry_run:
                _apply_cached_label(gmail, label_ids, action.label, msg.id)
                already = bool(msg.id) and any(
                    item.get("message_id") == msg.id
                    for item in state.get("items", [])
                )
                if not already:
                    append_important(
                        state,
                        thread_id=msg.thread_id,
                        message_id=msg.id,
                        from_addr=msg.from_addr,
                        subject=msg.subject,
                        reason=action.reason,
                        label=action.label or "",
                        category=action.category,
                    )
            return
        if action.kind == "archive_label":
            arquivados += 1
            if from_read:
                faxina += 1
            if not dry_run:
                _apply_cached_label(gmail, label_ids, action.label, msg.id)
                gmail.archive_message(msg.id)
            return
        if action.kind == "trash":
            if is_trash_forbidden(msg, action):
                ignorados += 1
                return
            lixeira += 1
            if from_read:
                faxina += 1
            if not dry_run:
                gmail.trash_message(msg.id)
            return
        ignorados += 1

    # Unread first (attention + organize), then read inbox (faxina only).
    for msg in gmail.list_unread_inbox():
        handle(msg, from_read=False)
    for msg in gmail.list_read_inbox():
        handle(msg, from_read=True)

    refresh_item_statuses(state, gmail)
    write_summary(state, html_path, state_path)
    summary = (
        f"email: {importantes} importantes, {arquivados} arquivados, "
        f"{lixeira} lixeira, {ignorados} ignorados"
    )
    if faxina:
        summary += f", faxina: {faxina}"
    return JobResult(ok=True, summary=summary, exceptions=[])


def _apply_cached_label(gmail, label_ids: dict[str, str], name: str | None, msg_id: str) -> None:
    if not name:
        return
    if name not in label_ids:
        label_ids[name] = gmail.ensure_label(name)
    gmail.apply_label(msg_id, label_ids[name])


if __name__ == "__main__":
    print(run(JobContext(dry_run=True, config={})).summary)
