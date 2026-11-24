"""Alur panduan dengan AI (CP5) lewat coordinator, memakai AI palsu di thread latar."""

import threading
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from PySide6.QtWidgets import QApplication, QLabel
from screen_fakes import FakeScreen
from shiboken6 import delete
from waiting import wait_until

from kaelo.ai.guidance import GuidanceResult, Status, Target
from kaelo.ai.provider import AIError, ErrorKind, Feedback, GuidanceRequest
from kaelo.screen.windows import Problem
from kaelo.tutor.controller import GuidanceController, State
from kaelo.tutor.demo_replies import CHAT_GUIDE_ONLY, DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.consent_dialog import AGE_NOTE
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow
from kaelo.ui.quick_actions import Action
from kaelo.ui.theme import EMBER, apply_theme
from kaelo.ui.window_coordinator import (
    AI_ERRORS,
    NO_TARGET_NOTICE,
    STAGE_WAIT_AI,
    WindowCoordinator,
)


def guide(instruction: str, status: Status = Status.GUIDE, box: bool = True) -> GuidanceResult:
    return GuidanceResult(
        status=status,
        step_id="ai",
        step_title="Langkah",
        instruction=instruction,
        why="Alasannya.",
        target=Target(method="vision_bbox", label="Tombol Simpan", bbox=(100, 100, 300, 160),
                      confidence=0.8) if box else None,
        expected_observation=f"Setelah: {instruction}",
        verification="Wallpaper baru terlihat." if status is Status.COMPLETE else "",
    )


class ScriptedAI:
    """Jawaban berurutan, dijalankan worker di thread latar seperti Gemini."""

    is_demo = False
    needs_image = True
    supports_back = False
    label = "Gemini (palsu)"

    def __init__(self) -> None:
        self.replies: list[object] = []
        self.requests: list[GuidanceRequest] = []
        self.gate: threading.Event | None = None

    def analyze(self, request: GuidanceRequest) -> GuidanceResult:
        self.requests.append(request)
        if self.gate is not None:
            self.gate.wait(5)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@dataclass
class Kaelo:
    session: ConversationSession
    controller: GuidanceController
    main: MainWindow
    compact: CompactWindow
    overlay: OverlayWindow
    coordinator: WindowCoordinator
    screen: FakeScreen
    ai: ScriptedAI


def settle(qapp: QApplication) -> None:
    for _ in range(5):
        qapp.processEvents()


@pytest.fixture
def kaelo(qapp: QApplication) -> Iterator[Kaelo]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    responder = DemoResponder(session, delay_ms=0)
    ai = ScriptedAI()
    controller = GuidanceController(ai, max_requests=3)
    main = MainWindow(session, responder)
    main.set_ai(ai.label)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    screen = FakeScreen()
    coordinator = WindowCoordinator(
        main, compact, overlay, controller,
        windows=screen.windows, capture=screen.service(), leave=lambda: None,
    )
    main.show()
    settle(qapp)
    yield Kaelo(session, controller, main, compact, overlay, coordinator, screen, ai)
    coordinator.worker.cancel()
    for item in (coordinator, overlay, compact, main, controller, session):
        delete(item)
    settle(qapp)


def start(qapp: QApplication, kaelo: Kaelo, *replies: object) -> None:
    kaelo.ai.replies.extend(replies)
    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)
    kaelo.coordinator.consent.agree.setChecked(True)
    kaelo.coordinator.consent.start_button.click()
    settle(qapp)


def wait_for(qapp: QApplication, kaelo: Kaelo, state: State) -> None:
    assert wait_until(lambda: kaelo.controller.state is state), kaelo.controller.state
    settle(qapp)


def test_consent_says_the_image_goes_to_gemini(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)

    dialog = kaelo.coordinator.consent
    text = " ".join(label.text() for label in dialog.findChildren(QLabel))
    assert "dikirim ke Google Gemini (palsu)" in text
    assert "boleh memakai gambar ini untuk melatih AI" in text
    assert AGE_NOTE in text
    assert "18 tahun ke atas" in dialog.agree.text()
    assert "demo" not in text.lower()


