from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaInMemoryUpload

# Full Drive scope: root folder id comes from DRIVE_TERAPIA_ROOT_ID (user-created).
# drive.file cannot reliably write into an arbitrary pre-existing folder.
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
DRIVE_FILE_SCOPE = DRIVE_SCOPE  # backwards-compatible alias
_TOKEN_URI = "https://oauth2.googleapis.com/token"


class DriveLike(Protocol):
    def ensure_folder(self, parent_id: str, name: str) -> str: ...

    def file_exists(self, parent_id: str, name: str) -> bool: ...

    def upload_bytes(
        self, parent_id: str, name: str, data: bytes, mime: str
    ) -> str | None: ...


@dataclass
class _Node:
    id: str
    name: str
    parent_id: str | None
    is_folder: bool
    data: bytes = b""
    mime: str = ""


@dataclass
class FakeDrive:
    """In-memory Drive for tests. Never overwrites existing file names."""

    root_id: str = "root"
    _nodes: dict[str, _Node] = field(default_factory=dict)
    _next: int = 1

    def __post_init__(self) -> None:
        if self.root_id not in self._nodes:
            self._nodes[self.root_id] = _Node(
                id=self.root_id, name="root", parent_id=None, is_folder=True
            )

    def ensure_folder(self, parent_id: str, name: str) -> str:
        for node in self._nodes.values():
            if node.parent_id == parent_id and node.is_folder and node.name == name:
                return node.id
        new_id = f"folder-{self._next}"
        self._next += 1
        self._nodes[new_id] = _Node(
            id=new_id, name=name, parent_id=parent_id, is_folder=True
        )
        return new_id

    def file_exists(self, parent_id: str, name: str) -> bool:
        return any(
            n.parent_id == parent_id and (not n.is_folder) and n.name == name
            for n in self._nodes.values()
        )

    def upload_bytes(
        self, parent_id: str, name: str, data: bytes, mime: str
    ) -> str | None:
        if self.file_exists(parent_id, name):
            return None
        new_id = f"file-{self._next}"
        self._next += 1
        self._nodes[new_id] = _Node(
            id=new_id,
            name=name,
            parent_id=parent_id,
            is_folder=False,
            data=data,
            mime=mime,
        )
        return new_id

    def folder_name(self, folder_id: str) -> str:
        return self._nodes[folder_id].name

    def parent_id(self, node_id: str) -> str | None:
        return self._nodes[node_id].parent_id

    def file_bytes(self, parent_id: str, name: str) -> bytes | None:
        for n in self._nodes.values():
            if n.parent_id == parent_id and n.name == name and not n.is_folder:
                return n.data
        return None


def ensure_folder(drive: DriveLike, parent_id: str, name: str) -> str:
    return drive.ensure_folder(parent_id, name)


def ensure_year_month(drive: DriveLike, root_id: str, year: int, month: int) -> str:
    year_id = ensure_folder(drive, root_id, f"{year:04d}")
    return ensure_folder(drive, year_id, f"{month:02d}")


def file_exists(drive: DriveLike, parent_id: str, name: str) -> bool:
    return drive.file_exists(parent_id, name)


def upload_bytes(
    drive: DriveLike, parent_id: str, name: str, data: bytes, mime: str
) -> str | None:
    return drive.upload_bytes(parent_id, name, data, mime)


def build_drive_service():
    info = _token_info()
    # Reuse same token JSON; remint if Drive scope was not granted at consent.
    gmail_scope = "https://www.googleapis.com/auth/gmail.modify"
    gmail_readonly = "https://www.googleapis.com/auth/gmail.readonly"
    scopes = [gmail_readonly, gmail_scope, DRIVE_SCOPE]
    creds = Credentials.from_authorized_user_info(info, scopes=scopes)
    return build("drive", "v3", credentials=creds, cache_discovery=False)


class LiveDrive:
    """Thin wrapper around the Drive API that never overwrites by name."""

    def __init__(self, service):
        self._service = service

    def ensure_folder(self, parent_id: str, name: str) -> str:
        existing = (
            self._service.files()
            .list(
                q=(
                    f"'{parent_id}' in parents and name = '{_escape(name)}' "
                    "and mimeType = 'application/vnd.google-apps.folder' "
                    "and trashed = false"
                ),
                spaces="drive",
                fields="files(id, name)",
                pageSize=10,
            )
            .execute()
            .get("files", [])
        )
        if existing:
            return str(existing[0]["id"])
        created = (
            self._service.files()
            .create(
                body={
                    "name": name,
                    "mimeType": "application/vnd.google-apps.folder",
                    "parents": [parent_id],
                },
                fields="id",
            )
            .execute()
        )
        return str(created["id"])

    def file_exists(self, parent_id: str, name: str) -> bool:
        files = (
            self._service.files()
            .list(
                q=(
                    f"'{parent_id}' in parents and name = '{_escape(name)}' "
                    "and trashed = false"
                ),
                spaces="drive",
                fields="files(id)",
                pageSize=1,
            )
            .execute()
            .get("files", [])
        )
        return bool(files)

    def upload_bytes(
        self, parent_id: str, name: str, data: bytes, mime: str
    ) -> str | None:
        if self.file_exists(parent_id, name):
            return None
        media = MediaInMemoryUpload(data, mimetype=mime, resumable=False)
        created = (
            self._service.files()
            .create(
                body={"name": name, "parents": [parent_id]},
                media_body=media,
                fields="id",
            )
            .execute()
        )
        return str(created["id"])


def _escape(name: str) -> str:
    return name.replace("\\", "\\\\").replace("'", "\\'")


def _token_info() -> dict:
    raw = os.environ.get("GOOGLE_TOKEN_JSON", "").strip()
    if raw:
        info = json.loads(raw)
    else:
        path = os.environ.get("GOOGLE_TOKEN_FILE", "").strip()
        if not path:
            raise ValueError("GOOGLE_TOKEN_JSON or GOOGLE_TOKEN_FILE is required")
        info = json.loads(Path(path).read_text(encoding="utf-8"))
    if not info.get("refresh_token"):
        raise ValueError("Google token JSON must include refresh_token")
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip() or info.get("client_id")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip() or info.get(
        "client_secret"
    )
    if not client_id or not client_secret:
        raise ValueError("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are required")
    info = dict(info)
    info["client_id"] = client_id
    info["client_secret"] = client_secret
    info.setdefault("token_uri", _TOKEN_URI)
    return info
