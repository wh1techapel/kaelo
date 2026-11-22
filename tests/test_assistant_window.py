"""Test panel utama Kaelo."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from kaelo.ui.assistant_window import AssistantWindow, fit_to_screen, right_edge_position
from kaelo.ui.theme import DARK, LIGHT, apply_theme
from kaelo.ui.widgets import Divider


@pytest.fixture(params=[DARK, LIGHT, None], ids=["dark", "light", "high_contrast"])
def window(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[AssistantWindow]:
    apply_theme(qapp, request.param)
    panel = AssistantWindow()
    panel.show()
    panel.activateWindow()
    qapp.processEvents()
    yield panel
    panel.close()
    panel.deleteLater()


def settle(qapp: QApplication) -> None:
    # Label yang word-wrap butuh lebih dari satu putaran layout.
    for _ in range(3):
        qapp.processEvents()


def is_inside(child: QWidget, parent: QWidget) -> bool:
    return parent.rect().contains(QRect(child.mapTo(parent, QPoint(0, 0)), child.size()))


def assert_no_clipped_labels(window: AssistantWindow) -> None:
    for label in window.findChildren(QLabel):
        if label.wordWrap():
            assert label.height() >= label.heightForWidth(label.width()), label.text()
        else:
            assert label.width() >= label.sizeHint().width(), label.text()


def test_initial_state_is_idle_and_honest(window: AssistantWindow) -> None:
    assert window.windowTitle() == "Kaelo"
    assert "Belum mulai" in window.status_badge.text()
    assert window.step_title.text() == "Belum ada langkah"
    assert "tidak ada data yang dikirim" in window.privacy_status.text()


def test_unfinished_features_are_disabled_with_a_reason(window: AssistantWindow) -> None:
    unfinished = (
        window.target_select,
        window.start_button,
        window.pause_button,
        window.stop_button,
    )

    for control in unfinished:
        assert not control.isEnabled()
        assert control.accessibleDescription()
    assert "belum tersedia" in window.availability_note.text()


def test_goal_accepts_typing(window: AssistantWindow) -> None:
    goal = "Bantu tambahkan webcam ke OBS"

    QTest.keyClicks(window.goal_input, goal)

    assert window.goal_input.text() == goal
    assert not window.start_button.isEnabled()


def test_goal_length_is_limited(window: AssistantWindow) -> None:
    window.goal_input.setText("x" * 1000)

    assert len(window.goal_input.text()) == 200


def test_goal_is_focused_first_and_tab_can_return(
    qapp: QApplication, window: AssistantWindow
) -> None:
    assert qapp.focusWidget() is window.goal_input

    QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
    assert qapp.focusWidget() is window.scroll_area

    QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
    assert qapp.focusWidget() is window.goal_input


def test_controls_have_accessible_names(window: AssistantWindow) -> None:
    for control in (window.goal_input, window.target_select, window.scroll_area):
        assert control.accessibleName()
    assert window.status_badge.accessibleName() == "Status: Belum mulai"


def test_window_stays_on_top_but_is_a_normal_window(window: AssistantWindow) -> None:
    flags = window.windowFlags()

    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert not flags & Qt.WindowType.FramelessWindowHint
    assert not flags & Qt.WindowType.WindowTransparentForInput


def test_default_size_needs_no_scrolling(qapp: QApplication, window: AssistantWindow) -> None:
    window.resize(window.DEFAULT_SIZE)
    settle(qapp)

    assert window.scroll_area.verticalScrollBar().maximum() == 0


@pytest.mark.parametrize("size", [(320, 360), (320, 700), (380, 600), (700, 420), (900, 900)])
def test_layout_fits(qapp: QApplication, window: AssistantWindow, size: tuple[int, int]) -> None:
    window.resize(*size)
    settle(qapp)

    assert (window.width(), window.height()) == size
    assert window.scroll_area.horizontalScrollBar().maximum() == 0
    for control in (window.start_button, window.pause_button, window.stop_button):
        assert is_inside(control, window)
        assert control.height() >= 32
        assert control.width() >= control.fontMetrics().horizontalAdvance(control.text())
    assert is_inside(window.privacy_status, window)
    assert_no_clipped_labels(window)


def test_longest_instruction_wraps_at_minimum_size(
    qapp: QApplication, window: AssistantWindow
) -> None:
    # PRD §8.2 membatasi instruksi hingga 160 karakter.
    window.step_title.setText(("Klik tombol tambah di panel Sources. " * 5)[:160])
    window.resize(window.MINIMUM_SIZE)
    settle(qapp)

    assert window.scroll_area.horizontalScrollBar().maximum() == 0
    assert window.scroll_area.verticalScrollBar().maximum() > 0
    assert_no_clipped_labels(window)


@pytest.mark.parametrize("enabled", [False, True])
def test_dropdown_has_a_visible_arrow(
    qapp: QApplication, window: AssistantWindow, enabled: bool
) -> None:
    # Regresi: style sheet QComboBox membuat panah bawaan Qt hilang.
    select = window.target_select
    select.setEnabled(enabled)
    settle(qapp)
    image = select.grab().toImage()
    ratio = image.devicePixelRatio()
    width, height = select.width(), select.height()

    colors = {
        image.pixelColor(int(x * ratio), int(y * ratio)).lightness()
        for x in range(width - 24, width - 5)
        for y in range(height // 2 - 4, height // 2 + 5)
    }

    # Panah nonaktif bawaan Fusion memang redup, jadi batasnya 30 dari 255.
    assert max(colors) - min(colors) > 30


def test_dividers_are_visible(qapp: QApplication, window: AssistantWindow) -> None:
    for divider in window.findChildren(Divider):
        position = divider.mapTo(window, QPoint(divider.width() // 2, 0))
        image = window.grab().toImage()
        ratio = image.devicePixelRatio()
        line = image.pixelColor(int(position.x() * ratio), int(position.y() * ratio))

        assert line != window.palette().window().color()


def test_tab_scrolls_the_goal_into_view(qapp: QApplication, window: AssistantWindow) -> None:
    window.resize(window.MINIMUM_SIZE)
    window.scroll_area.setFocus()
    window.scroll_area.verticalScrollBar().setValue(0)
    settle(qapp)

    QTest.keyClick(window.scroll_area, Qt.Key.Key_Tab)
    settle(qapp)

    assert qapp.focusWidget() is window.goal_input
    assert is_inside(window.goal_input, window.scroll_area.viewport())


@pytest.mark.parametrize(
    "area",
    [
        QRect(0, 0, 1707, 960),
        QRect(0, 0, 911, 464),  # 1366x768 pada 150% dengan taskbar
        QRect(0, 48, 1280, 672),  # taskbar di atas
        QRect(-1920, 0, 1920, 1032),  # origin negatif
    ],
)
def test_initial_position_is_inside_screen(area: QRect) -> None:
    frame = QSize(2, 32)

    client = fit_to_screen(area, AssistantWindow.DEFAULT_SIZE, frame)
    outer = client + frame
    placed = QRect(right_edge_position(area, outer), outer)

    assert area.contains(placed)
    assert placed.center().x() > area.center().x()
    assert client.height() >= AssistantWindow.MINIMUM_SIZE.height()
