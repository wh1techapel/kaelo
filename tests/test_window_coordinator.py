"""Test perpindahan Main, Compact, Main beserta aturan lifecycle CP2-R.1."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest
from PySide6.QtCore import QEvent, QObject, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import delete

from screen_fakes import FakeScreen

from kaelo.screen.windows import Problem
from kaelo.tutor.controller import DEMO_STEP, GuidanceController, State
from kaelo.tutor.demo_replies import DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_demo import demo_rect
from kaelo.ui.overlay_window import OverlayWindow, layout_highlight
from kaelo.ui.quick_actions import Action
from kaelo.ui.theme import EMBER, apply_theme, install_theme
from kaelo.ui.window_coordinator import HIGHLIGHT_LABEL, WindowCoordinator


@dataclass
class Kaelo:
    session: ConversationSession
    controller: GuidanceController
    main: MainWindow
    compact: CompactWindow
    overlay: OverlayWindow
    coordinator: WindowCoordinator
    exits: list[bool]
    screen: FakeScreen


def settle(qapp: QApplication) -> None:
    for _ in range(5):
        qapp.processEvents()


@pytest.fixture
def kaelo(qapp: QApplication) -> Iterator[Kaelo]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    responder = DemoResponder(session, delay_ms=0)
    controller = GuidanceController()
    main = MainWindow(session, responder)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    exits: list[bool] = []
    screen = FakeScreen()
    coordinator = WindowCoordinator(
        main,
        compact,
        overlay,
        controller,
        find_targets=screen.windows.find_targets,
        capture=screen.service(),
        leave=lambda: exits.append(True),
    )
    main.show()
    main.activateWindow()
    settle(qapp)
    yield Kaelo(session, controller, main, compact, overlay, coordinator, exits, screen)
    for item in (coordinator, overlay, compact, main, controller, session):
        delete(item)
    settle(qapp)


def assert_one_window(kaelo: Kaelo, expected: QWidget) -> None:
    assert expected.isVisible()
    assert kaelo.main.isVisible() != kaelo.compact.isVisible()


def open_consent(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)


def start(qapp: QApplication, kaelo: Kaelo) -> None:
    # Lewat tombol yang dipakai pengguna, bukan memanggil controller.
    if kaelo.main.quick_actions.isVisible():
        open_consent(qapp, kaelo)
    else:
        kaelo.main.guide_button.click()
    kaelo.coordinator.consent.agree.setChecked(True)
    kaelo.coordinator.consent.start_button.click()
    settle(qapp)


def expand(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.compact.expand_button.click()
    settle(qapp)


def go_back(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.guide_button.click()
    settle(qapp)


# Izin


def test_kaelo_starts_in_main_without_guidance(kaelo: Kaelo) -> None:
    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.IDLE
    assert not kaelo.overlay.isVisible()


def test_guide_action_asks_for_consent_first(qapp: QApplication, kaelo: Kaelo) -> None:
    open_consent(qapp, kaelo)

    assert kaelo.coordinator.consent.isVisible()
    assert kaelo.controller.state is State.CONSENT_REQUIRED
    assert_one_window(kaelo, kaelo.main)
    assert not kaelo.overlay.isVisible()


@pytest.mark.parametrize("way", ["cancel", "escape", "close"])
def test_refusing_changes_nothing(qapp: QApplication, kaelo: Kaelo, way: str) -> None:
    kaelo.main.composer.prefill("Draf punyaku")
    open_consent(qapp, kaelo)
    dialog = kaelo.coordinator.consent

    if way == "cancel":
        dialog.cancel_button.click()
    elif way == "escape":
        QTest.keyClick(dialog.agree, Qt.Key.Key_Escape)
    else:
        dialog.close()
    settle(qapp)

    assert kaelo.controller.state is State.IDLE
    assert_one_window(kaelo, kaelo.main)
    assert not kaelo.overlay.isVisible()
    assert kaelo.session.history() == []
    assert kaelo.main.composer.text() == "Draf punyaku"


def test_consent_can_be_asked_again_after_refusing(qapp: QApplication, kaelo: Kaelo) -> None:
    open_consent(qapp, kaelo)
    kaelo.coordinator.consent.cancel_button.click()

    start(qapp, kaelo)

    assert_one_window(kaelo, kaelo.compact)


def test_start_without_consent_never_shows_guidance(qapp: QApplication, kaelo: Kaelo) -> None:
    open_consent(qapp, kaelo)

    kaelo.coordinator.consent.start_button.click()
    settle(qapp)

    assert kaelo.controller.state is State.CONSENT_REQUIRED
    assert not kaelo.compact.isVisible()
    assert not kaelo.overlay.isVisible()


def test_consent_opens_the_compact_window_with_a_labelled_highlight(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    start(qapp, kaelo)

    assert_one_window(kaelo, kaelo.compact)
    assert kaelo.compact.step_title.text() == DEMO_STEP.instruction
    assert kaelo.compact.status_badge.text() == "Menunggu klik"
    assert kaelo.compact.expand_button.isEnabled()
    assert kaelo.overlay.isVisible()
    assert "DEMO" in kaelo.overlay.label_text
    assert not kaelo.overlay.geometry().intersects(kaelo.compact.frameGeometry())


def test_the_first_step_is_announced(
    qapp: QApplication, kaelo: Kaelo, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pengumuman dari window yang belum tampil tidak dibacakan.
    announced: list[str] = []
    monkeypatch.setattr(kaelo.compact, "_announce", lambda text: (
        announced.append(text) if kaelo.compact.isVisible() else None
    ))

    start(qapp, kaelo)

    assert any(DEMO_STEP.instruction in text for text in announced)


@pytest.mark.parametrize(
    "area",
    [QRect(0, 0, 1707, 960), QRect(0, 0, 911, 464), QRect(0, 0, 700, 350), QRect(0, 0, 683, 336)],
)
def test_the_demo_warning_is_not_covered_by_the_compact_window(
    qapp: QApplication, area: QRect
) -> None:
    original = qapp.font()
    install_theme(qapp)
    overlay = OverlayWindow()
    _, size = overlay._fit_label(HIGHLIGHT_LABEL)
    layout = layout_highlight(demo_rect(area), area, size)

    compact_left = area.width() - 16 - CompactWindow.DEFAULT_SIZE.width()
    assert layout is not None and layout.label is not None
    assert layout.window.right() < compact_left
    overlay.deleteLater()
    qapp.setFont(original)


# Jeda


@pytest.mark.parametrize("way", ["button", "escape", "minimize"])
def test_pause_clears_the_highlight_and_stays_compact(
    qapp: QApplication, kaelo: Kaelo, way: str
) -> None:
    start(qapp, kaelo)

    if way == "button":
        kaelo.compact.pause_button.click()
    elif way == "escape":
        kaelo.compact.activateWindow()
        settle(qapp)
        QTest.keyClick(kaelo.compact.composer.edit, Qt.Key.Key_Escape)
    else:
        kaelo.compact.showMinimized()
    settle(qapp)

    assert kaelo.controller.state is State.PAUSED
    assert not kaelo.overlay.isVisible()
    assert kaelo.compact.status_badge.text() == "Terjeda"
    assert_one_window(kaelo, kaelo.compact)


def test_resume_shows_the_highlight_again(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.pause_button.click()

    kaelo.compact.pause_button.click()
    settle(qapp)

    assert kaelo.controller.state is State.WAITING_FOR_USER
    assert kaelo.overlay.isVisible()


def test_a_screen_change_pauses(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    qapp.primaryScreen().geometryChanged.emit(qapp.primaryScreen().geometry())

    assert kaelo.controller.state is State.PAUSED
    assert kaelo.compact.status_badge.text() == "Terjeda"


def test_a_rejected_highlight_pauses(
    qapp: QApplication, kaelo: Kaelo, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(kaelo.overlay, "show_highlight", lambda *args: False)

    start(qapp, kaelo)

    assert kaelo.controller.state is State.PAUSED
    assert kaelo.compact.status_badge.text() == "Terjeda"
    assert_one_window(kaelo, kaelo.compact)


# Perbesar (K5)


def test_expand_pauses_and_clears_the_highlight(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    expand(qapp, kaelo)

    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.PAUSED
    assert not kaelo.overlay.isVisible()
    assert kaelo.main.guide_button.isVisible()
    assert kaelo.main.guide_button.text() == "Kembali ke panduan"
    assert kaelo.main.end_guidance_button.isVisible()
    assert "terjeda" in kaelo.main.demo_label.text().lower()


def test_highlight_is_gone_before_main_covers_the_target(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    highlight_when_main_appears: list[bool] = []

    class Spy(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if watched is kaelo.main and event.type() == QEvent.Type.Show:
                highlight_when_main_appears.append(kaelo.overlay.isVisible())
            return False

    spy = Spy()
    kaelo.main.installEventFilter(spy)

    expand(qapp, kaelo)

    kaelo.main.removeEventFilter(spy)
    assert highlight_when_main_appears == [False]


def test_expand_while_paused_stays_paused(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.pause_button.click()

    expand(qapp, kaelo)

    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.PAUSED


def test_back_to_guidance_resumes_without_asking_again(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    expand(qapp, kaelo)

    go_back(qapp, kaelo)

    assert_one_window(kaelo, kaelo.compact)
    assert not kaelo.coordinator.consent.isVisible()
    assert kaelo.controller.state is State.WAITING_FOR_USER
    assert kaelo.overlay.isVisible()


def test_guide_chip_also_returns_to_an_active_guidance(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    expand(qapp, kaelo)

    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)

    assert_one_window(kaelo, kaelo.compact)
    assert not kaelo.coordinator.consent.isVisible()


def test_dragged_position_survives_expand(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.move(20, 30)
    settle(qapp)
    moved = kaelo.compact.pos()

    expand(qapp, kaelo)
    go_back(qapp, kaelo)

    assert kaelo.compact.pos() == moved


def test_a_new_session_opens_at_the_right_edge_again(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    at_the_edge = kaelo.compact.pos()
    kaelo.compact.move(20, 30)
    kaelo.compact.end_button.click()

    start(qapp, kaelo)

    assert kaelo.compact.pos() == at_the_edge


def test_maximized_main_comes_back_maximized(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.showMaximized()
    settle(qapp)
    start(qapp, kaelo)

    expand(qapp, kaelo)

    assert kaelo.main.isMaximized()


def test_minimized_main_comes_back_visible(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.main.setWindowState(Qt.WindowState.WindowMinimized)

    expand(qapp, kaelo)

    assert not kaelo.main.isMinimized()


# Akhiri dan keluar


@pytest.mark.parametrize("way", ["button", "title_bar"])
def test_ending_from_compact_returns_to_main(qapp: QApplication, kaelo: Kaelo, way: str) -> None:
    start(qapp, kaelo)

    if way == "button":
        kaelo.compact.end_button.click()
    else:
        kaelo.compact.close()  # tombol X
    settle(qapp)

    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.STOPPED
    assert not kaelo.overlay.isVisible()
    assert kaelo.controller.target is None
    assert kaelo.exits == []


def test_ending_while_paused(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.pause_button.click()

    kaelo.compact.end_button.click()
    settle(qapp)

    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.STOPPED


def test_ending_from_main(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    expand(qapp, kaelo)

    kaelo.main.end_guidance_button.click()
    settle(qapp)

    assert_one_window(kaelo, kaelo.main)
    assert kaelo.controller.state is State.STOPPED
    assert not kaelo.main.end_guidance_button.isVisible()
    assert kaelo.main.demo_label.text() == "Mode demo"
    assert qapp.focusWidget() is kaelo.main.composer.edit


def test_next_session_asks_again_and_starts_unpaused(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.pause_button.click()
    kaelo.compact.end_button.click()
    settle(qapp)

    open_consent(qapp, kaelo)
    assert kaelo.coordinator.consent.isVisible()
    assert not kaelo.coordinator.consent.agree.isChecked()
    kaelo.coordinator.consent.agree.setChecked(True)
    kaelo.coordinator.consent.start_button.click()
    settle(qapp)

    assert kaelo.compact.status_badge.text() == "Menunggu klik"


@pytest.mark.parametrize("where", ["main", "consent", "expanded"])
def test_closing_main_cleans_up_and_exits(qapp: QApplication, kaelo: Kaelo, where: str) -> None:
    if where == "consent":
        open_consent(qapp, kaelo)
    elif where == "expanded":
        start(qapp, kaelo)
        expand(qapp, kaelo)

    kaelo.main.close()
    settle(qapp)

    assert kaelo.exits == [True]
    assert not kaelo.controller.is_active
    assert kaelo.controller.state is not State.CONSENT_REQUIRED
    for window in (kaelo.main, kaelo.compact, kaelo.overlay, kaelo.coordinator.consent):
        assert not window.isVisible()


@pytest.mark.parametrize("where", ["main", "compact", "paused"])
def test_shutdown_never_flashes_main(qapp: QApplication, kaelo: Kaelo, where: str) -> None:
    if where != "main":
        start(qapp, kaelo)
    if where == "paused":
        kaelo.compact.pause_button.click()
    shown: list[bool] = []

    class Spy(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if watched is kaelo.main and event.type() == QEvent.Type.Show:
                shown.append(True)
            return False

    spy = Spy()
    kaelo.main.installEventFilter(spy)

    kaelo.coordinator.shutdown()
    kaelo.coordinator.shutdown()

    kaelo.main.removeEventFilter(spy)
    assert kaelo.exits == [True]
    assert shown == []
    assert not kaelo.overlay.isVisible()


def test_windows_logoff_does_not_bring_main_back(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    kaelo.coordinator.prepare_for_logoff()
    assert not kaelo.overlay.isVisible()
    kaelo.compact.close()  # Qt menutup semua window saat logoff

    assert not kaelo.main.isVisible()
    assert kaelo.exits == [True]


def test_a_cancelled_logoff_restores_the_normal_exit(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.coordinator.prepare_for_logoff()

    kaelo.coordinator.on_application_state(Qt.ApplicationState.ApplicationActive)
    kaelo.compact.end_button.click()

    assert kaelo.main.isVisible()
    assert kaelo.exits == []


# Percakapan


def test_conversation_is_whole_across_both_windows(qapp: QApplication, kaelo: Kaelo) -> None:
    def ask(window: MainWindow | CompactWindow, text: str) -> None:
        window.composer.prefill(text)
        window.composer.send_button.click()
        QTest.qWait(20)
        settle(qapp)

    ask(kaelo.main, "Dari main")
    conversation = kaelo.session.current
    start(qapp, kaelo)
    ask(kaelo.compact, "Dari compact")
    expand(qapp, kaelo)
    ask(kaelo.main, "Setelah perbesar")
    go_back(qapp, kaelo)
    assert kaelo.compact.conversation.message_texts()[0] == "Setelah perbesar"
    kaelo.compact.end_button.click()
    settle(qapp)

    assert kaelo.session.current is conversation
    assert kaelo.session.history() == [conversation]
    texts = kaelo.main.conversation.message_texts()
    assert [texts[0], texts[2], texts[4]] == ["Dari main", "Dari compact", "Setelah perbesar"]
    assert texts == [message.text for message in conversation.messages]


def test_drafts_survive_both_directions(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.composer.prefill("Draf main")
    start(qapp, kaelo)
    kaelo.compact.composer.prefill("Draf compact")

    expand(qapp, kaelo)
    assert kaelo.main.composer.text() == "Draf main"

    go_back(qapp, kaelo)
    assert kaelo.compact.composer.text() == "Draf compact"


def test_reply_that_arrives_during_a_switch_is_kept(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.composer.prefill("Cepat")
    kaelo.compact.composer.send_button.click()

    kaelo.compact.expand_button.click()
    QTest.qWait(20)
    settle(qapp)

    assert len(kaelo.main.conversation.message_texts()) == 2


def test_hidden_main_does_not_announce_replies(
    qapp: QApplication, kaelo: Kaelo, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Kedua window mendengarkan session, tanpa ini screen reader membaca dua kali.
    announced: list[object] = []
    monkeypatch.setattr(
        "kaelo.ui.main_window.QAccessible.updateAccessibility",
        lambda event: announced.append(event),
    )
    conversation = kaelo.session.send("Halo")
    assert conversation is not None
    start(qapp, kaelo)
    announced.clear()

    kaelo.session.add_reply(conversation, "Balasan")

    # Hanya compact yang mengumumkan.
    assert len(announced) == 1


# Invariant


def ways_to_switch(qapp: QApplication, kaelo: Kaelo) -> list[Callable[[], None]]:
    return [
        lambda: start(qapp, kaelo),
        lambda: expand(qapp, kaelo),
        lambda: go_back(qapp, kaelo),
        lambda: (kaelo.compact.end_button.click(), settle(qapp)),
    ]


def test_hundred_switches_never_leave_zero_or_two_windows(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    fewest = [2]

    class Spy(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if event.type() == QEvent.Type.Hide and watched in (kaelo.main, kaelo.compact):
                # Yang sedang di-hide sudah tidak terhitung visible.
                other = kaelo.compact if watched is kaelo.main else kaelo.main
                fewest.append(int(other.isVisible()))
            return False

    spy = Spy()
    kaelo.main.installEventFilter(spy)
    kaelo.compact.installEventFilter(spy)
    children = len(kaelo.main.findChildren(QObject)) + len(kaelo.compact.findChildren(QObject))
    steps = ways_to_switch(qapp, kaelo)

    for number in range(100):
        steps[number % len(steps)]()

        assert kaelo.main.isVisible() != kaelo.compact.isVisible(), number
        waiting = kaelo.controller.state is State.WAITING_FOR_USER
        assert kaelo.overlay.isVisible() == waiting, number

    kaelo.main.removeEventFilter(spy)
    kaelo.compact.removeEventFilter(spy)
    assert min(fewest) == 1
    assert kaelo.exits == []
    settle(qapp)
    after = len(kaelo.main.findChildren(QObject)) + len(kaelo.compact.findChildren(QObject))
    assert after <= children + 4  # tidak menumpuk objek tiap perpindahan


# Contoh layar (CP3)


def capture_button(kaelo: Kaelo):
    return kaelo.compact.snapshot.capture_button


def test_capture_is_offered_only_during_a_consented_session(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    assert not kaelo.compact.snapshot.isVisibleTo(kaelo.compact)

    start(qapp, kaelo)

    assert capture_button(kaelo).isVisible()
    assert kaelo.controller.target == kaelo.screen.windows.targets[0]


def test_capture_shows_a_local_preview(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    capture_button(kaelo).click()
    settle(qapp)

    panel = kaelo.compact.snapshot
    assert panel.preview.isVisible() and panel.preview.has_image
    assert "1600 x 900 px" in panel.details.text()
    assert "skala 150%" in panel.details.text()
    assert "komputer ini" in panel.details.text()
    assert not panel.send_to_ai.isEnabled()
    assert not panel.send_to_ai.isChecked()


def test_capture_excludes_every_visible_kaelo_window(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    capture_button(kaelo).click()

    excluded = kaelo.screen.shield.excluded[-1]
    assert int(kaelo.compact.winId()) in excluded
    assert int(kaelo.overlay.winId()) in excluded  # highlight tidak boleh ikut terekam
    assert kaelo.screen.shield.restored[-1] == excluded


def test_covered_obs_is_explained_and_old_preview_dropped(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    start(qapp, kaelo)
    capture_button(kaelo).click()
    kaelo.screen.windows.problem = Problem.COVERED

    capture_button(kaelo).click()
    settle(qapp)

    panel = kaelo.compact.snapshot
    assert panel.problem.isVisible()
    assert "jendela lain di atas OBS" in panel.problem.text()
    assert not panel.preview.isVisible()
    assert not panel.preview.has_image


@pytest.mark.parametrize("problem", list(Problem))
def test_every_problem_has_a_message(qapp: QApplication, kaelo: Kaelo, problem: Problem) -> None:
    start(qapp, kaelo)
    kaelo.screen.windows.problem = problem

    capture_button(kaelo).click()

    assert kaelo.compact.snapshot.problem.text()


def test_ending_the_session_drops_the_image(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    capture_button(kaelo).click()

    kaelo.compact.end_button.click()
    settle(qapp)

    assert not kaelo.compact.snapshot.preview.has_image
    assert not kaelo.compact.snapshot.isVisibleTo(kaelo.compact)


def test_capture_after_session_end_does_nothing(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.controller.stop()
    grabbed = len(kaelo.screen.grabber.grabbed)

    kaelo.compact.capture_requested.emit()

    assert len(kaelo.screen.grabber.grabbed) == grabbed


def test_without_obs_guidance_cannot_start(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.screen.windows.targets = []

    start(qapp, kaelo)

    assert kaelo.controller.state is State.CONSENT_REQUIRED
    assert kaelo.coordinator.consent.target_error.isVisible()
    assert kaelo.main.isVisible() and not kaelo.compact.isVisible()
