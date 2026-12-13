from pathlib import Path

from thai_bot.exceptions_queue import (
    get_exception,
    list_exceptions,
    resolve_exception,
    sanitize_payload,
    write_exception,
    write_many,
)


def test_sanitize_strips_secrets():
    cleaned = sanitize_payload(
        {
            "description": "ok",
            "password": "secret",
            "body_html": "<huge>",
            "nested": {"token": "x", "keep": 1},
        }
    )
    assert "password" not in cleaned
    assert "body_html" not in cleaned
    assert cleaned["description"] == "ok"
    assert cleaned["nested"] == {"keep": 1}


def test_write_list_resolve(tmp_path: Path):
    item = write_exception(
        "financas",
        kind="zero_amount",
        summary="Pix estranho",
        payload={"amount": 0},
        root=tmp_path,
    )
    assert item.id == "exc-0001"
    open_items = list_exceptions("financas", root=tmp_path)
    assert len(open_items) == 1
    got = get_exception("financas", "exc-0001", root=tmp_path)
    assert got is not None and got.summary == "Pix estranho"
    resolve_exception("financas", "1", root=tmp_path)
    assert list_exceptions("financas", root=tmp_path) == []
    assert list_exceptions("financas", status="resolved", root=tmp_path)[0].status == "resolved"


def test_write_many_skips_duplicates(tmp_path: Path):
    write_many(
        "financas",
        [{"kind": "x", "summary": "same"}, {"kind": "x", "summary": "same"}],
        root=tmp_path,
    )
    assert len(list_exceptions("financas", root=tmp_path)) == 1
