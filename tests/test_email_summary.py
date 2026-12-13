from thai_bot.email_summary import append_important, gmail_mobile_url, render_html


def test_gmail_mobile_url():
    assert "Entrada/abc123" in gmail_mobile_url("abc123")


def test_ids_increment():
    state = {"next_id": 1, "items": []}
    a = append_important(
        state, thread_id="t1", message_id="m1", from_addr="a@b.com",
        subject="S1", reason="r", label="L",
    )
    b = append_important(
        state, thread_id="t2", message_id="m2", from_addr="c@d.com",
        subject="S2", reason="r", label="L",
    )
    assert a.id == 1 and b.id == 2 and state["next_id"] == 3
    assert a.message_id == "m1"
    assert a.status == "em aberto"
    assert a.suggested_action == "manter"
    assert a.category is None
    assert state["items"][0]["category"] is None
    html = render_html(state)
    assert "S1" in html and "S2" in html
    assert "Ação" in html and "manter" in html and "em aberto" in html


def test_append_important_persists_category_on_the_item_and_state():
    state = {"next_id": 1, "items": []}
    item = append_important(
        state, thread_id="t1", message_id="m1", from_addr="a@b.com",
        subject="Sua nota", reason="Nota Contabilizei", label="Finanças/Contas",
        category="order_receipt",
    )
    assert item.category == "order_receipt"
    assert state["items"][0]["category"] == "order_receipt"
    blank = append_important(
        state, thread_id="t2", message_id="m2", from_addr="c@d.com",
        subject="S2", reason="r", label="L", category="  ",
    )
    assert blank.category is None
    assert state["items"][1]["category"] is None
