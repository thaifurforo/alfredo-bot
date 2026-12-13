from thai_bot.email_summary import append_important, gmail_mobile_url, render_html


def test_gmail_mobile_url():
    assert "Entrada/abc123" in gmail_mobile_url("abc123")


def test_ids_increment():
    state = {"next_id": 1, "items": []}
    a = append_important(state, thread_id="t1", from_addr="a@b.com", subject="S1", reason="r", label="L")
    b = append_important(state, thread_id="t2", from_addr="c@d.com", subject="S2", reason="r", label="L")
    assert a.id == 1 and b.id == 2 and state["next_id"] == 3
    html = render_html(state)
    assert "S1" in html and "S2" in html
