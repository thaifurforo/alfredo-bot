import importlib.util
import json
from pathlib import Path

import pytest
from googleapiclient.errors import HttpError

from thai_bot.email_rules import EmailMessageView
from thai_bot.jobs.base import JobContext

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "email_job_run",
    ROOT / "jobs" / "email" / "run.py",
)
email_run = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(email_run)
run = email_run.run

PATTERNS = ROOT / "jobs" / "email" / "patterns.yaml"


def _view(
    msg_id: str,
    thread_id: str,
    from_addr: str,
    subject: str,
    *,
    age_days: float | None = None,
    label_ids: list[str] | None = None,
) -> EmailMessageView:
    return EmailMessageView(
        id=msg_id,
        thread_id=thread_id,
        from_addr=from_addr,
        subject=subject,
        snippet="",
        label_ids=["INBOX", "UNREAD"] if label_ids is None else list(label_ids),
        internal_date=0,
        age_days=age_days,
    )


def _row(item_id, message_id, thread_id, status, subject="Assunto"):
    return {
        "id": item_id,
        "thread_id": thread_id,
        "message_id": message_id,
        "from_addr": "a@b.com",
        "subject": subject,
        "reason": "r",
        "suggested_action": "manter",
        "suggested_label": "",
        "status": status,
        "gmail_url": f"https://mail.google.com/mail/mu/mp/441/#cv/Entrada/{thread_id}",
    }


