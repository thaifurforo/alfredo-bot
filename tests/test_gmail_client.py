from thai_bot.email_rules import EmailMessageView
from thai_bot.gmail_client import message_dict_to_view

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


def test_message_dict_to_view_maps_gmail_payload():
    view = message_dict_to_view(UNREAD_MESSAGE)
    assert view == EmailMessageView(
        id="18c0abc",
        thread_id="18c0thr",
        from_addr="Contabilizei <naoresponda@contabilizei.com.br>",
        subject="Nota fiscal",
        snippet="Sua nota fiscal",
        label_ids=["INBOX", "UNREAD"],
        internal_date=1700000000000,
    )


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
