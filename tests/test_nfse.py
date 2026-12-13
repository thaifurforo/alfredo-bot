from thai_bot.nfse import (
    parse_atendimento_competencias,
    session_count_from_amount,
    to_pdf_url,
    validate_amount,
)


def test_to_pdf_url_rewrites_aspx():
    url = (
        "https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx"
        "?inscricao=123&nf=456&verificacao=ABC"
    )
    out = to_pdf_url(url)
    assert "notaprintpdf.aspx" in out
    assert "notaprint.aspx?" not in out.replace("notaprintpdf", "")
    assert "inscricao=123" in out and "nf=456" in out and "verificacao=ABC" in out


def test_parse_atendimento_single_month():
    text = "Datas dos atendimentos: 05/11/2025, 19/11/2025"
    assert parse_atendimento_competencias(text) == [(2025, 11)]


def test_parse_atendimento_multiple_months():
    text = "Datas dos atendimentos: 28/10/2025 e 11/11/2025"
    assert parse_atendimento_competencias(text) == [(2025, 10), (2025, 11)]


def test_session_count_and_validate():
    assert session_count_from_amount(300.0) == 2
    assert session_count_from_amount(200.0) is None
    assert validate_amount(300.0, 2) is True
    assert validate_amount(300.0, 3) is False
    assert validate_amount(150.0, None) is True