def _write_state(path: Path, items: list[dict], next_id: int | None = None) -> None:
    path.write_text(
        json.dumps(
            {"next_id": len(items) + 1 if next_id is None else next_id, "items": items},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _run(tmp_path, gmail, *, dry_run=False):
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"
    result = run(
        JobContext(
            dry_run=dry_run,
            config={
                "gmail": gmail,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )
    state = json.loads(state_path.read_text(encoding="utf-8"))
    html = html_path.read_text(encoding="utf-8")
    return result, state, html


class FakeGmail:
    def __init__(self, messages: list[EmailMessageView], read_messages=None, statuses=None):
        self.messages = messages
        self.read_messages = list(read_messages or [])
        self.events: list[tuple] = []
        self._labels: dict[str, str] = {}
        self._seq = 1
        self._statuses = dict(statuses or {})

    def list_unread_inbox(self):
        """Return every injected unread message. Paging is in gmail_client."""
        self.events.append(("list_unread_inbox",))
        return list(self.messages)

    def list_read_inbox(self):
        self.events.append(("list_read_inbox",))
        return list(self.read_messages)

    def list_inbox(self, *, unread_only: bool | None = None):
        self.events.append(("list_inbox", unread_only))
        if unread_only is True:
            return list(self.messages)
        if unread_only is False:
            return list(self.read_messages)
        return [*self.messages, *self.read_messages]

    def ensure_label(self, name: str) -> str:
        if name not in self._labels:
            self._labels[name] = f"lbl-{self._seq}"
            self._seq += 1
        label_id = self._labels[name]
        self.events.append(("ensure_label", name, label_id))
        return label_id

    def apply_label(self, msg_id: str, label_id: str) -> None:
        self.events.append(("apply_label", msg_id, label_id))

    def archive_message(self, msg_id: str) -> None:
        # Archive must not clear UNREAD. The fake records the call only.
        self.events.append(("archive_message", msg_id))
        self._statuses[msg_id] = "archived"

    def trash_message(self, msg_id: str) -> None:
        self.events.append(("trash_message", msg_id))
        self._statuses[msg_id] = "trash"

    def message_statuses(self, ids) -> dict[str, str]:
        return {msg_id: self._statuses[msg_id] for msg_id in ids if msg_id in self._statuses}

    def mark_as_read(self, msg_id: str) -> None:
        self.events.append(("mark_as_read", msg_id))


def test_run_applies_two_rules_and_writes_summary(tmp_path):
    messages = [
        _view("g1", "tg1", "noreply@github.com", "Build failed"),
        _view("c1", "tc1", "naoresponda@contabilizei.com.br", "Thainara, aqui está sua nota"),
        _view("c2", "tc2", "Naoresponda@Contabilizei.com.br", "nota 2"),
        _view("s1", "ts1", "promo@loja.com", "Oferta"),
    ]
    gmail = FakeGmail(messages)
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"

    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )

    assert result.ok is True
    assert result.exceptions == []
    assert result.summary == "email: 2 importantes, 1 arquivados, 0 lixeira, 1 ignorados"
    assert not any(event[0] == "mark_as_read" for event in gmail.events)
    assert all("UNREAD" in msg.label_ids for msg in messages)

    github_id = "lbl-1"
    financas_id = "lbl-2"
    assert gmail.events == [
        ("list_unread_inbox",),
        ("ensure_label", "Dev/GitHub", github_id),
        ("apply_label", "g1", github_id),
        ("archive_message", "g1"),
        ("ensure_label", "Finanças/Contas", financas_id),
        ("apply_label", "c1", financas_id),
        ("apply_label", "c2", financas_id),
        ("list_read_inbox",),
    ]

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["thread_id"] for item in state["items"]] == ["tc1", "tc2"]
    assert [item["message_id"] for item in state["items"]] == ["c1", "c2"]
    assert state["next_id"] == 3
    assert state["items"][0]["reason"] == "Nota Contabilizei"
    assert state["items"][0]["category"] == "order_receipt"
    assert state["items"][1]["category"] == "order_receipt"
    assert state["items"][0]["suggested_label"] == "Finanças/Contas"
    assert state["items"][0]["suggested_action"] == "manter"
    assert state["items"][0]["status"] == "em aberto"
    assert "Entrada/tc1" in state["items"][0]["gmail_url"]
    html = html_path.read_text(encoding="utf-8")
    assert "Thainara, aqui está sua nota" in html
    assert "nota 2" in html
    assert "Oferta" not in html
    source = Path(run.__code__.co_filename).read_text(encoding="utf-8")
    assert "mark_as_read" not in source
    assert "removeLabelIds" not in source


def test_second_run_skips_duplicate_message_id(tmp_path):
    message = _view(
        "c1",
        "tc1",
        "naoresponda@contabilizei.com.br",
        "Thainara, aqui está sua nota",
    )
    gmail = FakeGmail([message])
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"
    ctx = JobContext(
        dry_run=False,
        config={
            "gmail": gmail,
            "patterns_path": PATTERNS,
            "state_path": state_path,
            "html_path": html_path,
        },
    )

    first = run(ctx)
    second = run(ctx)

    assert first.summary == "email: 1 importantes, 0 arquivados, 0 lixeira, 0 ignorados"
    assert second.summary == "email: 1 importantes, 0 arquivados, 0 lixeira, 0 ignorados"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["message_id"] for item in state["items"]] == ["c1"]
    assert [item["thread_id"] for item in state["items"]] == ["tc1"]
    assert state["next_id"] == 2
    assert ("archive_message", "c1") not in gmail.events
    assert not any(event[0] == "mark_as_read" for event in gmail.events)
    assert gmail.events.count(("apply_label", "c1", "lbl-1")) == 2
    assert "UNREAD" in message.label_ids


def test_two_messages_same_thread_are_two_rows(tmp_path):
    messages = [
        _view("c1", "tc-shared", "naoresponda@contabilizei.com.br", "nota 1"),
        _view("c2", "tc-shared", "naoresponda@contabilizei.com.br", "nota 2"),
    ]
    gmail = FakeGmail(messages)
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"

    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )

    assert result.summary == "email: 2 importantes, 0 arquivados, 0 lixeira, 0 ignorados"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["message_id"] for item in state["items"]] == ["c1", "c2"]
    assert [item["thread_id"] for item in state["items"]] == ["tc-shared", "tc-shared"]
    html = html_path.read_text(encoding="utf-8")
    assert "nota 1" in html and "nota 2" in html and "manter" in html


def test_same_message_id_twice_in_one_run_is_one_row(tmp_path):
    message = _view(
        "c1",
        "tc1",
        "naoresponda@contabilizei.com.br",
        "Thainara, aqui está sua nota",
    )
    gmail = FakeGmail([message, message])
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"

    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )

    assert result.summary == "email: 2 importantes, 0 arquivados, 0 lixeira, 0 ignorados"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["message_id"] for item in state["items"]] == ["c1"]
    assert state["next_id"] == 2
    assert gmail.events.count(("apply_label", "c1", "lbl-1")) == 2


def test_fake_gmail_returns_the_full_injected_list():
    """Job tests do not page. FakeGmail returns the whole list it was given."""
    messages = [
        _view("c1", "t1", "naoresponda@contabilizei.com.br", "a"),
        _view("c2", "t1", "naoresponda@contabilizei.com.br", "b"),
        _view("c3", "t2", "naoresponda@contabilizei.com.br", "c"),
    ]
    read = [_view("r1", "tr", "noreply@github.com", "[GitHub] done", label_ids=["INBOX"])]
    gmail = FakeGmail(messages, read_messages=read, statuses={"kept": "inbox"})
    assert gmail.list_unread_inbox() == messages
    assert gmail.list_read_inbox() == read
    assert gmail.list_inbox(unread_only=True) == messages
    assert gmail.list_inbox(unread_only=False) == read
    assert gmail.list_inbox() == [*messages, *read]
    gmail.trash_message("r1")
    assert gmail.message_statuses(["r1", "kept", "missing"]) == {"r1": "trash", "kept": "inbox"}


