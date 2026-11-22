"""Test state percakapan dan balasan simulasi, tanpa UI."""

from collections.abc import Iterator

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from waiting import wait_until

from kaelo.tutor.demo_replies import NOT_CONNECTED, WORKFLOW_OVERVIEW, DemoResponder
from kaelo.tutor.session import MAX_MESSAGE_LENGTH, ConversationSession, Role


@pytest.fixture
def session(qapp: QApplication) -> Iterator[ConversationSession]:
    state = ConversationSession()
    yield state
    state.deleteLater()


def test_starts_empty(session: ConversationSession) -> None:
    assert session.current is None
    assert session.history() == []


def test_first_message_creates_a_conversation(session: ConversationSession) -> None:
    conversation = session.send("  Bantu tambahkan webcam ke OBS \n")

    assert conversation is not None
    assert session.current is conversation
    assert [(m.role, m.text) for m in conversation.messages] == [
        (Role.USER, "Bantu tambahkan webcam ke OBS")
    ]


@pytest.mark.parametrize("text", ["", "   ", "\n\t\n", "x" * (MAX_MESSAGE_LENGTH + 1)])
def test_invalid_message_is_rejected(session: ConversationSession, text: str) -> None:
    assert session.send(text) is None
    assert session.current is None


def test_change_is_announced_before_the_message(session: ConversationSession) -> None:
    events: list[str] = []
    session.current_changed.connect(lambda: events.append(f"changed:{len(session.current.messages)}"))
    session.message_added.connect(lambda *_: events.append("added"))

    session.send("Halo")

    # Kalau urutannya terbalik, pesan pertama digambar dua kali.
    assert events == ["changed:0", "added"]


def test_history_is_newest_first_and_can_be_reopened(session: ConversationSession) -> None:
    first = session.send("Pertama")
    session.start_new()
    second = session.send("Kedua")

    assert session.history() == [second, first]

    session.open(first)
    assert session.current is first
    assert session.history() == [second, first]


def test_equal_text_does_not_merge_conversations(session: ConversationSession) -> None:
    first = session.send("Halo")
    session.start_new()
    second = session.send("Halo")

    assert first != second


def test_title_is_one_short_line(session: ConversationSession) -> None:
    conversation = session.send("Baris satu\nbaris dua " + "x" * 300)

    assert "\n" not in conversation.title
    assert len(conversation.title) <= 60


def test_reply_goes_to_the_conversation_that_asked(session: ConversationSession) -> None:
    responder = DemoResponder(session, delay_ms=20)
    asked = session.send("Pertanyaan lama")
    responder.respond(asked)
    session.start_new()
    other = session.send("Percakapan baru")

    # Menunggu kondisi, bukan waktu tetap: saat PC sibuk timer bisa telat.
    assert wait_until(lambda: len(asked.messages) == 2, 3000)

    assert [m.text for m in asked.messages] == ["Pertanyaan lama", NOT_CONNECTED]
    assert [m.text for m in other.messages] == ["Percakapan baru"]


def test_only_one_reply_at_a_time(session: ConversationSession) -> None:
    responder = DemoResponder(session, delay_ms=20)
    busy: list[bool] = []
    responder.busy_changed.connect(busy.append)
    conversation = session.send("Halo")

    assert responder.respond(conversation)
    assert not responder.respond(conversation)

    QTest.qWait(120)
    assert busy == [True, False]
    assert len(conversation.messages) == 2


def test_demo_replies_do_not_pretend_to_be_ai() -> None:
    assert "AI belum terhubung" in NOT_CONNECTED
    assert "Pandu aku di layar" in NOT_CONNECTED
    assert "tidak membaca layar" in WORKFLOW_OVERVIEW
