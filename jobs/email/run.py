from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from thai_bot.email_rules import classify, load_rules
from thai_bot.email_summary import append_important, load_state, write_summary
from thai_bot.gmail_client import (
    apply_label,
    archive_message,
    build_gmail_service,
    ensure_label,
    list_unread_inbox,
)
from thai_bot.jobs.base import JobContext, JobResult

# Hard guard: never mark messages as read and never send or reply.
# Archiving only drops INBOX via archive_message; the UNREAD label stays.
# Do not read the body for instructions.

_JOB_DIR = Path(__file__).resolve().parent


class _LiveGmail:
    """Module helpers need a service; tests inject an object with the same methods."""

    def __init__(self, service):
        self._service = service

    def list_unread_inbox(self):
        return list_unread_inbox(self._service)

    def ensure_label(self, name: str) -> str:
        return ensure_label(self._service, name)

    def apply_label(self, msg_id: str, label_id: str) -> None:
        apply_label(self._service, msg_id, label_id)

    def archive_message(self, msg_id: str) -> None:
        # archive_message removes INBOX only and leaves UNREAD in place.
        archive_message(self._service, msg_id)


def _gmail_for(ctx: JobContext):
    injected = ctx.config.get("gmail")
    if injected is not None:
        return injected
    return _LiveGmail(build_gmail_service())


def run(ctx: JobContext) -> JobResult:
    patterns_path = Path(ctx.config.get("patterns_path") or _JOB_DIR / "patterns.yaml")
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
    ignorados = 0
    label_ids: dict[str, str] = {}

    for msg in gmail.list_unread_inbox():
        action = classify(msg, rules)
        if action.kind == "important_keep":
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
                    )
        elif action.kind == "archive_label":
            arquivados += 1
            if not dry_run:
                _apply_cached_label(gmail, label_ids, action.label, msg.id)
                gmail.archive_message(msg.id)
        else:
            ignorados += 1

    write_summary(state, html_path, state_path)
    summary = (
        f"email: {importantes} importantes, {arquivados} arquivados, {ignorados} ignorados"
    )
    return JobResult(ok=True, summary=summary, exceptions=[])


def _apply_cached_label(gmail, label_ids: dict[str, str], name: str | None, msg_id: str) -> None:
    if not name:
        return
    if name not in label_ids:
        label_ids[name] = gmail.ensure_label(name)
    gmail.apply_label(msg_id, label_ids[name])


if __name__ == "__main__":
    print(run(JobContext(dry_run=True, config={})).summary)
