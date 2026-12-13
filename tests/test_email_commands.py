import json

from test_email_job import FakeGmail

from thai_bot.email_commands import (
    apply_commands,
    parse_email_command,
    parse_email_commands,
)


def test_parse_conclui_with_commas_and_e():
    command = parse_email_command("concluí 1, 4 e 6")
    assert command is not None
    assert command.action == "conclude"
    assert command.ids == [1, 4, 6]


def test_parse_conclui_without_accent_and_spaces():
    command = parse_email_command("  CONCLUI   1 4 6  ")
    assert command is not None
    assert command.action == "conclude"
    assert command.ids == [1, 4, 6]


def test_parse_mixed_verbs_as_separate_commands():
    commands = parse_email_commands("arquiva 2 e 5, apaga 3")
    assert [(item.action, item.ids) for item in commands] == [
        ("archive", [2, 5]),
        ("trash", [3]),
    ]
    assert parse_email_command("arquiva 2 e 5, apaga 3") is None


def test_parse_ignores_text_that_is_not_a_command():
    assert parse_email_commands("oi, tudo bem?") == []
    assert parse_email_command("oi, tudo bem?") is None
    assert parse_email_commands("conclui agora") == []


def test_apply_conclude_sets_status_without_gmail(tmp_path):
    state = _state(_item(1), _item(4), _item(6), _item(2))
    gmail = FakeGmail([])
    html_path = tmp_path / "index.html"
    state_path = tmp_path / "state.json"
    reply = apply_commands(
        parse_email_commands("concluí 1, 4 e 6"),
        state=state,
        gmail=gmail,
        html_path=html_path,
        state_path=state_path,
    )
    assert reply == "concluído: 1, 4, 6"
    assert gmail.events == []
    assert [item["status"] for item in state["items"]] == [
        "concluído",
        "concluído",
        "concluído",
        "em aberto",
    ]
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["items"][0]["status"] == "concluído"
    assert "concluído" in html_path.read_text(encoding="utf-8")


def test_apply_archive_labels_then_archives():
    state = _state(
        _item(2, suggested_label="Dev/GitHub", message_id="m2"),
        _item(5, suggested_label="", message_id="m5"),
    )
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("arquiva 2 e 5"),
        state=state,
        gmail=gmail,
    )
    assert reply == "arquivado: 2, 5"
    assert gmail.events == [
        ("ensure_label", "Dev/GitHub", "lbl-1"),
        ("apply_label", "m2", "lbl-1"),
        ("archive_message", "m2"),
        ("archive_message", "m5"),
    ]
    assert not any(event[0] == "mark_as_read" for event in gmail.events)
    assert [item["status"] for item in state["items"]] == ["arquivado", "arquivado"]


def test_apply_trash_skips_forbidden_and_trashes_the_rest():
    state = _state(
        _item(3, subject="Oferta da loja", message_id="m3"),
        _item(7, subject="Sua fatura vence", message_id="m7"),
        _item(8, from_addr="Laurinha Lero <news@example.com>", message_id="m8"),
        _item(9, from_addr="Duolingo <hello@duolingo.com>", message_id="m9"),
        _item(
            10,
            from_addr="Duolingo <hello@duolingo.com>",
            subject="Upgrade",
            message_id="m10",
            category="promo",
        ),
    )
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("apaga 3, 7, 8, 9 e 10"),
        state=state,
        gmail=gmail,
    )
    assert reply == "apagado: 3, 10; não apaguei 7, 8, 9 (protegido)"
    assert gmail.events == [
        ("trash_message", "m3"),
        ("trash_message", "m10"),
    ]
    statuses = {item["id"]: item["status"] for item in state["items"]}
    assert statuses == {
        3: "apagado",
        7: "em aberto",
        8: "em aberto",
        9: "em aberto",
        10: "apagado",
    }


def test_apply_mentions_unknown_ids_and_keeps_known_ones():
    state = _state(_item(2))
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("arquiva 2 e 5, apaga 3"),
        state=state,
        gmail=gmail,
    )
    assert reply == "arquivado: 2; não achei: 5; não achei: 3"
    assert state["items"][0]["status"] == "arquivado"
    assert ("archive_message", "m2") in gmail.events
    assert not any(event[0] == "trash_message" for event in gmail.events)


def test_apply_trash_respects_persisted_category_without_subject_keywords():
    state = _state(
        _item(3, subject="Oferta da loja", message_id="m3", category="order_receipt"),
        _item(4, subject="Oferta da loja", message_id="m4", category="promo"),
    )
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("apaga 3 e 4"),
        state=state,
        gmail=gmail,
    )
    assert reply == "apagado: 4; não apaguei 3 (protegido)"
    assert gmail.events == [("trash_message", "m4")]
    statuses = {item["id"]: item["status"] for item in state["items"]}
    assert statuses == {3: "em aberto", 4: "apagado"}


def test_apply_trash_refuses_contabilizei_and_vencimento_without_category():
    state = _state(
        _item(
            1,
            from_addr="Contabilizei <naoresponda@contabilizei.com.br>",
            subject="Sua nota",
            message_id="m1",
        ),
        _item(2, subject="Aviso de vencimento", message_id="m2"),
        _item(3, subject="Fatura do cartão", message_id="m3"),
        _item(4, subject="Oferta da loja", message_id="m4"),
    )
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("apaga 1, 2, 3 e 4"),
        state=state,
        gmail=gmail,
    )
    assert reply == "apagado: 4; não apaguei 1, 2, 3 (protegido)"
    assert gmail.events == [("trash_message", "m4")]
    assert [item["status"] for item in state["items"]] == [
        "em aberto",
        "em aberto",
        "em aberto",
        "apagado",
    ]


def test_apply_dry_run_does_not_mutate_gmail_or_status():
    state = _state(_item(2, suggested_label="Dev/GitHub"))
    gmail = FakeGmail([])
    reply = apply_commands(
        parse_email_commands("arquiva 2"),
        state=state,
        gmail=gmail,
        dry_run=True,
    )
    assert reply == "simulação: arquivado: 2"
    assert gmail.events == []
    assert state["items"][0]["status"] == "em aberto"


def _state(*items):
    return {"next_id": len(items) + 1, "items": list(items)}


def _item(item_id, **overrides):
    base = {
        "id": item_id,
        "thread_id": f"t{item_id}",
        "message_id": f"m{item_id}",
        "from_addr": "pessoa@example.com",
        "subject": "Assunto",
        "reason": "motivo",
        "suggested_action": "manter",
        "suggested_label": "Dev/GitHub",
        "status": "em aberto",
        "gmail_url": f"https://mail.google.com/mail/mu/mp/441/#cv/Entrada/t{item_id}",
    }
    base.update(overrides)
    return base
