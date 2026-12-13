import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jobs" / "_template"))

from run import run  # noqa: E402
from thai_bot.jobs.base import JobContext


def test_template_run_echo():
    result = run(JobContext(dry_run=True, config={"message": "oi"}))
    assert result.ok is True
    assert "oi" in result.summary
    assert result.exceptions == []
