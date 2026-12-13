from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import replace
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from thai_bot.email_rules import EmailMessageView, message_age_days

_HREF_RE = re.compile(
    r"""href=["'](https?://[^"']*notaprint\.aspx[^"']*)["']""",
    re.IGNORECASE,
)
_URL_RE = re.compile(
    r"""https?://[^\s"'<>]*notaprint\.aspx[^\s"'<>]*""",
    re.IGNORECASE,
)

# gmail.modify is required to add labels and archive (remove INBOX).
# Do not mark messages read and do not send mail from this client.
# Later finanças/terapia jobs should use a readonly scope where possible.
GMAIL_MODIFY_SCOPE = "https://www.googleapis.com/auth/gmail.modify"
_TOKEN_URI = "https://oauth2.googleapis.com/token"
# Gmail list pages are at most 500. Stop after this many messages even if
# nextPageToken keeps coming back.
MAX_UNREAD_MESSAGES = 500
_GMAIL_PAGE_MAX = 500

__all__ = [
    "GMAIL_MODIFY_SCOPE",
    "apply_label",
    "archive_message",
    "build_gmail_service",
    "ensure_label",
    "extract_notaprint_urls",
    "get_message_body_html",
    "list_inbox",
    "list_unread_inbox",
    "message_dict_to_view",
    "search_messages",
    "trash_message",
    "find_first_pdf_attachment",
    "get_message_pdf_attachments",
]


def message_dict_to_view(message: dict) -> EmailMessageView:
    headers = _header_map(message)
    raw_date = message.get("internalDate") or 0
    view = EmailMessageView(
        id=str(message.get("id") or ""),
        thread_id=str(message.get("threadId") or ""),
        from_addr=headers.get("from", ""),
        subject=headers.get("subject", ""),
        snippet=str(message.get("snippet") or ""),
        label_ids=list(message.get("labelIds") or []),
        internal_date=int(raw_date),
    )
    return replace(view, age_days=message_age_days(view))


def build_gmail_service():
    info = _token_info()
    creds = Credentials.from_authorized_user_info(
        info, scopes=[GMAIL_MODIFY_SCOPE]
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def list_inbox(
    service,
    *,
    unread_only: bool | None = None,
    max_total: int = 500,
    page_size: int = _GMAIL_PAGE_MAX,
) -> list[EmailMessageView]:
    """List inbox messages, following ``nextPageToken`` up to ``max_total``.

    ``unread_only=True`` is unread, ``False`` is read, and ``None`` is both.
    ``page_size`` is the Gmail page size (at most 500). There is no mark-read
    or send on this client.
    """
    ceiling = max(0, int(max_total))
    size = max(1, min(int(page_size), _GMAIL_PAGE_MAX))
    query = _inbox_query(unread_only)
    views: list[EmailMessageView] = []
    page_token: str | None = None
    while len(views) < ceiling:
        remaining = ceiling - len(views)
        kwargs: dict = {
            "userId": "me",
            "q": query,
            "maxResults": min(size, remaining),
        }
        if page_token:
            kwargs["pageToken"] = page_token
        listed = service.users().messages().list(**kwargs).execute()
        batch = listed.get("messages") or []
        if not batch:
            break
        for item in batch:
            if len(views) >= ceiling:
                break
            msg_id = item.get("id")
            if not msg_id:
                continue
            full = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg_id,
                    format="metadata",
                    metadataHeaders=["From", "Subject"],
                )
                .execute()
            )
            views.append(message_dict_to_view(full))
        page_token = listed.get("nextPageToken") or None
        if not page_token:
            break
    return views


def list_unread_inbox(service, max_results: int = 50) -> list[EmailMessageView]:
    """List unread inbox messages. ``max_results`` is the page size.

    The walk stops at ``MAX_UNREAD_MESSAGES`` even when another page exists.
    """
    return list_inbox(
        service,
        unread_only=True,
        max_total=MAX_UNREAD_MESSAGES,
        page_size=max_results,
    )


def trash_message(service, msg_id: str) -> None:
    """Move a message to trash. Does not permanently delete it."""
    service.users().messages().trash(userId="me", id=msg_id).execute()


def ensure_label(service, name: str) -> str:
    listed = service.users().labels().list(userId="me").execute()
    for label in listed.get("labels") or []:
        if label.get("name") == name:
            return str(label["id"])
    created = (
        service.users()
        .labels()
        .create(
            userId="me",
            body={
                "name": name,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        .execute()
    )
    return str(created["id"])


def apply_label(service, msg_id: str, label_id: str) -> None:
    (
        service.users()
        .messages()
        .modify(userId="me", id=msg_id, body={"addLabelIds": [label_id]})
        .execute()
    )


def archive_message(service, msg_id: str) -> None:
    """Remove INBOX only. Leaves UNREAD in place (does not mark read)."""
    (
        service.users()
        .messages()
        .modify(userId="me", id=msg_id, body={"removeLabelIds": ["INBOX"]})
        .execute()
    )


def search_messages(
    service, query: str, max_total: int = 50
) -> list[EmailMessageView]:
    """Readonly list by Gmail search query. Does not modify messages."""
    ceiling = max(0, int(max_total))
    views: list[EmailMessageView] = []
    page_token: str | None = None
    while len(views) < ceiling:
        remaining = ceiling - len(views)
        kwargs: dict = {
            "userId": "me",
            "q": query,
            "maxResults": min(remaining, _GMAIL_PAGE_MAX),
        }
        if page_token:
            kwargs["pageToken"] = page_token
        listed = service.users().messages().list(**kwargs).execute()
        for meta in listed.get("messages") or []:
            if len(views) >= ceiling:
                break
            full = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=meta["id"],
                    format="metadata",
                    metadataHeaders=["From", "Subject"],
                )
                .execute()
            )
            views.append(message_dict_to_view(full))
        page_token = listed.get("nextPageToken")
        if not page_token:
            break
    return views


