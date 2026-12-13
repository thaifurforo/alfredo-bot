from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from thai_bot.email_rules import (
    EmailMessageView,
    RuleAction,
    classify,
    from_contains_matches,
    is_trash_forbidden,
    load_rules,
)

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


def _pattern_msg(from_addr: str, subject: str, age_days: float | None) -> EmailMessageView:
    return EmailMessageView(
        id="p", thread_id="tp", from_addr=from_addr, subject=subject,
        snippet="", label_ids=[], internal_date=0, age_days=age_days,
    )


@pytest.mark.parametrize(
    ("from_addr", "subject", "age_days", "kind", "label", "category"),
    [
        (
            "support@duolingo.com", "Duolingo Update", None,
            "important_keep", "Suportes", "duolingo",
        ),
        (
            "OLX <contato@olx.com.br>", "Você recebeu uma mensagem", None,
            "important_keep", None, None,
        ),
        (
            "Enjoei <vendas@enjoei.com.br>", "Nova pergunta", None,
            "important_keep", None, None,
        ),
        (
            "Google <no-reply@accounts.google.com>", "Alerta de segurança", None,
            "important_keep", None, None,
        ),
        (
            "banco@cobranca.com", "Sua fatura a pagar", None,
            "important_keep", "Finanças/Contas", "order_receipt",
        ),
        (
            "hello@duolingo.com", "Your weekly progress", 2,
            "archive_label", "Duolingo/Progresso", "duolingo",
        ),
        (
            "Laurinha Lero <news@laurinha.com>", "Edição da semana", None,
            "archive_label", "Newsletter", "laurinha",
        ),
        (
            "loja@shop.com", "Código de rastreio BR123", None,
            "archive_label", "Compras/Pedidos", "order_receipt",
        ),
        (
            "loja@shop.com", "Fatura paga", None,
            "archive_label", "Finanças/Contas", "order_receipt",
        ),
        (
            "help@loja.com", "Ticket de suporte 4412", None,
            "archive_label", "Suportes", None,
        ),
        (
            "promo@loja.com", "Oferta da semana", 3,
            "skip", None, "promo",
        ),
        (
            "promo@loja.com", "Oferta da semana", 8,
            "trash", None, "promo",
        ),
        (
            "noreply@banco.com", "Seu código de verificação é 123", 9,
            "trash", None, "verification",
        ),
        (
            "LinkedIn <jobs@linkedin.com>", "Alerta de vagas", 10,
            "trash", None, "job_alert",
        ),
        (
            "Epic <store@epicgames.com>", "Jogo grátis na loja", 12,
            "trash", None, "promo",
        ),
        (
            "Duolingo <hello@duolingo.com>", "Don't lose your streak", 8,
            "trash", None, "promo",
        ),
        (
            "Duolingo <hello@duolingo.com>", "Upgrade to Super", 10,
            "trash", None, "promo",
        ),
        (
            "Duolingo <hello@duolingo.com>", "Don't lose your streak", 2,
            "skip", None, None,
        ),
    ],
)
def test_m3_patterns_classify_representative_messages(
    from_addr, subject, age_days, kind, label, category,
):
    action = classify(_pattern_msg(from_addr, subject, age_days), RULES)
    assert action.kind == kind
    assert action.label == label
    assert action.category == category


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


def test_min_age_days_skips_young_promo_and_trashes_old():
    rules = [{
        "from_contains": "promo@loja.com",
        "min_age_days": 7,
        "kind": "trash",
        "reason": "old promo",
        "category": "promo",
    }]
    young = EmailMessageView(
        id="y", thread_id="ty", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=6.9,
    )
    old = EmailMessageView(
        id="o", thread_id="to", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=7,
    )
    assert classify(young, rules).kind == "skip"
    assert classify(old, rules).kind == "trash"


def test_max_age_days_matches_only_younger_than_limit():
    rules = [{
        "from_contains": "promo@loja.com",
        "max_age_days": 7,
        "kind": "important_keep",
        "reason": "fresh promo",
        "category": "promo",
    }]
    young = EmailMessageView(
        id="y", thread_id="ty", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=6.9,
    )
    boundary = EmailMessageView(
        id="b", thread_id="tb", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=7,
    )
    assert classify(young, rules).kind == "important_keep"
    assert classify(boundary, rules).kind == "skip"


