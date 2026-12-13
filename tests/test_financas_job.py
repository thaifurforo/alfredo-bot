import importlib.util
from datetime import date
from pathlib import Path

from alfredo.email_rules import EmailMessageView
from alfredo.jobs.base import JobContext

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt"


def _load_run():
    path = ROOT / "jobs" / "financas" / "run.py"
    spec = importlib.util.spec_from_file_location("financas_job_run_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


run = _load_run()


class FakeGmail:
    def __init__(self, body: str):
        self.body = body

    def search_messages(self, query: str):
        return [
            EmailMessageView(
                id="m1",
                thread_id="t1",
                from_addr="todomundo@nubank.com.br",
                subject="Fatura do seu cartão Nubank",
                snippet="",
                label_ids=[],
                internal_date=0,
            )
        ]

    def get_message_body_html(self, msg_id: str) -> str:
        return self.body


def test_financas_job_writes_panel(tmp_path: Path):
    text = FIXTURE.read_text(encoding="utf-8")
    html = tmp_path / "index.html"
    state = tmp_path / "state.json"
    exc = tmp_path / "exceptions"
    result = run(
        JobContext(
            dry_run=False,
            config={
                "fatura_text": text,
                "year": 2025,
                "month": 11,
                "html_path": html,
                "state_path": state,
                "exceptions_dir": exc,
                "config_path": ROOT / "config" / "examples" / "financas.yaml",
                "skip_gmail": True,
                "splitwise_text": "",
                "exceptions_root": tmp_path / "queue",
            },
        )
    )
    assert result.ok
    assert "gastos" in result.summary
    assert "Minhas finanças" in html.read_text(encoding="utf-8")
    assert state.is_file()


def test_financas_job_zero_faturas_config_only(tmp_path: Path):
    result = run(
        JobContext(
            dry_run=False,
            config={
                "fatura_text": "",
                "year": 2025,
                "month": 11,
                "html_path": tmp_path / "index.html",
                "state_path": tmp_path / "state.json",
                "exceptions_dir": tmp_path / "exceptions",
                "config_path": ROOT / "config" / "examples" / "financas.yaml",
                "skip_gmail": True,
                "exceptions_root": tmp_path / "queue",
            },
        )
    )
    assert result.ok
    assert "0 faturas" in result.summary


def test_financas_job_gmail_fake(tmp_path: Path):
    text = FIXTURE.read_text(encoding="utf-8")
    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": FakeGmail(text),
                "year": 2025,
                "month": 11,
                "today": date(2025, 11, 15),
                "html_path": tmp_path / "index.html",
                "state_path": tmp_path / "state.json",
                "exceptions_dir": tmp_path / "exceptions",
                "config_path": ROOT / "config" / "examples" / "financas.yaml",
                "texts": {"itau": "", "mercado_pago": "", "bradescard": ""},
                "exceptions_root": tmp_path / "queue",
            },
        )
    )
    assert result.ok
    assert "gastos" in result.summary


def test_financas_job_conferencia_skips_mid_month(tmp_path: Path):
    result = run(
        JobContext(
            dry_run=True,
            config={
                "mode": "conferencia",
                "today": date(2025, 11, 15),
                "skip_gmail": True,
                "config_path": ROOT / "config" / "examples" / "financas.yaml",
            },
        )
    )
    assert result.ok
    assert "skip" in result.summary


def test_financas_job_with_splitwise(tmp_path: Path):
    text = FIXTURE.read_text(encoding="utf-8")
    sw = (ROOT / "fixtures" / "financas" / "splitwise_sample.csv").read_text(
        encoding="utf-8"
    )
    result = run(
        JobContext(
            dry_run=False,
            config={
                "fatura_text": text,
                "splitwise_text": sw,
                "year": 2025,
                "month": 11,
                "html_path": tmp_path / "index.html",
                "state_path": tmp_path / "state.json",
                "exceptions_dir": tmp_path / "exceptions",
                "config_path": ROOT / "config" / "examples" / "financas.yaml",
                "skip_gmail": True,
                "exceptions_root": tmp_path / "queue",
            },
        )
    )
    assert result.ok
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Splitwise" in html