def _iter_payload_parts(payload: dict):
    if not payload:
        return
    yield payload
    for part in payload.get("parts") or []:
        yield from _iter_payload_parts(part)


def get_message_pdf_attachments(
    service, msg_id: str
) -> list[tuple[str, bytes]]:
    """Return (filename, raw bytes) for PDF parts. Readonly; no message mutations."""
    full = (
        service.users()
        .messages()
        .get(userId="me", id=msg_id, format="full")
        .execute()
    )
    out: list[tuple[str, bytes]] = []
    for part in _iter_payload_parts(full.get("payload") or {}):
        mime = str(part.get("mimeType") or "").lower()
        filename = str(part.get("filename") or "").strip()
        att_id = (part.get("body") or {}).get("attachmentId")
        if not att_id:
            continue
        is_pdf = mime == "application/pdf" or filename.lower().endswith(".pdf")
        if not is_pdf:
            continue
        att = (
            service.users()
            .messages()
            .attachments()
            .get(userId="me", messageId=msg_id, id=att_id)
            .execute()
        )
        raw = att.get("data")
        if not raw:
            continue
        padded = raw + "=" * (-len(raw) % 4)
        data = base64.urlsafe_b64decode(padded.encode("ascii"))
        out.append((filename or "attachment.pdf", data))
    return out


def find_first_pdf_attachment(
    service, query: str, *, max_messages: int = 15
) -> bytes | None:
    """Newest matching messages first; return first PDF body found."""
    for msg in search_messages(service, query, max_total=max(1, int(max_messages))):
        for _name, data in get_message_pdf_attachments(service, msg.id):
            if data:
                return data
    return None


def get_message_body_html(service, msg_id: str) -> str:
    """Fetch full message and decode text/html or text/plain parts."""
    full = (
        service.users()
        .messages()
        .get(userId="me", id=msg_id, format="full")
        .execute()
    )
    return _decode_body(full.get("payload") or {})


def extract_notaprint_urls(html_or_text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for regex in (_HREF_RE, _URL_RE):
        for match in regex.finditer(html_or_text or ""):
            url = match.group(1) if match.lastindex else match.group(0)
            url = url.rstrip(").,]")
            if url not in seen:
                seen.add(url)
                found.append(url)
    return found


def _decode_body(payload: dict) -> str:
    mime = str(payload.get("mimeType") or "")
    body = payload.get("body") or {}
    data = body.get("data")
    if data and mime.startswith("text/"):
        return _b64(data)
    parts = payload.get("parts") or []
    html_bits: list[str] = []
    text_bits: list[str] = []
    for part in parts:
        part_mime = str(part.get("mimeType") or "")
        if part.get("parts"):
            nested = _decode_body(part)
            if nested:
                html_bits.append(nested)
            continue
        part_data = (part.get("body") or {}).get("data")
        if not part_data:
            continue
        decoded = _b64(part_data)
        if part_mime == "text/html":
            html_bits.append(decoded)
        elif part_mime.startswith("text/"):
            text_bits.append(decoded)
    if html_bits:
        return "\n".join(html_bits)
    return "\n".join(text_bits)


def _b64(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode(
        "utf-8", errors="replace"
    )


def _inbox_query(unread_only: bool | None) -> str:
    if unread_only is True:
        return "in:inbox is:unread"
    if unread_only is False:
        return "in:inbox -is:unread"
    return "in:inbox"


def _header_map(message: dict) -> dict[str, str]:
    payload = message.get("payload") or {}
    found: dict[str, str] = {}
    for header in payload.get("headers") or []:
        name = str(header.get("name") or "").strip().lower()
        if name and name not in found:
            found[name] = str(header.get("value") or "")
    return found


def _token_info() -> dict:
    raw = os.environ.get("GOOGLE_TOKEN_JSON", "").strip()
    if raw:
        info = json.loads(raw)
    else:
        path = os.environ.get("GOOGLE_TOKEN_FILE", "").strip()
        if not path:
            raise ValueError(
                "GOOGLE_TOKEN_JSON or GOOGLE_TOKEN_FILE is required"
            )
        info = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(info, dict):
        raise ValueError("Google token JSON must be an object")
    merged = dict(info)
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    if client_id:
        merged["client_id"] = client_id
    if client_secret:
        merged["client_secret"] = client_secret
    merged.setdefault("token_uri", _TOKEN_URI)
    if not merged.get("refresh_token"):
        raise ValueError("Google token JSON must include refresh_token")
    if not merged.get("client_id") or not merged.get("client_secret"):
        raise ValueError(
            "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are required"
        )
    return merged
