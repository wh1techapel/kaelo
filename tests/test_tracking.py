"""CP6: highlight mengikuti jendela target, hilang saat pengguna pindah aplikasi."""

import os
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication
from screen_fakes import OBS, FakeScreen, FakeWindows
from shiboken6 import delete

from kaelo.screen.watcher import AWAY_CHECKS, Presence, TargetWatcher
from kaelo.screen.windows import Problem
from kaelo.tutor.controller import GuidanceController, State
from kaelo.tutor.demo_replies import DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.kaelo_bubble import SIZE, bubble_position
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow
from kaelo.ui.quick_actions import Action
from kaelo.ui.theme import EMBER, apply_theme
from kaelo.ui.window_coordinator import NO_HIGHLIGHT, WindowCoordinator

OWN = os.getpid()
OTHER = 4242  # misalnya Spotify


def settle(qapp: QApplication) -> None:
    for _ in range(5):
        qapp.processEvents()


# Watcher saja


def check_n(watcher: TargetWatcher, times: int) -> None:
    for _ in range(times):
        watcher.check()


def test_presence_follows_the_foreground_window(qapp: QApplication) -> None:
    windows = FakeWindows(foreground=OBS.process_id)
    watcher = TargetWatcher(windows, own_process=OWN)
    watcher.watch(OBS)
    assert watcher.presence is Presence.TARGET

    windows.foreground = OWN
    watcher.check()
    assert watcher.presence is Presence.KAELO

    windows.foreground = OTHER
    check_n(watcher, AWAY_CHECKS)
    assert watcher.presence is Presence.ELSEWHERE
    watcher.stop()


def test_a_quick_glance_elsewhere_is_ignored(qapp: QApplication) -> None:
    windows = FakeWindows(foreground=OBS.process_id)
    watcher = TargetWatcher(windows, own_process=OWN)
    watcher.watch(OBS)
    changes: list[Presence] = []
    watcher.changed.connect(lambda: changes.append(watcher.presence))

    windows.foreground = OTHER
    watcher.check()  # satu pemeriksaan, misalnya klik taskbar sekilas
    windows.foreground = OBS.process_id
    watcher.check()

    assert changes == []
    watcher.stop()


@pytest.mark.parametrize("problem", [Problem.MINIMIZED, Problem.HIDDEN, Problem.GONE])
def test_a_hidden_target_counts_as_elsewhere(qapp: QApplication, problem: Problem) -> None:
    windows = FakeWindows(foreground=OBS.process_id)
    watcher = TargetWatcher(windows, own_process=OWN)
    watcher.watch(OBS)

    windows.problem = problem
    check_n(watcher, AWAY_CHECKS)

    assert watcher.presence is Presence.ELSEWHERE
    assert watcher.state.problem is problem
    watcher.stop()


def test_moving_the_window_is_reported(qapp: QApplication) -> None:
    windows = FakeWindows(foreground=OBS.process_id)
    watcher = TargetWatcher(windows, own_process=OWN)
    watcher.watch(OBS)
    changes: list[QRect] = []
    watcher.changed.connect(lambda: changes.append(watcher.state.rect))

    windows.rect = QRect(200, 150, 1080, 1050)
    watcher.check()
    watcher.check()  # tidak berubah lagi, tidak dilaporkan lagi

    assert changes == [QRect(200, 150, 1080, 1050)]
    watcher.stop()


def test_watching_stops_completely(qapp: QApplication) -> None:
    watcher = TargetWatcher(FakeWindows(), own_process=OWN)
    watcher.watch(OBS)

    watcher.stop()

    assert not watcher.watching


def test_bubble_stays_on_screen() -> None:
    area = QRect(0, 0, 1707, 960)

    inside = bubble_position(QRect(1300, 100, 342, 632), area)
    edge = bubble_position(QRect(1600, -50, 342, 632), area)

    assert area.contains(QRect(inside, QRect(0, 0, SIZE, SIZE).size()))
    assert area.contains(QRect(edge, QRect(0, 0, SIZE, SIZE).size()))


# Lewat coordinator, dengan mock (langsung menjawab)


@dataclass
class Kaelo:
    controller: GuidanceController
    main: MainWindow
    compact: CompactWindow
    overlay: OverlayWindow
    coordinator: WindowCoordinator
    windows: FakeWindows


