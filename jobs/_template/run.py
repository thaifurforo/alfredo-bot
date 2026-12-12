from __future__ import annotations

import sys
from pathlib import Path

# Allow running without installing path hacks in production jobs later
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from thai_bot.jobs.base import JobContext, JobResult


def run(ctx: JobContext) -> JobResult:
    message = str(ctx.config.get("message", "hello"))
    prefix = "[dry-run] " if ctx.dry_run else ""
    return JobResult(ok=True, summary=f"{prefix}{message}", exceptions=[])


if __name__ == "__main__":
    print(run(JobContext(dry_run=True, config={"message": "template-ok"})).summary)