def test_age_gate_uses_internal_date_and_injected_now():
    sent_ms = 1_700_000_000_000
    sent = datetime.fromtimestamp(sent_ms / 1000, tz=timezone.utc)
    rules = [{
        "from_contains": "promo@loja.com",
        "min_age_days": 7,
        "kind": "trash",
        "reason": "old promo",
    }]
    msg = EmailMessageView(
        id="d", thread_id="td", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=sent_ms,
    )
    assert classify(msg, rules, now=sent + timedelta(days=3)).kind == "skip"
    assert classify(msg, rules, now=sent + timedelta(days=8)).kind == "trash"


def test_age_gate_still_rejects_display_name_spoof():
    rules = [{
        "from_contains": "noreply@github.com",
        "min_age_days": 7,
        "kind": "trash",
        "reason": "old github",
    }]
    msg = EmailMessageView(
        id="s", thread_id="ts",
        from_addr='"noreply@github.com" <attacker@evil.com>',
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=30,
    )
    assert classify(msg, rules).kind == "skip"
    assert from_contains_matches(msg.from_addr, "noreply@github.com") is False


def test_classify_copies_category_onto_the_action():
    rules = [{
        "from_contains": "promo@loja.com",
        "kind": "trash",
        "reason": "promo",
        "category": "promo",
    }]
    msg = EmailMessageView(
        id="c", thread_id="tc", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
        age_days=8,
    )
    action = classify(msg, rules)
    assert action.kind == "trash"
    assert action.category == "promo"
    assert classify(msg, []).category is None


def _view(**overrides) -> EmailMessageView:
    fields = dict(
        id="1", thread_id="t", from_addr="promo@loja.com",
        subject="Oferta", snippet="sua fatura", label_ids=[], internal_date=0,
        age_days=30,
    )
    fields.update(overrides)
    return EmailMessageView(**fields)


def _trash(category: str | None = "promo") -> RuleAction:
    return RuleAction(kind="trash", label=None, reason="old", category=category)


@pytest.mark.parametrize("subject", [
    "Sua fatura vence",
    "Pedido confirmado",
    "Compra aprovada",
    "Código de rastreio",
    "Imposto retido",
    "Your order shipped",
])
def test_trash_forbidden_for_order_or_fatura_keywords_in_subject(subject):
    assert is_trash_forbidden(_view(subject=subject), _trash()) is True


def test_trash_forbidden_for_laurinha_in_sender_or_subject():
    sender = _view(from_addr="Laurinha Lero <news@example.com>", subject="Oi")
    titled = _view(subject="Edição da Laurinha")
    assert is_trash_forbidden(sender, _trash()) is True
    assert is_trash_forbidden(titled, _trash()) is True


@pytest.mark.parametrize("category", ["order_receipt", "laurinha", "duolingo"])
def test_trash_forbidden_for_protected_categories(category):
    msg = _view(from_addr="promo@loja.com", subject="Oferta")
    assert is_trash_forbidden(msg, _trash(category)) is True


def test_untagged_duolingo_sender_trash_is_forbidden():
    msg = _view(
        from_addr="Duolingo <hello@duolingo.com>",
        subject="Keep your streak",
    )
    assert is_trash_forbidden(msg, _trash(None)) is True


def test_duolingo_marketing_tagged_promo_may_be_trashed():
    msg = _view(
        from_addr="Duolingo <hello@duolingo.com>",
        subject="Upgrade to Super",
    )
    assert is_trash_forbidden(msg, _trash("promo")) is False


def test_old_promo_trash_ignores_keywords_that_are_only_in_the_snippet():
    assert is_trash_forbidden(_view(), _trash()) is False


def test_archive_of_a_fatura_is_not_a_forbidden_trash():
    action = RuleAction(
        kind="archive_label",
        label="Finanças/Contas",
        reason="fatura",
        category="order_receipt",
    )
    assert is_trash_forbidden(_view(subject="Sua fatura"), action) is False


def test_duolingo_display_name_spoof_is_not_mass_trash():
    msg = _view(
        from_addr='"hello@duolingo.com" <attacker@evil.com>',
        subject="Oferta",
    )
    assert is_trash_forbidden(msg, _trash(None)) is False


def test_age_gate_skips_when_age_is_unknown():
    rules = [{
        "from_contains": "promo@loja.com",
        "min_age_days": 7,
        "kind": "trash",
        "reason": "old promo",
    }]
    msg = EmailMessageView(
        id="u", thread_id="tu", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
    )
    assert classify(msg, rules).kind == "skip"


