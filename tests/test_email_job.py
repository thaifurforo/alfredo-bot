import importlib.util
import json
from pathlib import Path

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


def _view(msg_id: str, thread_id: str, from_addr: str, subject: str) -> EmailMessageView:
    return EmailMessageView(
        id=msg_id,
        thread_id=thread_id,
        from_addr=from_addr,
        subject=subject,
        snippet="",
        label_ids=["INBOX", "UNREAD"],
        internal_date=0,
    )


class FakeGmail:
    def __init__(self, messages: list[EmailMessageView]):
        self.messages = messages
        self.events: list[tuple] = []
        self._labels: dict[str, str] = {}
        self._seq = 1

    def list_unread_inbox(self):
        """Return every injected message. Paging is in gmail_client, not here."""
        self.events.append(("list_unread_inbox",))
        return list(self.messages)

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
    assert result.summary == "email: 2 importantes, 1 arquivados, 1 ignorados"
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
    ]

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [item["thread_id"] for item in state["items"]] == ["tc1", "tc2"]
    assert [item["message_id"] for item in state["items"]] == ["c1", "c2"]
    assert state["next_id"] == 3
    assert state["items"][0]["reason"] == "Nota Contabilizei"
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

    assert first.summary == "email: 1 importantes, 0 arquivados, 0 ignorados"
    assert second.summary == "email: 1 importantes, 0 arquivados, 0 ignorados"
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

    assert result.summary == "email: 2 importantes, 0 arquivados, 0 ignorados"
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

    assert result.summary == "email: 2 importantes, 0 arquivados, 0 ignorados"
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
    gmail = FakeGmail(messages)
    assert gmail.list_unread_inbox() == messages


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
    assert result.summary == "email: 1 importantes, 1 arquivados, 1 ignorados"
    assert gmail.events == [("list_unread_inbox",)]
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

    assert result.summary == "email: 0 importantes, 1 arquivados, 0 ignorados"
    assert gmail.events == [("list_unread_inbox",)]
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

    monkeypatch.setattr(email_run, "build_gmail_service", build_gmail_service, raising=False)
    monkeypatch.setattr(email_run, "list_unread_inbox", list_unread_inbox, raising=False)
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
    assert result.summary == "email: 0 importantes, 1 arquivados, 0 ignorados"
    assert calls == [
        ("list_unread_inbox", service, 50),
        ("ensure_label", service, "Dev/GitHub"),
        ("apply_label", service, "g1", "LBL1"),
        ("archive_message", service, "g1"),
    ]
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert state["items"] == []
