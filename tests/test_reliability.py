"""CP9: privasi dan keandalan di alur lengkap. Tanpa jaringan, tanpa layar asli."""

import threading

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from waiting import wait_until

from kaelo.ai.provider import AIError, Answer, ErrorKind
from kaelo.screen.apps import looks_sensitive
from kaelo.tutor.controller import State
from kaelo.ui.window_coordinator import (
    AI_ERRORS,
    SENSITIVE_NOTICE,
    USAGE_NONE,
)
from screen_fakes import OBS
from test_ai_flow import Kaelo, guide, kaelo, settle, start, wait_for  # noqa: F401
from test_ask_and_verify import AnsweringAI, ask, asking, replies  # noqa: F401


@pytest.mark.parametrize(
    ("title", "sensitive"),
    [
        ("Sign in to your account - Google Chrome", True),
        ("Masukkan kata sandi", True),
        ("Kode verifikasi - WhatsApp", True),
        ("Checkout - Tokopedia - Microsoft Edge", True),
        ("Login", True),
        ("Spotify Premium", False),
        ("Loginov - Wikipedia", False),  # kata di dalam kata lain tidak dihitung
        ("OBS 32.1.2 - Profil: Untitled", False),
    ],
)
def test_sensitive_titles(title: str, sensitive: bool) -> None:
    assert looks_sensitive(title) is sensitive


def test_stop_while_thinking_drops_the_late_answer(qapp: QApplication, kaelo: Kaelo) -> None:  # noqa: F811
    kaelo.ai.gate = threading.Event()
    start(qapp, kaelo, guide("Klik."))
    assert wait_until(lambda: len(kaelo.ai.requests) == 1)

    kaelo.compact.end_button.click()
    settle(qapp)
    kaelo.ai.gate.set()
    QTest.qWait(200)
    settle(qapp)

    assert kaelo.controller.state is State.STOPPED
    assert not kaelo.overlay.isVisible()
    assert not kaelo.coordinator.changes.armed
    assert not kaelo.compact.isVisible()
    assert len(kaelo.ai.requests) == 1  # tidak ada permintaan baru


def test_pause_stops_looking_and_sending(qapp: QApplication, kaelo: Kaelo) -> None:  # noqa: F811
    kaelo.coordinator.changes._threaded = False
    start(qapp, kaelo, guide("Klik."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    kaelo.compact.pause_button.click()
    settle(qapp)
    grabbed = len(kaelo.screen.grabber.grabbed)

    kaelo.coordinator.changes._tick()
    QTest.qWait(50)

    assert kaelo.controller.state is State.PAUSED
    assert not kaelo.overlay.isVisible()
    assert len(kaelo.screen.grabber.grabbed) == grabbed
    assert len(kaelo.ai.requests) == 1


def test_stop_while_answering_drops_the_answer(qapp: QApplication, asking: Kaelo) -> None:  # noqa: F811
    start(qapp, asking, guide("Klik."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answer_gate = threading.Event()
    asking.ai.answers.append(Answer("Terlambat."))
    ask(qapp, asking, "Di mana?")

    asking.compact.end_button.click()
    settle(qapp)
    asking.ai.answer_gate.set()
    QTest.qWait(200)
    settle(qapp)

    assert "Terlambat." not in replies(asking)
    assert not asking.compact.answer_thinking.isVisible()


@pytest.mark.parametrize("kind", [ErrorKind.TIMEOUT, ErrorKind.NETWORK, ErrorKind.INVALID,
                                  ErrorKind.MODEL, ErrorKind.QUOTA, ErrorKind.SERVER])
def test_every_failure_keeps_kaelo_usable(
    qapp: QApplication, kaelo: Kaelo, kind: ErrorKind  # noqa: F811
) -> None:
    start(qapp, kaelo, AIError(kind))
    wait_for(qapp, kaelo, State.ERROR)

    assert kaelo.compact.status_label.text() == AI_ERRORS[kind]
    assert not kaelo.overlay.isVisible()
    assert kaelo.compact.next_button.isEnabled()  # Coba lagi
    kaelo.ai.replies.append(guide("Klik."))
    kaelo.compact.next_button.click()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)


def test_sensitive_screen_is_warned_once(qapp: QApplication, kaelo: Kaelo) -> None:  # noqa: F811
    start(qapp, kaelo, guide("Klik."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    kaelo.screen.windows.titles[OBS.handle] = "Sign in - OBS"
    kaelo.coordinator.watcher.check()
    settle(qapp)
    assert kaelo.compact.status_label.text() == SENSITIVE_NOTICE
    assert kaelo.controller.state is State.WAITING_FOR_USER  # hanya peringatan

    kaelo.compact.status_label.setText("")
    kaelo.coordinator.watcher.check()
    assert kaelo.compact.status_label.text() == ""  # tidak diulang selama judulnya sama


def test_usage_is_counted_across_sessions(qapp: QApplication, kaelo: Kaelo) -> None:  # noqa: F811
    assert kaelo.coordinator.usage_text() == USAGE_NONE

    start(qapp, kaelo, guide("Klik."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    kaelo.compact.end_button.click()
    settle(qapp)

    text = kaelo.main.settings.values["Pemakaian AI"].text()
    assert text.startswith("1 permintaan AI")
    assert "Paket gratis" in text
    assert "Memakai 1 permintaan AI." in kaelo.session.current.messages[-1].text


def test_paid_usage_shows_an_estimate(qapp: QApplication, kaelo: Kaelo) -> None:  # noqa: F811
    kaelo.ai.paid = True
    kaelo.coordinator._requests_before = 4

    assert "perkiraan sekitar Rp100" in kaelo.coordinator.usage_text()
