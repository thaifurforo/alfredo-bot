from datetime import datetime, timezone

from thai_bot.email_rules import EmailMessageView
from thai_bot.gmail_client import (
    list_inbox,
    list_unread_inbox,
    message_dict_to_view,
    trash_message,
)

_TEN_DAYS_AFTER_FIXTURE = datetime(2023, 11, 24, 22, 13, 20, tzinfo=timezone.utc)


class _FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return _TEN_DAYS_AFTER_FIXTURE


def _freeze_age_clock(monkeypatch) -> None:
    monkeypatch.setattr("thai_bot.email_rules.datetime", _FrozenDateTime)

UNREAD_MESSAGE = {
    "id": "18c0abc",
    "threadId": "18c0thr",
    "labelIds": ["INBOX", "UNREAD"],
    "snippet": "Sua nota fiscal",
    "internalDate": "1700000000000",
    "payload": {
        "headers": [
            {"name": "From", "value": "Contabilizei <naoresponda@contabilizei.com.br>"},
            {"name": "Subject", "value": "Nota fiscal"},
            {"name": "Date", "value": "Fri, 1 Dec 2023 00:00:00 +0000"},
        ]
    },
}


def test_message_dict_to_view_maps_gmail_payload(monkeypatch):
    _freeze_age_clock(monkeypatch)
    view = message_dict_to_view(UNREAD_MESSAGE)
    assert view == EmailMessageView(
        id="18c0abc",
        thread_id="18c0thr",
        from_addr="Contabilizei <naoresponda@contabilizei.com.br>",
        subject="Nota fiscal",
        snippet="Sua nota fiscal",
        label_ids=["INBOX", "UNREAD"],
        internal_date=1700000000000,
        age_days=10.0,
    )


class _Execute:
    def __init__(self, payload):
        self._payload = payload

    def execute(self):
        return self._payload


class _MessagesApi:
    def __init__(self, pages, bodies):
        self.pages = list(pages)
        self.bodies = bodies
        self.list_kwargs: list[dict] = []
        self.get_ids: list[str] = []
        self.trash_kwargs: list[dict] = []
        self.delete_kwargs: list[dict] = []

    def list(self, **kwargs):
        self.list_kwargs.append(kwargs)
        return _Execute(self.pages.pop(0))

    def get(self, **kwargs):
        self.get_ids.append(kwargs["id"])
        return _Execute(self.bodies[kwargs["id"]])

    def trash(self, **kwargs):
        self.trash_kwargs.append(kwargs)
        return _Execute({})

    def delete(self, **kwargs):
        self.delete_kwargs.append(kwargs)
        return _Execute({})


class _Service:
    def __init__(self, messages: _MessagesApi):
        self._messages = messages

    def users(self):
        return self

    def messages(self):
        return self._messages


def _meta(msg_id: str, thread_id: str, from_addr: str) -> dict:
    return {
        "id": msg_id,
        "threadId": thread_id,
        "labelIds": ["INBOX", "UNREAD"],
        "snippet": "",
        "internalDate": "1",
        "payload": {"headers": [{"name": "From", "value": from_addr}, {"name": "Subject", "value": "s"}]},
    }


def test_list_unread_inbox_follows_next_page_token():
    bodies = {
        "a": _meta("a", "ta", "a@b.co"),
        "b": _meta("b", "tb", "c@d.co"),
    }
    pages = [
        {"messages": [{"id": "a"}], "nextPageToken": "p2"},
        {"messages": [{"id": "b"}]},
    ]
    api = _MessagesApi(pages, bodies)
    views = list_unread_inbox(_Service(api), max_results=1)
    assert [view.id for view in views] == ["a", "b"]
    assert api.list_kwargs[0]["q"] == "in:inbox is:unread"
    assert api.list_kwargs[0]["maxResults"] == 1
    assert "pageToken" not in api.list_kwargs[0]
    assert api.list_kwargs[1]["pageToken"] == "p2"
    assert api.get_ids == ["a", "b"]


def test_list_unread_inbox_stops_at_safety_ceiling(monkeypatch):
    monkeypatch.setattr("thai_bot.gmail_client.MAX_UNREAD_MESSAGES", 2)
    bodies = {key: _meta(key, f"t{key}", f"{key}@b.co") for key in ("a", "b", "c")}
    pages = [{
        "messages": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "nextPageToken": "more",
    }]
    api = _MessagesApi(pages, bodies)
    views = list_unread_inbox(_Service(api), max_results=50)
    assert [view.id for view in views] == ["a", "b"]
    assert api.list_kwargs == [{
        "userId": "me",
        "q": "in:inbox is:unread",
        "maxResults": 2,
    }]
    assert api.get_ids == ["a", "b"]


