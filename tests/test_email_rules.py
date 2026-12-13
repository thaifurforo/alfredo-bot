from pathlib import Path
from thai_bot.email_rules import EmailMessageView, classify, load_rules

RULES = load_rules(Path("jobs/email/patterns.yaml"))


def test_github_archives():
    msg = EmailMessageView(
        id="1", thread_id="t1", from_addr="noreply@github.com",
        subject="[GitHub] Something", snippet="", label_ids=[], internal_date=0,
    )
    action = classify(msg, RULES)
    assert action.kind == "archive_label"
    assert action.label == "Dev/GitHub"


def test_contabilizei_important():
    msg = EmailMessageView(
        id="2", thread_id="t2", from_addr="naoresponda@contabilizei.com.br",
        subject="Thainara, aqui está sua nota", snippet="", label_ids=[], internal_date=0,
    )
    action = classify(msg, RULES)
    assert action.kind == "important_keep"
    assert action.label == "Finanças/Contas"


def test_unknown_skips():
    msg = EmailMessageView(
        id="3", thread_id="t3", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
    )
    assert classify(msg, RULES).kind == "skip"
