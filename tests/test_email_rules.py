from pathlib import Path
from thai_bot.email_rules import EmailMessageView, classify, from_contains_matches, load_rules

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


def test_display_name_does_not_hide_the_real_address():
    msg = EmailMessageView(
        id="4", thread_id="t4",
        from_addr="Contabilizei <naoresponda@contabilizei.com.br>",
        subject="nota", snippet="", label_ids=[], internal_date=0,
    )
    action = classify(msg, RULES)
    assert action.kind == "important_keep"


def test_display_name_with_attacker_address_does_not_match():
    """Trusted address in the display name must not satisfy from_contains."""
    msg = EmailMessageView(
        id="5", thread_id="t5",
        from_addr='"noreply@github.com" <attacker@evil.com>',
        subject="Please review this invoice",
        snippet="", label_ids=[], internal_date=0,
    )
    assert classify(msg, RULES).kind == "skip"
    assert from_contains_matches(msg.from_addr, "noreply@github.com") is False


def test_full_address_rule_is_exact_not_a_substring():
    msg = EmailMessageView(
        id="6", thread_id="t6", from_addr="evil-noreply@github.com",
        subject="hello", snippet="", label_ids=[], internal_date=0,
    )
    assert from_contains_matches(msg.from_addr, "noreply@github.com") is False
    assert classify(msg, RULES).kind == "skip"


def test_rule_without_at_matches_address_substring_only():
    rules = [{
        "from_contains": "github.com",
        "kind": "archive_label",
        "label": "Dev/GitHub",
        "reason": "domain",
    }]
    spoof = EmailMessageView(
        id="7", thread_id="t7", from_addr="github.com <a@evil.com>",
        subject="x", snippet="", label_ids=[], internal_date=0,
    )
    real = EmailMessageView(
        id="8", thread_id="t8", from_addr="Bot <noreply@github.com>",
        subject="x", snippet="", label_ids=[], internal_date=0,
    )
    assert classify(spoof, rules).kind == "skip"
    assert classify(real, rules).kind == "archive_label"