def test_list_inbox_unread_only_uses_unread_query():
    api = _MessagesApi(
        [{"messages": [{"id": "a"}]}],
        {"a": _meta("a", "ta", "a@b.co")},
    )
    views = list_inbox(_Service(api), unread_only=True, max_total=10)
    assert [view.id for view in views] == ["a"]
    assert api.list_kwargs[0]["q"] == "in:inbox is:unread"
    assert api.list_kwargs[0]["userId"] == "me"


def test_list_inbox_read_only_excludes_unread_and_follows_pages():
    bodies = {
        "a": _meta("a", "ta", "a@b.co"),
        "b": _meta("b", "tb", "c@d.co"),
    }
    pages = [
        {"messages": [{"id": "a"}], "nextPageToken": "p2"},
        {"messages": [{"id": "b"}]},
    ]
    api = _MessagesApi(pages, bodies)
    views = list_inbox(_Service(api), unread_only=False, max_total=10, page_size=1)
    assert [view.id for view in views] == ["a", "b"]
    assert [call["q"] for call in api.list_kwargs] == [
        "in:inbox -is:unread",
        "in:inbox -is:unread",
    ]
    assert api.list_kwargs[0]["maxResults"] == 1
    assert "pageToken" not in api.list_kwargs[0]
    assert api.list_kwargs[1]["pageToken"] == "p2"


def test_list_inbox_without_filter_lists_the_whole_inbox():
    api = _MessagesApi(
        [{"messages": [{"id": "a"}]}],
        {"a": _meta("a", "ta", "a@b.co")},
    )
    views = list_inbox(_Service(api), max_total=10)
    assert [view.id for view in views] == ["a"]
    assert api.list_kwargs[0]["q"] == "in:inbox"


def test_list_inbox_stops_at_max_total():
    bodies = {key: _meta(key, f"t{key}", f"{key}@b.co") for key in ("a", "b", "c")}
    pages = [{
        "messages": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "nextPageToken": "more",
    }]
    api = _MessagesApi(pages, bodies)
    views = list_inbox(_Service(api), unread_only=False, max_total=2)
    assert [view.id for view in views] == ["a", "b"]
    assert api.get_ids == ["a", "b"]
    assert api.list_kwargs == [{
        "userId": "me",
        "q": "in:inbox -is:unread",
        "maxResults": 2,
    }]


def test_list_inbox_sets_age_days_from_internal_date(monkeypatch):
    _freeze_age_clock(monkeypatch)
    body = _meta("a", "ta", "a@b.co")
    body["internalDate"] = "1700000000000"
    api = _MessagesApi([{"messages": [{"id": "a"}]}], {"a": body})
    views = list_inbox(_Service(api), unread_only=None, max_total=10)
    assert views[0].age_days == 10.0
    assert views[0].internal_date == 1700000000000


def test_trash_message_moves_message_to_trash_without_deleting():
    api = _MessagesApi([], {})
    trash_message(_Service(api), "18c0abc")
    assert api.trash_kwargs == [{"userId": "me", "id": "18c0abc"}]
    assert api.delete_kwargs == []


def test_message_dict_to_view_defaults_missing_fields():
    view = message_dict_to_view(
        {
            "id": "x",
            "payload": {"headers": [{"name": "from", "value": "a@b.co"}]},
        }
    )
    assert view == EmailMessageView(
        id="x",
        thread_id="",
        from_addr="a@b.co",
        subject="",
        snippet="",
        label_ids=[],
        internal_date=0,
    )

from thai_bot.gmail_client import extract_notaprint_urls


def test_extract_notaprint_urls_from_href_and_plain():
    html = '''<a href="https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx?inscricao=1&nf=2&verificacao=X">ver</a>'''
    plain = 'Link https://nfe.prefeitura.sp.gov.br/contribuinte/notaprint.aspx?inscricao=9&nf=8&verificacao=Y fim'
    assert extract_notaprint_urls(html)[0].startswith('https://')
    assert 'notaprint.aspx' in extract_notaprint_urls(plain)[0]
