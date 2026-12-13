from __future__ import annotations

import importlib.util
from pathlib import Path

from alfredo.jobs.base import JobContext

ROOT = Path(__file__).resolve().parents[2]


def _load_run(job: str):
    path = ROOT / "jobs" / job / "run.py"
    spec = importlib.util.spec_from_file_location(f"{job}_smoke_run", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


class _FakeEmailGmail:
    def list_unread_inbox(self):
        return []

    def list_read_inbox(self):
        return []

    def message_statuses(self, ids: list[str]) -> dict[str, str]:
        return {i: "archived" for i in ids}


class _FakeTerapiaGmail:
    def __init__(self, body: str):
        self._body = body

    def search_messages(self, _query: str):
        from alfredo.email_rules import EmailMessageView

        return [
            EmailMessageView(
                id="smoke1",
                thread_id="t1",
                from_addr="billing@example.com",
                subject="NF",
                snippet="",
                label_ids=[],
                internal_date=0,
            )
        ]

    def get_message_body_html(self, _mid: str) -> str:
        return self._body


def run_smoke() -> int:
    """Dry-run all MVP jobs with fixtures (no Gmail/OAuth)."""
    failures: list[str] = []

    template = _load_run("_template")
    r = template(JobContext(dry_run=True, config={"message": "smoke"}))
    if not r.ok:
        failures.append(f"_template: {r.summary}")

    email = _load_run("email")
    tmp_email = ROOT / ".pytest_cache" / "smoke_email"
    tmp_email.mkdir(parents=True, exist_ok=True)
    try:
        r = email(
            JobContext(
                dry_run=True,
                config={
                    "gmail": _FakeEmailGmail(),
                    "state_path": tmp_email / "state.json",
                    "html_path": tmp_email / "index.html",
                },
            )
        )
        if not r.ok:
            failures.append(f"email: {r.summary}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"email: {type(exc).__name__}")

    terapia = _load_run("terapia")
    body = (
        '<a href="https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx'
        '?inscricao=1&nf=2&verificacao=ABC">x</a>'
    )
    pdf_text = b"Datas dos atendimentos: 05/11/2025\nValor R$ 100,00\n"
    from alfredo.drive_client import FakeDrive

    drive = FakeDrive(root_id="smoke-root")
    r = terapia(
        JobContext(
            dry_run=False,
            config={
                "drive": drive,
                "drive_root_id": "smoke-root",
                "gmail": _FakeTerapiaGmail(body),
                "download": lambda _url: pdf_text,
                "extract_text": lambda b: b.decode("utf-8"),
                "config_path": ROOT / "config" / "examples" / "terapia.yaml",
            },
        )
    )
    if not r.ok:
        failures.append(f"terapia: {r.summary}")

    financas = _load_run("financas")
    fatura = (
        ROOT / "fixtures" / "financas" / "nubank_fatura_sample.txt"
    ).read_text(encoding="utf-8")
    tmp_fin = ROOT / ".pytest_cache" / "smoke_financas"
    tmp_fin.mkdir(parents=True, exist_ok=True)
    r = financas(
        JobContext(
            dry_run=False,
            config={
                "fatura_text": fatura,
                "year": 2025,
                "month": 11,
                "skip_gmail": True,
                "html_path": tmp_fin / "index.html",
                "state_path": tmp_fin / "state.json",
                "exceptions_dir": tmp_fin / "exc",
                "exceptions_root": tmp_fin / "queue",
                "splitwise_text": "",
            },
        )
    )
    if not r.ok:
        failures.append(f"financas: {r.summary}")

    print("alfredo smoke")
    if failures:
        print("Falhou:")
        for line in failures:
            print(f"  - {line}")
        return 1
    print("OK: _template, email (dry), terapia, financas")
    return 0


def main() -> None:
    raise SystemExit(run_smoke())


if __name__ == "__main__":
    main()