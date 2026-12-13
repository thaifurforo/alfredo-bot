import io
from pathlib import Path

from thai_bot.bradescard import (
    BradescardPasswordError,
    extract_pdf_text,
    parse_bradescard_pdf,
    parse_bradescard_text,
)

ROOT = Path(__file__).resolve().parents[1]


def test_parse_bradescard_text():
    text = (ROOT / "fixtures" / "financas" / "bradescard_sample.txt").read_text(
        encoding="utf-8"
    )
    txs = parse_bradescard_text(text, default_year=2025)
    assert len(txs) == 2
    assert txs[0].source == "bradescard"
    assert txs[0].amount == -89.90


def test_bradescard_encrypted_pdf_wrong_password_hides_secret():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.encrypt("secret-pass")
    writer.write(buf)
    data = buf.getvalue()
    try:
        extract_pdf_text(data, "wrong")
        assert False, "expected password error"
    except BradescardPasswordError as exc:
        assert "secret-pass" not in str(exc)
        assert "wrong" not in str(exc)


def test_bradescard_unencrypted_blank_pdf():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buf = io.BytesIO()
    writer.write(buf)
    assert parse_bradescard_pdf(buf.getvalue(), default_year=2025) == []