@pytest.fixture
def kaelo(qapp: QApplication) -> Iterator[Kaelo]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    responder = DemoResponder(session, delay_ms=0)
    controller = GuidanceController()
    main = MainWindow(session, responder)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    screen = FakeScreen()
    coordinator = WindowCoordinator(
        main, compact, overlay, controller,
        windows=screen.windows, capture=screen.service(), leave=lambda: None,
    )
    main.show()
    settle(qapp)
    yield Kaelo(controller, main, compact, overlay, coordinator, screen.windows)
    coordinator.watcher.stop()
    bubble = coordinator.bubble
    for item in (coordinator, bubble, overlay, compact, main, controller, session):
        delete(item)
    settle(qapp)


def start(qapp: QApplication, kaelo: Kaelo) -> None:
    kaelo.main.quick_actions.button(Action.GUIDE).click()
    settle(qapp)
    kaelo.coordinator.consent.agree.setChecked(True)
    kaelo.coordinator.consent.start_button.click()
    settle(qapp)
    assert kaelo.controller.state is State.WAITING_FOR_USER


def switch_to(qapp: QApplication, kaelo: Kaelo, process: int) -> None:
    kaelo.windows.foreground = process
    check_n(kaelo.coordinator.watcher, AWAY_CHECKS)
    settle(qapp)


def test_kaelo_brings_the_target_to_the_front(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    assert kaelo.windows.activated == [OBS]
    assert kaelo.coordinator.watcher.watching


def test_switching_away_hides_the_highlight_and_shrinks_kaelo(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    start(qapp, kaelo)
    assert kaelo.overlay.isVisible()

    switch_to(qapp, kaelo, OTHER)

    assert not kaelo.overlay.isVisible()
    assert kaelo.overlay.has_highlight  # posisi disimpan, tidak dibuang
    assert not kaelo.compact.isVisible()
    assert kaelo.coordinator.bubble.isVisible()
    assert kaelo.controller.state is State.WAITING_FOR_USER  # panduan tidak berhenti


def test_coming_back_restores_everything_without_stealing_focus(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    start(qapp, kaelo)
    switch_to(qapp, kaelo, OTHER)
    activated = len(kaelo.windows.activated)

    switch_to(qapp, kaelo, OBS.process_id)

    assert kaelo.overlay.isVisible()
    assert kaelo.compact.isVisible()
    assert not kaelo.coordinator.bubble.isVisible()
    assert len(kaelo.windows.activated) == activated  # Kaelo tidak memindah fokus sendiri


def test_clicking_the_bubble_returns_to_the_target(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    switch_to(qapp, kaelo, OTHER)

    kaelo.coordinator.bubble.clicked.emit()
    settle(qapp)

    assert kaelo.windows.activated[-1] == OBS
    assert kaelo.compact.isVisible()
    assert not kaelo.coordinator.bubble.isVisible()
    assert kaelo.overlay.isVisible()


def test_highlight_follows_a_moved_window(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    before = kaelo.overlay._layout.target

    kaelo.windows.rect = QRect(150, 120, 1080, 1050)  # piksel fisik, skala 1.5
    kaelo.coordinator.watcher.check()
    settle(qapp)

    after = kaelo.overlay._layout.target
    assert (after.x() - before.x(), after.y() - before.y()) == (60, 40)
    assert kaelo.overlay.isVisible()


def test_covered_target_hides_the_highlight_while_in_kaelo(
    qapp: QApplication, kaelo: Kaelo
) -> None:
    start(qapp, kaelo)

    kaelo.windows.foreground = OWN
    kaelo.windows.problem = Problem.COVERED
    kaelo.coordinator.watcher.check()
    settle(qapp)

    assert not kaelo.overlay.isVisible()
    assert kaelo.compact.isVisible()


def test_closed_target_pauses_with_a_reason(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)

    kaelo.windows.problem = Problem.GONE
    check_n(kaelo.coordinator.watcher, AWAY_CHECKS)
    settle(qapp)

    assert kaelo.controller.state is State.PAUSED
    assert kaelo.compact.isVisible()
    assert kaelo.compact.status_label.text() == NO_HIGHLIGHT[Problem.GONE]


def test_expanded_main_window_is_left_alone(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    kaelo.compact.expand_button.click()
    settle(qapp)

    switch_to(qapp, kaelo, OTHER)

    assert kaelo.main.isVisible()
    assert not kaelo.coordinator.bubble.isVisible()


def test_ending_stops_watching_and_hides_the_bubble(qapp: QApplication, kaelo: Kaelo) -> None:
    start(qapp, kaelo)
    switch_to(qapp, kaelo, OTHER)

    kaelo.controller.stop()
    settle(qapp)

    assert not kaelo.coordinator.watcher.watching
    assert not kaelo.coordinator.bubble.isVisible()
    assert kaelo.main.isVisible()