def test_explicit_age_days_overrides_internal_date():
    sent_ms = 1_700_000_000_000
    sent = datetime.fromtimestamp(sent_ms / 1000, tz=timezone.utc)
    rules = [{
        "from_contains": "promo@loja.com",
        "min_age_days": 7,
        "kind": "trash",
        "reason": "old promo",
    }]
    msg = EmailMessageView(
        id="e", thread_id="te", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=sent_ms,
        age_days=1,
    )
    assert classify(msg, rules, now=sent + timedelta(days=30)).kind == "skip"


@pytest.mark.parametrize("subject", [
    "Cupom fiscal",
    "NFC-e do cupom",
    "Boleto com desconto",
    "Desconto na fatura",
    "Oferta de imposto",
    "Cupom da NFe",
    "Desconto na NF-e",
    "Oferta da nota fiscal",
])
def test_promo_rules_do_not_match_fiscal_or_bill_context(subject):
    action = classify(_pattern_msg("promo@loja.com", subject, 30), RULES)
    assert action.kind != "trash"
    assert action.category != "promo"


@pytest.mark.parametrize("subject", [
    "Cupom fiscal",
    "Boleto com desconto",
    "Oferta de renegociação",
    "Desconto na anuidade",
])
def test_review_subjects_are_not_trashed(subject):
    msg = _pattern_msg("promo@loja.com", subject, 40)
    action = classify(msg, RULES)
    assert action.kind != "trash" or is_trash_forbidden(msg, action)


def test_cupom_fiscal_and_boleto_com_desconto_are_not_promo_trash():
    for subject in ("Cupom fiscal", "Boleto com desconto"):
        action = classify(_pattern_msg("promo@loja.com", subject, 40), RULES)
        assert action.kind == "skip"
        assert action.category is None


def test_renegociacao_and_anuidade_stay_forbidden_when_tagged_promo():
    for subject in ("Oferta de renegociação", "Desconto na anuidade"):
        msg = _pattern_msg("promo@loja.com", subject, 40)
        action = classify(msg, RULES)
        assert action.kind == "trash"
        assert action.category == "promo"
        assert is_trash_forbidden(msg, action) is True


def test_plain_cupom_is_still_old_promo_trash():
    msg = _pattern_msg("promo@loja.com", "Seu cupom de desconto", 8)
    action = classify(msg, RULES)
    assert action.kind == "trash"
    assert action.category == "promo"
    assert is_trash_forbidden(msg, action) is False


@pytest.mark.parametrize("subject", [
    "Cupom fiscal",
    "NFC-e emitida",
    "Boleto com desconto",
    "Data de vencimento",
    "Nota fiscal disponível",
    "NFe 123",
    "NF-e 456",
    "Oferta de renegociação",
    "Desconto na anuidade",
])
def test_trash_forbidden_for_fiscal_bill_and_debt_keywords(subject):
    assert is_trash_forbidden(_view(subject=subject), _trash(None)) is True


def test_trash_forbidden_for_contabilizei_in_from_or_subject_without_category():
    sender = _view(
        from_addr="Contabilizei <naoresponda@contabilizei.com.br>",
        subject="Oferta",
    )
    titled = _view(from_addr="nota@loja.com", subject="Mensagem da Contabilizei")
    assert is_trash_forbidden(sender, _trash(None)) is True
    assert is_trash_forbidden(titled, _trash("promo")) is True


def test_trash_forbidden_for_vencimento_or_fatura_in_the_from_line():
    vencimento = _view(from_addr="Avisos de vencimento <banco@cobranca.com>", subject="Oferta")
    fatura = _view(from_addr="Fatura <boletos@banco.com>", subject="Oferta")
    assert is_trash_forbidden(vencimento, _trash(None)) is True
    assert is_trash_forbidden(fatura, _trash("promo")) is True


def test_age_rule_must_satisfy_both_bounds():
    rules = [{
        "from_contains": "promo@loja.com",
        "min_age_days": 2,
        "max_age_days": 7,
        "kind": "trash",
        "reason": "window",
    }]
    young = _view(age_days=1)
    inside = _view(age_days=2)
    old = _view(age_days=7)
    assert classify(young, rules).kind == "skip"
    assert classify(inside, rules).kind == "trash"
    assert classify(old, rules).kind == "skip"
