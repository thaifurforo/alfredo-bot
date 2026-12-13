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
) -> SummaryItem:
    item_id = int(state["next_id"])
    state["next_id"] = item_id + 1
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


def write_summary(state: dict, html_path: Path, state_path: Path) -> None:
    html_path = Path(html_path)
    state_path = Path(state_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_html(state), encoding="utf-8")
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
