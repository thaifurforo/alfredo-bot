from __future__ import annotations

import json
from pathlib import Path

from thai_bot.exceptions_queue import write_many
from thai_bot.jobs.base import JobResult


def persist_job_exceptions(
    job: str,
    result: JobResult,
    *,
    root: Path | None = None,
    dry_run: bool = False,
) -> None:
    """Mirror JobResult.exceptions into data/exceptions/<job>/ (sanitized)."""
    if dry_run or not result.exceptions:
        return
    items: list[dict] = []
    for raw in result.exceptions:
        if not isinstance(raw, dict):
            items.append(
                {
                    "kind": "error",
                    "summary": str(raw)[:300],
                }
            )
            continue
        kind = str(
            raw.get("kind") or raw.get("error") or raw.get("type") or "error"
        )
        summary = raw.get("summary") or raw.get("description")
        if not summary:
            summary = raw.get("error")
        if not summary:
            summary = json.dumps(raw, ensure_ascii=False)[:280]
        payload = {k: v for k, v in raw.items() if k not in ("kind", "summary")}
        items.append({"kind": kind, "summary": str(summary)[:300], **payload})
    if items:
        write_many(job, items, root=root, skip_duplicates=True)