def test_first_look_shows_thinking_then_the_step(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.ai.gate = threading.Event()
    start(qapp, kaelo, guide("Klik Personalization."))

    assert kaelo.controller.state is State.ANALYZING
    assert kaelo.compact.isVisible() and not kaelo.main.isVisible()
    # R.2: indikator berpikir menggantikan judul, dengan tahap yang benar-benar terjadi.
    assert kaelo.compact.thinking.isVisible()
    # Tahap nyata berurutan: membawa jendela ke depan, melihat, lalu menunggu Gemini.
    assert kaelo.compact.thinking.stage.startswith("Membawa")
    assert wait_until(lambda: kaelo.compact.thinking.stage == STAGE_WAIT_AI)
    assert not kaelo.compact.step_title.isVisible()
    assert not kaelo.compact.next_button.isVisible()
    assert not kaelo.overlay.isVisible()

    kaelo.ai.gate.set()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    assert not kaelo.compact.thinking.isVisible()
    assert kaelo.compact.step_title.isVisible()

    assert kaelo.compact.step_title.text() == "Klik Personalization."
    assert kaelo.compact.progress_label.text() == "Langkah 1"
    assert kaelo.compact.next_button.text() == "Sudah kuklik"
    assert kaelo.compact.restart_button.text() == "Periksa lagi"
    assert not kaelo.compact.back_button.isVisible()
    assert "DEMO" not in kaelo.compact.status_label.text()
    assert kaelo.overlay.isVisible()
    assert kaelo.overlay.label_text == "1. Tombol Simpan"
    assert "1 dari 3" in kaelo.compact.usage_label.text()


def test_the_window_image_is_sent_without_kaelo(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo, guide("Klik."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    request = kaelo.ai.requests[0]
    assert request.image[:2] == b"\xff\xd8"
    assert request.image_size == (1080, 1050)
    assert request.feedback is Feedback.START
    assert kaelo.screen.shield.excluded  # Kaelo dikecualikan saat gambar diambil
    assert kaelo.screen.shield.restored == kaelo.screen.shield.excluded


def test_clicked_and_recheck_send_the_right_context(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.session.send("Ganti wallpaper")
    start(qapp, kaelo, guide("Satu."), guide("Dua."), guide("Dua lagi."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    kaelo.compact.next_button.click()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    kaelo.compact.restart_button.click()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    first, clicked, recheck = kaelo.ai.requests
    assert first.goal == "Ganti wallpaper"
    assert (clicked.feedback, clicked.step_number) == (Feedback.CLICKED, 2)
    assert clicked.previous_instructions == ("Satu.",)
    assert clicked.last_expected == "Setelah: Satu."
    assert (recheck.feedback, recheck.step_number) == (Feedback.RECHECK, 2)
    assert kaelo.compact.step_title.text() == "Dua lagi."


def test_uncertain_step_has_no_box_and_says_so(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo, guide("Cari menu Tampilan.", Status.UNCERTAIN, box=False))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    assert not kaelo.overlay.isVisible()
    assert kaelo.compact.status_label.text() == NO_TARGET_NOTICE


def test_covered_window_is_not_sent(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.screen.windows.problem = Problem.COVERED

    start(qapp, kaelo, guide("Klik."))
    wait_for(qapp, kaelo, State.ERROR)

    assert kaelo.ai.requests == []
    assert "jendela lain di atasnya" in kaelo.compact.status_label.text()
    assert kaelo.compact.next_button.text() == "Coba lagi"

    kaelo.screen.windows.problem = None
    kaelo.compact.next_button.click()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    assert len(kaelo.ai.requests) == 1


@pytest.mark.parametrize("kind", [ErrorKind.QUOTA, ErrorKind.NETWORK, ErrorKind.BAD_KEY])
def test_ai_errors_are_explained_with_one_recovery(
    qapp: QApplication, kaelo: Kaelo, kind: ErrorKind
) -> None:
    start(qapp, kaelo, AIError(kind), guide("Klik."))
    wait_for(qapp, kaelo, State.ERROR)

    assert kaelo.compact.status_label.text() == AI_ERRORS[kind]
    assert not kaelo.overlay.isVisible()
    kaelo.compact.next_button.click()  # Coba lagi, tidak otomatis
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)


def test_request_limit_asks_before_spending_more(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo, guide("1."), guide("2."), guide("3."), guide("4."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    for _ in range(2):
        kaelo.compact.next_button.click()
        wait_for(qapp, kaelo, State.WAITING_FOR_USER)

    kaelo.compact.next_button.click()
    settle(qapp)

    assert kaelo.controller.state is State.ERROR
    assert len(kaelo.ai.requests) == 3
    assert "Batas 3 permintaan" in kaelo.compact.status_label.text()
    assert kaelo.compact.next_button.text() == "Lanjutkan"
    kaelo.compact.next_button.click()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    assert "4 dari 6" in kaelo.compact.usage_label.text()


def test_ending_while_waiting_drops_the_late_answer(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.ai.gate = threading.Event()
    start(qapp, kaelo, guide("Terlambat."))

    kaelo.compact.end_button.click()
    kaelo.ai.gate.set()
    wait_until(lambda: not kaelo.coordinator.worker.is_busy, 500)
    settle(qapp)

    assert kaelo.controller.state is State.STOPPED
    assert kaelo.main.isVisible() and not kaelo.compact.isVisible()
    assert not kaelo.overlay.isVisible()
    assert kaelo.compact.step_title.text() != "Terlambat."


def test_completion_shows_the_evidence_and_summary(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo, guide("Klik Simpan."), guide("Selesai.", Status.COMPLETE))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    kaelo.compact.next_button.click()
    wait_for(qapp, kaelo, State.COMPLETED)

    assert kaelo.compact.step_title.text() == "Selesai"
    assert kaelo.compact.step_detail.text() == "Wallpaper baru terlihat."
    kaelo.compact.next_button.click()
    settle(qapp)
    assert kaelo.session.current.messages[-1].text == (
        "Panduan berhasil setelah 1 langkah. Kaelo melihat: Wallpaper baru terlihat."
        " Memakai 2 permintaan AI."
    )


def test_chat_points_to_on_screen_guidance(qapp: QApplication, kaelo: Kaelo) -> None:
    assert kaelo.main.responder.default_reply == CHAT_GUIDE_ONLY
    assert kaelo.main.demo_label.text() == "AI: Gemini (palsu)"


def test_privacy_lines_say_the_image_is_sent(qapp: QApplication, kaelo: Kaelo) -> None:
    # Di mode demo tertulis "tidak dikirim". Di mode AI itu tidak benar lagi.
    assert "dikirim ke Gemini" in kaelo.compact.privacy_status.text()
    assert "tidak dikirim" not in kaelo.compact.privacy_status.text()
    assert "dikirim ke Gemini" in kaelo.main.privacy_status.text()
    assert "Tidak ada data yang dikirim" not in kaelo.main.privacy_status.text()


def test_first_look_has_no_buttons_to_press(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.ai.gate = threading.Event()
    start(qapp, kaelo, guide("Klik."))

    assert not kaelo.compact.next_button.isVisible()
    assert kaelo.compact.thinking.isVisible()
    assert not kaelo.compact.step_title.isVisible()
    assert not kaelo.compact.status_label.isVisible()
    kaelo.ai.gate.set()
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)


def test_free_tier_warning_is_shown(qapp: QApplication, kaelo: Kaelo) -> None:
    # ScriptedAI tidak punya atribut paid, jadi dianggap paket gratis.
    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)

    text = " ".join(label.text() for label in kaelo.coordinator.consent.findChildren(QLabel))
    assert "paket gratis" in text
    assert "petugasnya bisa melihatnya" in text
