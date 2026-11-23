"""Test CP2: overlay highlight click-through dan kontrolnya di panel.

Test ini memeriksa flag, geometri, dan piksel. Klik tembus lintas aplikasi hanya
bisa dibuktikan di Windows asli, lihat docs/CHECKPOINTS.md.
"""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from kaelo.tutor.demo_replies import DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.overlay_demo import demo_rect, enable_overlay_demo
from kaelo.ui.overlay_window import OverlayWindow, ellipse_box, layout_highlight, ring_rect
from kaelo.ui.theme import EMBER, apply_theme

SCREEN = QRect(0, 0, 1280, 720)
LABEL = QSize(160, 28)


@pytest.fixture(params=[EMBER, None], ids=["ember", "high_contrast"])
def overlay(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[OverlayWindow]:
    # Style sheet aplikasi tidak boleh membuat overlay jadi tidak transparan.
    apply_theme(qapp, request.param)
    layer = OverlayWindow()
    yield layer
    layer.clear_highlight()
    layer.deleteLater()


@pytest.fixture
def panel(qapp: QApplication) -> Iterator[CompactWindow]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    window = CompactWindow(session, DemoResponder(session))
    session.setParent(window)
    window.show()
    window.activateWindow()
    qapp.processEvents()
    yield window
    window.close()
    window.deleteLater()


def safe_target(qapp: QApplication) -> QRect:
    area = qapp.primaryScreen().geometry()
    return QRect(area.x() + 120, area.y() + 120, 160, 80)


# Geometri


@pytest.mark.parametrize(
    "target",
    [
        QRect(500, 300, 120, 40),  # tengah
        QRect(0, 0, 60, 30),  # kiri atas
        QRect(1220, 0, 60, 30),  # kanan atas
        QRect(0, 690, 60, 30),  # kiri bawah
        QRect(1220, 690, 60, 30),  # kanan bawah
        QRect(40, 40, 8, 8),  # tombol sangat kecil
        QRect(20, 20, 600, 660),  # target tinggi
    ],
)
def test_layout_stays_on_screen_and_label_does_not_cover_target(target: QRect) -> None:
    layout = layout_highlight(target, SCREEN, LABEL)

    assert layout is not None
    assert SCREEN.contains(layout.window)
    assert layout.window.contains(layout.ring)
    assert layout.ring.contains(target)
    assert layout.label is not None
    assert layout.window.contains(layout.label)
    assert not layout.label.intersects(target)
    assert not layout.label.intersects(layout.ring)


def test_layout_works_with_negative_screen_origin() -> None:
    screen = QRect(-1920, -40, 1920, 1080)
    target = QRect(-1900, -20, 80, 30)

    layout = layout_highlight(target, screen, LABEL)

    assert layout is not None
    assert screen.contains(layout.window)


def test_window_is_only_as_big_as_the_highlight() -> None:
    target = QRect(500, 300, 120, 40)

    layout = layout_highlight(target, SCREEN, None)

    assert layout is not None
    assert layout.window == ring_rect(target)
    assert layout.window.width() < target.width() * 2


@pytest.mark.parametrize(
    "target", [QRect(500, 300, 120, 40), QRect(500, 300, 30, 30), QRect(400, 300, 600, 24)]
)
def test_ellipse_contains_every_corner_of_the_target(target: QRect) -> None:
    box = ellipse_box(target)
    center = box.center()
    a, b = box.width() / 2, box.height() / 2
    for corner in (target.topLeft(), target.topRight(), target.bottomLeft(), target.bottomRight()):
        dx, dy = corner.x() - center.x(), corner.y() - center.y()
        assert (dx / a) ** 2 + (dy / b) ** 2 < 0.8  # di dalam, dengan jarak


def test_label_is_dropped_when_it_would_cover_the_target() -> None:
    layout = layout_highlight(QRect(20, 20, 1240, 680), SCREEN, LABEL)

    assert layout is not None
    assert layout.label is None


@pytest.mark.parametrize(
    "target",
    [
        QRect(),
        QRect(100, 100, 0, 20),
        QRect(100, 100, -30, 20),
        QRect(100, 100, 3, 3),
        QRect(-10, 100, 60, 30),  # sebagian di luar layar
        QRect(1250, 100, 60, 30),
        QRect(3000, 3000, 60, 30),
        # Jendela topmost selayar dianggap aplikasi fullscreen oleh Windows.
        QRect(0, 0, 1280, 720),
        QRect(4, 4, 1272, 712),
    ],
)
def test_untrustworthy_target_is_rejected(target: QRect) -> None:
    assert layout_highlight(target, SCREEN, LABEL) is None


# Jendela overlay


def test_overlay_never_takes_input_or_focus(overlay: OverlayWindow) -> None:
    flags = overlay.windowFlags()

    for flag in (
        Qt.WindowType.Tool,
        Qt.WindowType.FramelessWindowHint,
        Qt.WindowType.WindowStaysOnTopHint,
        Qt.WindowType.WindowTransparentForInput,
        Qt.WindowType.WindowDoesNotAcceptFocus,
    ):
        assert flags & flag == flag
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert not overlay.testAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
    assert overlay.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_show_and_clear(qapp: QApplication, overlay: OverlayWindow) -> None:
    changes: list[bool] = []
    overlay.highlight_changed.connect(changes.append)
    assert not overlay.isVisible()

    assert overlay.show_highlight(safe_target(qapp), "Klik di sini")
    assert overlay.isVisible()

    overlay.clear_highlight()
    overlay.clear_highlight()
    assert not overlay.isVisible()
    assert changes == [True, False]


def test_invalid_target_removes_the_old_highlight(
    qapp: QApplication, overlay: OverlayWindow
) -> None:
    assert overlay.show_highlight(safe_target(qapp))

    assert not overlay.show_highlight(QRect(99_999, 99_999, 20, 20))

    assert not overlay.isVisible()


def test_screen_change_removes_the_highlight(qapp: QApplication, overlay: OverlayWindow) -> None:
    assert overlay.show_highlight(safe_target(qapp))

    qapp.primaryScreen().geometryChanged.emit(qapp.primaryScreen().geometry())

    assert not overlay.isVisible()


def test_target_stays_fully_transparent(qapp: QApplication, overlay: OverlayWindow) -> None:
    target = safe_target(qapp)
    assert overlay.show_highlight(target)
    qapp.processEvents()

    image = overlay.grab().toImage()
    ratio = image.devicePixelRatio()
    inside = target.translated(-overlay.geometry().topLeft())

    for x in range(inside.left(), inside.right() + 1):
        for y in range(inside.top(), inside.bottom() + 1):
            assert image.pixelColor(int(x * ratio), int(y * ratio)).alpha() == 0, (x, y)
    ring_alphas = [
        image.pixelColor(x, y).alpha()
        for x in range(0, image.width(), 2)
        for y in range(0, image.height(), 2)
    ]
    assert max(ring_alphas) == 255


def test_long_label_is_shortened(qapp: QApplication, overlay: OverlayWindow) -> None:
    target = safe_target(qapp)

    assert overlay.show_highlight(target, "Klik\n" + "x" * 5000)

    assert overlay.width() <= 400
    assert overlay.height() <= ring_rect(target).height() + 40


# Panel


def test_pause_is_only_enabled_after_the_demo_starts(
    panel: CompactWindow, overlay: OverlayWindow
) -> None:
    enable_overlay_demo(panel, overlay)
    assert not panel.pause_button.isEnabled()

    panel.demo_button.click()

    assert panel.pause_button.isEnabled()
    assert "highlight" in panel.pause_button.accessibleDescription()


@pytest.mark.parametrize("way", ["button", "escape", "minimize", "end", "close"])
def test_every_way_out_removes_the_highlight(
    qapp: QApplication, panel: CompactWindow, overlay: OverlayWindow, way: str
) -> None:
    enable_overlay_demo(panel, overlay)
    panel.demo_button.click()
    assert overlay.isVisible()

    if way == "button":
        panel.pause_button.click()
    elif way == "escape":
        panel.activateWindow()
        panel.composer.edit.setFocus()
        qapp.processEvents()
        QTest.keyClick(panel.composer.edit, Qt.Key.Key_Escape)
    elif way == "minimize":
        panel.showMinimized()
        qapp.processEvents()
    elif way == "end":
        panel.end_button.click()
    else:
        panel.close()

    assert not overlay.isVisible()


def test_resume_shows_the_highlight_again(panel: CompactWindow, overlay: OverlayWindow) -> None:
    enable_overlay_demo(panel, overlay)
    panel.demo_button.click()
    panel.pause_button.click()
    assert panel.status_label.text().startswith("Terjeda")

    panel.pause_button.click()

    assert overlay.isVisible()
    assert panel.status_label.text() == ""


def test_lost_highlight_is_not_reported_as_waiting(
    qapp: QApplication, panel: CompactWindow, overlay: OverlayWindow
) -> None:
    enable_overlay_demo(panel, overlay)
    panel.demo_button.click()

    qapp.primaryScreen().geometryChanged.emit(qapp.primaryScreen().geometry())

    assert panel.status_label.text().startswith("Terjeda")


def test_rejected_highlight_is_not_reported_as_waiting(
    panel: CompactWindow, overlay: OverlayWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    enable_overlay_demo(panel, overlay)
    monkeypatch.setattr(overlay, "show_highlight", lambda *args: False)

    panel.demo_button.click()

    assert panel.status_label.text().startswith("Terjeda")


def test_debug_control_is_absent_by_default(panel: CompactWindow) -> None:
    assert panel.demo_button is None
    assert panel.expand_button.isEnabled()


def test_debug_mode_explains_the_missing_expand(
    panel: CompactWindow, overlay: OverlayWindow
) -> None:
    enable_overlay_demo(panel, overlay)

    assert not panel.expand_button.isEnabled()
    assert "belum tersedia" in panel.expand_button.accessibleDescription()


def test_debug_button_shows_a_labelled_highlight(
    panel: CompactWindow, overlay: OverlayWindow
) -> None:
    enable_overlay_demo(panel, overlay)
    assert panel.demo_button is not None
    assert "DEBUG" in panel.demo_button.text()

    panel.demo_button.click()

    assert overlay.isVisible()
    assert "DEBUG" in overlay.label_text
    assert "DEMO" in panel.progress_label.text() or "DEMO" in overlay.label_text


@pytest.mark.parametrize(
    "area", [QRect(0, 0, 911, 464), QRect(0, 0, 1707, 960), QRect(-1920, 0, 1920, 1032)]
)
def test_demo_area_avoids_the_default_panel_position(area: QRect) -> None:
    target = demo_rect(area)

    assert area.contains(target)
    panel_left = area.x() + area.width() - CompactWindow.DEFAULT_SIZE.width() - 24
    assert ring_rect(target).right() < panel_left
    assert target.topLeft() != QPoint(area.x(), area.y())
