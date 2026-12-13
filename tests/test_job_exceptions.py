from pathlib import Path

from thai_bot.job_exceptions import persist_job_exceptions
from thai_bot.jobs.base import JobResult
from thai_bot.exceptions_queue import list_exceptions


def test_persist_job_exceptions_skips_dry_run(tmp_path: Path):
    persist_job_exceptions(
        "terapia",
        JobResult(ok=False, summary="x", exceptions=[{"error": "fail"}]),
        root=tmp_path,
        dry_run=True,
    )
    assert list_exceptions("terapia", root=tmp_path) == []


def test_persist_job_exceptions_writes(tmp_path: Path):
    persist_job_exceptions(
        "terapia",
        JobResult(
            ok=False,
            summary="x",
            exceptions=[{"error": "no_competencia", "message_id": "m1"}],
        ),
        root=tmp_path,
        dry_run=False,
    )
    items = list_exceptions("terapia", root=tmp_path)
    assert len(items) == 1
    assert items[0].kind == "no_competencia"