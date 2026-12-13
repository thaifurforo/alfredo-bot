import importlib.util
from pathlib import Path

from alfredo.drive_client import FakeDrive
from alfredo.email_rules import EmailMessageView
from alfredo.jobs.base import JobContext

ROOT = Path(__file__).resolve().parents[1]


def _load_terapia_run():
    path = ROOT / "jobs" / "terapia" / "run.py"
    spec = importlib.util.spec_from_file_location("terapia_job_run_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


run = _load_terapia_run()


class FakeGmail:
    def __init__(self, messages: list[tuple[EmailMessageView, str]]):
        self._messages = messages

    def search_messages(self, query: str):
        return [m for m, _ in self._messages]

    def get_message_body_html(self, msg_id: str) -> str:
        for msg, body in self._messages:
            if msg.id == msg_id:
                return body
        return ""


def _msg(mid: str) -> EmailMessageView:
    return EmailMessageView(
        id=mid,
        thread_id=f"t-{mid}",
        from_addr="billing@example.com",
        subject="Example, aqui está sua nota fiscal eletrônica.",
        snippet="",
        label_ids=[],
        internal_date=0,
    )


def test_terapia_uploads_pdf_for_each_competencia_month():
    body = (
        '<a href="https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx'
        '?inscricao=1&nf=2&verificacao=ABC">nota</a>'
    )
    pdf_text = (
        "Datas dos atendimentos: 28/10/2025 e 11/11/2025\nValor R$ 200,00\n"
    ).encode("utf-8")
    drive = FakeDrive(root_id="root")
    gmail = FakeGmail([(_msg("m1"), body)])

    def download(url: str) -> bytes:
        assert "notaprintpdf.aspx" in url
        return pdf_text

    example_cfg = ROOT / "config" / "examples" / "terapia.yaml"
    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "drive": drive,
                "download": download,
                "extract_text": lambda b: b.decode("utf-8"),
                "drive_root_id": "root",
                "config_path": example_cfg,
            },
        )
    )
    assert result.ok
    assert "2 salvos" in result.summary
    oct_folder = drive.ensure_folder(drive.ensure_folder("root", "2025"), "10")
    nov_folder = drive.ensure_folder(drive.ensure_folder("root", "2025"), "11")
    assert drive.file_exists(oct_folder, "Example 2025-10.pdf")
    assert drive.file_exists(nov_folder, "Example 2025-11.pdf")


def test_terapia_skips_existing_file():
    body = (
        '<a href="https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx'
        '?inscricao=1&nf=2&verificacao=ABC">nota</a>'
    )
    pdf_text = b"Datas dos atendimentos: 05/11/2025\nValor R$ 100,00\n"
    drive = FakeDrive(root_id="root")
    folder = drive.ensure_folder(drive.ensure_folder("root", "2025"), "11")
    drive.upload_bytes(folder, "Example 2025-11.pdf", b"old", "application/pdf")
    gmail = FakeGmail([(_msg("m2"), body)])
    example_cfg = ROOT / "config" / "examples" / "terapia.yaml"

    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "drive": drive,
                "download": lambda url: pdf_text,
                "extract_text": lambda b: b.decode("utf-8"),
                "drive_root_id": "root",
                "config_path": example_cfg,
            },
        )
    )
    assert "1 pulados" in result.summary
    assert drive.file_bytes(folder, "Example 2025-11.pdf") == b"old"
