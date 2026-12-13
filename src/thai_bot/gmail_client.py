from __future__ import annotations

import json
import os
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from thai_bot.email_rules import EmailMessageView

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
    "list_unread_inbox",
    "message_dict_to_view",
]


def message_dict_to_view(message: dict) -> EmailMessageView:
    headers = _header_map(message)
    raw_date = message.get("internalDate") or 0
    return EmailMessageView(
        id=str(message.get("id") or ""),
        thread_id=str(message.get("threadId") or ""),
        from_addr=headers.get("from", ""),
        subject=headers.get("subject", ""),
        snippet=str(message.get("snippet") or ""),
        label_ids=list(message.get("labelIds") or []),
        internal_date=int(raw_date),
    )


def build_gmail_service():
    info = _token_info()
    creds = Credentials.from_authorized_user_info(
        info, scopes=[GMAIL_MODIFY_SCOPE]
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def list_unread_inbox(service, max_results: int = 50) -> list[EmailMessageView]:
    """List every unread inbox message, following ``nextPageToken``.

    ``max_results`` is the page size (Gmail allows at most 500 per call).
    The walk stops at ``MAX_UNREAD_MESSAGES`` even when another page exists.
    """
    page_size = max(1, min(int(max_results), _GMAIL_PAGE_MAX))
    ceiling = MAX_UNREAD_MESSAGES
    views: list[EmailMessageView] = []
    page_token: str | None = None
    while len(views) < ceiling:
        remaining = ceiling - len(views)
        kwargs: dict = {
            "userId": "me",
            "q": "in:inbox is:unread",
            "maxResults": min(page_size, remaining),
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
