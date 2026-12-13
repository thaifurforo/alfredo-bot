import base64

from thai_bot.gmail_client import (
    find_first_pdf_attachment,
    get_message_pdf_attachments,
)

PDF_BYTES = b"%PDF-1.4 test"


class _Execute:
    def __init__(self, payload):
        self._payload = payload

    def execute(self):
        return self._payload


class _AttachmentsApi:
    def __init__(self, data: bytes):
        self._data = data

    def get(self, **_kwargs):
        encoded = base64.urlsafe_b64encode(self._data).decode("ascii")
        return _Execute({"data": encoded})


class _MessagesApi:
    def __init__(self, pdf: bytes):
        self._pdf = pdf

    def list(self, **_kwargs):
        return _Execute({"messages": [{"id": "m1"}]})

    def get(self, **kwargs):
        if kwargs.get("format") == "metadata":
            return _Execute(
                {
                    "id": kwargs["id"],
                    "threadId": "t1",
                    "snippet": "",
                    "labelIds": [],
                    "internalDate": "0",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "bradescard"},
                            {"name": "Subject", "value": "fatura"},
                        ]
                    },
                }
            )
        return _Execute(
            {
                "payload": {
                    "parts": [
                        {
                            "mimeType": "application/pdf",
                            "filename": "fatura.pdf",
                            "body": {"attachmentId": "att1"},
                        }
                    ]
                }
            }
        )

    def attachments(self):
        return _AttachmentsApi(self._pdf)


class _UsersApi:
    def __init__(self, messages: _MessagesApi):
        self._messages = messages

    def messages(self):
        return self._messages


class _Service:
    def __init__(self, pdf: bytes = PDF_BYTES):
        self._users = _UsersApi(_MessagesApi(pdf))

    def users(self):
        return self._users


def test_get_message_pdf_attachments():
    got = get_message_pdf_attachments(_Service(), "m1")
    assert len(got) == 1
    assert got[0][0] == "fatura.pdf"
    assert got[0][1] == PDF_BYTES


def test_find_first_pdf_attachment():
    data = find_first_pdf_attachment(_Service(), "subject:bradescard")
    assert data == PDF_BYTES