def test_dry_run_counts_without_gmail_or_state_mutations(tmp_path):
    messages = [
        _view("g1", "tg1", "noreply@github.com", "[GitHub] Review"),
        _view("c1", "tc1", "naoresponda@contabilizei.com.br", "sua nota"),
        _view("s1", "ts1", "promo@loja.com", "Oferta"),
    ]
    gmail = FakeGmail(messages)
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"

    result = run(
        JobContext(
            dry_run=True,
            config={
                "gmail": gmail,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )

    assert result.ok is True
    assert result.summary == "email: 1 importantes, 1 arquivados, 0 lixeira, 1 ignorados"
    assert gmail.events == [("list_unread_inbox",), ("list_read_inbox",)]
    assert all("UNREAD" in msg.label_ids for msg in messages)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["items"] == []
    assert state["next_id"] == 1
    assert html_path.exists()


def test_config_dry_run_skips_mutations(tmp_path):
    messages = [_view("g1", "tg1", "noreply@github.com", "[GitHub] Review")]
    gmail = FakeGmail(messages)
    state_path = tmp_path / "state.json"
    html_path = tmp_path / "index.html"

    result = run(
        JobContext(
            dry_run=False,
            config={
                "gmail": gmail,
                "dry_run": True,
                "patterns_path": PATTERNS,
                "state_path": state_path,
                "html_path": html_path,
            },
        )
    )

    assert result.summary == "email: 0 importantes, 1 arquivados, 0 lixeira, 0 ignorados"
    assert gmail.events == [("list_unread_inbox",), ("list_read_inbox",)]
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["items"] == []


def test_uses_gmail_client_when_no_fake_injected(monkeypatch, tmp_path):
    service = object()
    calls: list[tuple] = []
    msg = _view("g1", "tg1", "noreply@github.com", "[GitHub] ping")

    def build_gmail_service():
        return service

    def list_unread_inbox(svc, max_results=50):
        calls.append(("list_unread_inbox", svc, max_results))
        return [msg]

    def ensure_label(svc, name):
        calls.append(("ensure_label", svc, name))
        return "LBL1"

    def apply_label(svc, msg_id, label_id):
        calls.append(("apply_label", svc, msg_id, label_id))

    def archive_message(svc, msg_id):
        calls.append(("archive_message", svc, msg_id))

    def list_inbox(svc, *, unread_only=None, max_total=500, page_size=500):
        calls.append(("list_inbox", svc, unread_only, max_total))
        return []

    monkeypatch.setattr(email_run, "build_gmail_service", build_gmail_service, raising=False)
    monkeypatch.setattr(email_run, "list_unread_inbox", list_unread_inbox, raising=False)
    monkeypatch.setattr(email_run, "list_inbox", list_inbox, raising=False)
    monkeypatch.setattr(email_run, "ensure_label", ensure_label, raising=False)
    monkeypatch.setattr(email_run, "apply_label", apply_label, raising=False)
    monkeypatch.setattr(email_run, "archive_message", archive_message, raising=False)

    result = run(
        JobContext(
            dry_run=False,
            config={
                "patterns_path": PATTERNS,
                "state_path": tmp_path / "state.json",
                "html_path": tmp_path / "index.html",
            },
        )
    )

    assert result.ok is True
    assert result.summary == "email: 0 importantes, 1 arquivados, 0 lixeira, 0 ignorados"
    assert calls == [
        ("list_unread_inbox", service, 50),
        ("ensure_label", service, "Dev/GitHub"),
        ("apply_label", service, "g1", "LBL1"),
        ("archive_message", service, "g1"),
        ("list_inbox", service, False, 500),
    ]
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert state["items"] == []


@pytest.mark.parametrize("subject", [
    "Cupom fiscal",
    "Boleto com desconto",
    "Oferta de renegociação",
    "Desconto na anuidade",
])
def test_fiscal_bill_and_debt_subjects_are_not_trashed(tmp_path, subject):
    msg = _view("b1", "tb1", "promo@loja.com", subject, age_days=40)
    gmail = FakeGmail([msg])

    result, _state, _html = _run(tmp_path, gmail)

    assert result.summary == "email: 0 importantes, 0 arquivados, 0 lixeira, 1 ignorados"
    assert ("trash_message", "b1") not in gmail.events


def test_old_unread_promo_is_trashed_and_counted(tmp_path):
    msg = _view("p1", "tp1", "promo@loja.com", "Oferta velha", age_days=10)
    gmail = FakeGmail([msg])

    result, state, html = _run(tmp_path, gmail)

    assert result.ok is True
    assert result.exceptions == []
    assert result.summary == "email: 0 importantes, 0 arquivados, 1 lixeira, 0 ignorados"
    assert ("trash_message", "p1") in gmail.events
    assert ("archive_message", "p1") not in gmail.events
    assert not any(event[0] == "mark_as_read" for event in gmail.events)
    assert "UNREAD" in msg.label_ids
    assert state["items"] == []
    assert "Oferta velha" not in html


def test_trash_forbidden_skips_promo_that_mentions_fatura(tmp_path):
    msg = _view("f1", "tf1", "promo@loja.com", "Oferta da sua fatura", age_days=10)
    gmail = FakeGmail([msg])
    _write_state(tmp_path / "state.json", [
        _row(1, "f1", "tf1", "em aberto", subject="Oferta da sua fatura"),
    ])

    result, state, _html = _run(tmp_path, gmail)

    assert result.summary == "email: 0 importantes, 0 arquivados, 0 lixeira, 1 ignorados"
    assert ("trash_message", "f1") not in gmail.events
    assert ("archive_message", "f1") not in gmail.events
    assert state["next_id"] == 2
    assert state["items"][0]["status"] == "em aberto"
    assert "UNREAD" in msg.label_ids


def test_dry_run_counts_trash_without_calling_gmail(tmp_path):
    gmail = FakeGmail([
        _view("p1", "tp1", "promo@loja.com", "Oferta velha", age_days=10),
    ])

    result, state, html = _run(tmp_path, gmail, dry_run=True)

    assert result.summary == "email: 0 importantes, 0 arquivados, 1 lixeira, 0 ignorados"
    assert gmail.events == [("list_unread_inbox",), ("list_read_inbox",)]
    assert state["items"] == []
    assert "Oferta velha" not in html


def test_read_faxina_archives_and_trashes_without_summary_rows(tmp_path):
    unread = [_view("c1", "tc1", "naoresponda@contabilizei.com.br", "sua nota")]
    read = [
        _view("g1", "tg1", "noreply@github.com", "[GitHub] Review", label_ids=["INBOX"]),
        _view("p1", "tp1", "promo@loja.com", "Oferta velha", age_days=10, label_ids=["INBOX"]),
        _view("f1", "tf1", "promo@loja.com", "Oferta da sua fatura", age_days=10, label_ids=["INBOX"]),
        _view("y1", "ty1", "promo@loja.com", "Oferta de hoje", age_days=1, label_ids=["INBOX"]),
        _view("c2", "tc2", "naoresponda@contabilizei.com.br", "nota lida", label_ids=["INBOX"]),
    ]
    gmail = FakeGmail(unread, read_messages=read)

    result, state, html = _run(tmp_path, gmail)

    assert result.summary == (
        "email: 1 importantes, 1 arquivados, 1 lixeira, 2 ignorados, faxina: 2"
    )
    assert gmail.events == [
        ("list_unread_inbox",),
        ("ensure_label", "Finanças/Contas", "lbl-1"),
        ("apply_label", "c1", "lbl-1"),
        ("list_read_inbox",),
        ("ensure_label", "Dev/GitHub", "lbl-2"),
        ("apply_label", "g1", "lbl-2"),
        ("archive_message", "g1"),
        ("trash_message", "p1"),
    ]
    assert [item["message_id"] for item in state["items"]] == ["c1"]
    assert "sua nota" in html
    assert "[GitHub] Review" not in html
    assert "Oferta velha" not in html
    assert "nota lida" not in html
    assert "UNREAD" in unread[0].label_ids
    assert read[0].label_ids == ["INBOX"]
    assert not any(event[0] == "mark_as_read" for event in gmail.events)


def test_dry_run_faxina_counts_without_archive_or_trash(tmp_path):
    gmail = FakeGmail(
        [],
        read_messages=[
            _view("g1", "tg1", "noreply@github.com", "[GitHub] Review", label_ids=["INBOX"]),
            _view("p1", "tp1", "promo@loja.com", "Oferta velha", age_days=10, label_ids=["INBOX"]),
        ],
    )

    result, state, _html = _run(tmp_path, gmail, dry_run=True)

    assert result.summary == (
        "email: 0 importantes, 1 arquivados, 1 lixeira, 0 ignorados, faxina: 2"
    )
    assert gmail.events == [("list_unread_inbox",), ("list_read_inbox",)]
    assert state["items"] == []


def test_refresh_open_items_from_gmail_status_map(tmp_path):
    gmail = FakeGmail([], statuses={
        "m-trash": "trash",
        "m-arch": "archived",
        "m-open": "inbox",
        "m-done": "trash",
        "t-gone": "archived",
        "m-wins": "inbox",
        "t-wins": "trash",
    })
    _write_state(tmp_path / "state.json", [
        _row(1, "m-trash", "t-trash", "em aberto", subject="Foi para lixeira"),
        _row(2, "m-arch", "t-arch", "em aberto", subject="Saiu da inbox"),
        _row(3, "m-open", "t-open", "em aberto", subject="Ainda na inbox"),
        _row(4, "m-done", "t-done", "concluído", subject="Ja concluido"),
        _row(5, "m-miss", "t-miss", "em aberto", subject="Sem mapa"),
        _row(6, "m-via", "t-gone", "em aberto", subject="Thread arquivada"),
        _row(7, "m-wins", "t-wins", "em aberto", subject="Mensagem ainda na inbox"),
    ], next_id=8)

    result, state, html = _run(tmp_path, gmail)

    assert result.summary == "email: 0 importantes, 0 arquivados, 0 lixeira, 0 ignorados"
    assert [item["status"] for item in state["items"]] == [
        "apagado",
        "arquivado",
        "em aberto",
        "concluído",
        "em aberto",
        "arquivado",
        "em aberto",
    ]
    assert state["next_id"] == 8
    assert "Foi para lixeira" in html and "apagado" in html
    assert "Saiu da inbox" in html and "arquivado" in html
    assert "Ja concluido" in html and "concluído" in html
    assert gmail.events == [("list_unread_inbox",), ("list_read_inbox",)]


def test_trashing_open_row_refreshes_status_to_apagado(tmp_path):
    gmail = FakeGmail([
        _view("p1", "tp1", "promo@loja.com", "Oferta velha", age_days=10),
    ])
    _write_state(tmp_path / "state.json", [
        _row(4, "p1", "tp1", "em aberto", subject="Oferta velha"),
    ], next_id=5)

    result, state, html = _run(tmp_path, gmail)

    assert result.summary == "email: 0 importantes, 0 arquivados, 1 lixeira, 0 ignorados"
    assert ("list_unread_inbox",) in gmail.events
    assert ("trash_message", "p1") in gmail.events
    assert gmail.events.index(("trash_message", "p1")) < gmail.events.index(("list_read_inbox",))
    assert [item["status"] for item in state["items"]] == ["apagado"]
    assert state["next_id"] == 5
    assert "apagado" in html


class _LabelService:
    """Minimal users.messages.get stand-in for the live adapter."""

    def __init__(self, labels_by_id, *, error_status=None):
        self.labels_by_id = labels_by_id
        self.error_status = error_status
        self.gets = []

    def users(self):
        return self

    def messages(self):
        return self

    def get(self, **kwargs):
        self.gets.append(kwargs)
        if self.error_status is not None:
            resp = type("Resp", (), {"status": self.error_status, "reason": "err"})()
            raise HttpError(resp, b"nope")
        msg_id = kwargs["id"]
        if msg_id not in self.labels_by_id:
            resp = type("Resp", (), {"status": 404, "reason": "Not Found"})()
            raise HttpError(resp, b"missing")
        payload = {"id": msg_id, "labelIds": self.labels_by_id[msg_id]}

        class _Exec:
            def execute(_self):
                return payload

        return _Exec()


def test_live_gmail_status_map_reads_labels_without_marking_read():
    service = _LabelService({
        "open": ["INBOX", "UNREAD"],
        "bin": ["TRASH"],
        "filed": ["Label_1"],
    })
    gmail = email_run._LiveGmail(service)

    assert gmail.message_statuses(["open", "bin", "filed", "gone"]) == {
        "open": "inbox",
        "bin": "trash",
        "filed": "archived",
        "gone": "archived",
    }
    assert service.gets[0]["userId"] == "me"
    assert service.gets[0]["format"] == "minimal"
    assert not any(call.get("format") == "full" for call in service.gets)


def test_live_gmail_status_map_reraises_api_errors():
    service = _LabelService({}, error_status=500)
    gmail = email_run._LiveGmail(service)

    with pytest.raises(HttpError):
        gmail.message_statuses(["x"])
