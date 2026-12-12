from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class JobContext:
    dry_run: bool = False
    config: dict = field(default_factory=dict)


@dataclass
class JobResult:
    ok: bool
    summary: str
    exceptions: list[dict] = field(default_factory=list)
