from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXCEPTIONS_ROOT = ROOT / "data" / "exceptions"

_SECRET_KEY_RE = re.compile(
    r"(password|passwd|secret|token|body_html|raw_body|authorization)",
    re.IGNORECASE,
)


@dataclass
class ExceptionItem:
    id: str
    job: str
    kind: str
    summary: str
    payload: dict = field(default_factory=dict)
    status: str = "open"
    created_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> ExceptionItem:
        return cls(
            id=str(data["id"]),
            job=str(data["job"]),
            kind=str(data.get("kind") or "unknown"),
            summary=str(data.get("summary") or ""),
            payload=dict(data.get("payload") or {}),
            status=str(data.get("status") or "open"),
            created_at=str(data.get("created_at") or ""),
        )


def sanitize_payload(payload: dict) -> dict:
    """Drop secrets and oversized bodies before writing."""
    out: dict = {}
    for key, value in (payload or {}).items():
        if _SECRET_KEY_RE.search(str(key)):
            continue
        if isinstance(value, str) and len(value) > 500:
            out[key] = value[:500] + "…"
        elif isinstance(value, dict):
            out[key] = sanitize_payload(value)
        else:
            out[key] = value
    return out


def job_dir(job: str, root: Path | None = None) -> Path:
    base = Path(root) if root is not None else DEFAULT_EXCEPTIONS_ROOT
    path = base / job
    path.mkdir(parents=True, exist_ok=True)
    return path


def _next_id(directory: Path) -> str:
    max_n = 0
    for path in directory.glob("exc-*.json"):
        m = re.match(r"exc-(\d+)\.json$", path.name)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"exc-{max_n + 1:04d}"


def write_exception(
    job: str,
    *,
    kind: str,
    summary: str,
    payload: dict | None = None,
    root: Path | None = None,
) -> ExceptionItem:
    directory = job_dir(job, root)
    item_id = _next_id(directory)
    item = ExceptionItem(
        id=item_id,
        job=job,
        kind=kind,
        summary=summary[:300],
        payload=sanitize_payload(payload or {}),
        status="open",
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    path = directory / f"{item_id}.json"
    path.write_text(
        json.dumps(item.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return item


def write_many(
    job: str,
    items: list[dict],
    *,
    root: Path | None = None,
    skip_duplicates: bool = True,
) -> list[ExceptionItem]:
    """Write a list of {kind, summary, payload?} dicts."""
    existing_keys: set[tuple[str, str]] = set()
    if skip_duplicates:
        for e in list_exceptions(job, status="open", root=root):
            existing_keys.add((e.kind, e.summary))
    written: list[ExceptionItem] = []
    for raw in items:
        kind = str(raw.get("kind") or "unknown")
        summary = str(
            raw.get("summary")
            or raw.get("description")
            or raw.get("kind")
            or "exception"
        )[:300]
        if skip_duplicates and (kind, summary) in existing_keys:
            continue
        item = write_exception(
            job,
            kind=kind,
            summary=summary,
            payload={k: v for k, v in raw.items() if k not in ("kind", "summary")},
            root=root,
        )
        written.append(item)
        existing_keys.add((kind, summary))
    return written


def list_exceptions(
    job: str | None = None,
    *,
    status: str | None = "open",
    root: Path | None = None,
) -> list[ExceptionItem]:
    base = Path(root) if root is not None else DEFAULT_EXCEPTIONS_ROOT
    if not base.exists():
        return []
    jobs = [job] if job else [p.name for p in base.iterdir() if p.is_dir()]
    items: list[ExceptionItem] = []
    for j in jobs:
        directory = base / j
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("exc-*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            item = ExceptionItem.from_dict(data)
            if status is not None and item.status != status:
                continue
            items.append(item)
    items.sort(key=lambda i: (i.job, i.id))
    return items


def get_exception(
    job: str, item_id: str, *, root: Path | None = None
) -> ExceptionItem | None:
    path = job_dir(job, root) / f"{item_id}.json"
    if not path.is_file():
        # allow bare numeric id
        if not item_id.startswith("exc-"):
            path = job_dir(job, root) / f"exc-{int(item_id):04d}.json"
        if not path.is_file():
            return None
    return ExceptionItem.from_dict(json.loads(path.read_text(encoding="utf-8")))


def resolve_exception(
    job: str, item_id: str, *, root: Path | None = None
) -> ExceptionItem | None:
    item = get_exception(job, item_id, root=root)
    if item is None:
        return None
    item.status = "resolved"
    path = job_dir(job, root) / f"{item.id}.json"
    path.write_text(
        json.dumps(item.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return item


def format_exception_list(items: list[ExceptionItem], *, limit: int = 20) -> str:
    if not items:
        return "Nenhuma exceção em aberto."
    lines = [f"Exceções abertas ({len(items)}):"]
    for i, item in enumerate(items[:limit], start=1):
        lines.append(f"{i}. [{item.job}/{item.id}] {item.kind}: {item.summary}")
    if len(items) > limit:
        lines.append(f"… +{len(items) - limit} mais")
    lines.append("Use /revisar <n> para pedir sugestão ao Ollama (PC ligado).")
    return "\n".join(lines)
