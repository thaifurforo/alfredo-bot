from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path


GMAIL_MOBILE_PREFIX = "https://mail.google.com/mail/mu/mp/441/#cv/Entrada/"


@dataclass(frozen=True)
class SummaryItem:
    id: int
    thread_id: str
    message_id: str
    from_addr: str
    subject: str
    reason: str
    suggested_action: str
    suggested_label: str
    status: str
    gmail_url: str
    category: str | None = None


def gmail_mobile_url(thread_id: str) -> str:
    return f"{GMAIL_MOBILE_PREFIX}{thread_id}"


def load_state(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {"next_id": 1, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("next_id", 1)
    data.setdefault("items", [])
    return data


def append_important(
    state: dict,
    *,
    thread_id: str,
    message_id: str,
    from_addr: str,
    subject: str,
    reason: str,
    label: str,
    category: str | None = None,
) -> SummaryItem:
    item_id = int(state["next_id"])
    state["next_id"] = item_id + 1
    stored_category = (category or "").strip() or None
    item = SummaryItem(
        id=item_id,
        thread_id=thread_id,
        message_id=message_id,
        from_addr=from_addr,
        subject=subject,
        reason=reason,
        suggested_action="manter",
        suggested_label=label,
        status="em aberto",
        gmail_url=gmail_mobile_url(thread_id),
        category=stored_category,
    )
    state["items"].append(asdict(item))
    return item


def render_html(state: dict) -> str:
    rows = []
    for raw in state.get("items", []):
        item = raw if isinstance(raw, dict) else asdict(raw)
        rows.append(
            "<tr>"
            f"<td>{escape(str(item['id']))}</td>"
            f"<td>{escape(str(item.get('from_addr', '')))}</td>"
            f"<td>{escape(str(item.get('subject', '')))}</td>"
            f"<td>{escape(str(item.get('reason', '')))}</td>"
            f"<td>{escape(str(item.get('suggested_action', '')))}</td>"
            f"<td>{escape(str(item.get('suggested_label', '')))}</td>"
            f"<td>{escape(str(item.get('status', '')))}</td>"
            f"<td><a href=\"{escape(str(item.get('gmail_url', '')))}\">abrir</a></td>"
            "</tr>"
        )
    body = "\n".join(rows)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"pt-BR\">\n"
        "<head><meta charset=\"utf-8\"><title>Resumo diário de emails</title></head>\n"
        "<body>\n"
        "<h1>Resumo diário de emails</h1>\n"
        "<table>\n"
        "<thead><tr><th>ID</th><th>De</th><th>Assunto</th><th>Motivo</th>"
        "<th>Ação</th><th>Rótulo</th><th>Status</th><th>Gmail</th></tr></thead>\n"
        f"<tbody>\n{body}\n</tbody>\n"
        "</table>\n"
        "</body>\n"
        "</html>\n"
    )


def refresh_item_statuses(state: dict, gmail) -> None:
    """Update open rows from Gmail: trash → apagado, out of inbox → arquivado.

    The message id wins over the thread id. Missing ids stay em aberto.
    Other statuses are left alone. Call this after inbox mutations.
    """
    items = state.get("items") or []
    open_items = [
        item
        for item in items
        if isinstance(item, dict) and item.get("status") == "em aberto"
    ]
    if not open_items:
        return
    needed: list[str] = []
    for item in open_items:
        for key in (item.get("message_id"), item.get("thread_id")):
            text = str(key or "")
            if text and text not in needed:
                needed.append(text)
    statuses = gmail.message_statuses(needed)
    if not isinstance(statuses, dict):
        return
    for item in open_items:
        place = _place_for(item, statuses)
        if place == "trash":
            item["status"] = "apagado"
        elif place == "archived":
            item["status"] = "arquivado"


def _place_for(item: dict, statuses: dict) -> str | None:
    message_id = str(item.get("message_id") or "")
    if message_id and message_id in statuses:
        return str(statuses[message_id])
    thread_id = str(item.get("thread_id") or "")
    if thread_id and thread_id in statuses:
        return str(statuses[thread_id])
    return None


def write_summary(state: dict, html_path: Path, state_path: Path) -> None:
    html_path = Path(html_path)
    state_path = Path(state_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_html(state), encoding="utf-8")
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
