"""Test panel contoh layar di compact window (CP3)."""

from collections.abc import Iterator
from datetime import datetime

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from kaelo.screen.capture import Snapshot
from kaelo.ui.snapshot_panel import (
    CAPTURE,
    CAPTURE_AGAIN,
    PREVIEW_MAX_HEIGHT,
    PREVIEW_MAX_WIDTH,
    SnapshotPanel,
    describe,
)
from kaelo.ui.theme import EMBER, apply_theme


def snapshot(width: int = 1600, height: int = 900) -> Snapshot:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#203040"))
    return Snapshot(
        image, QRect(10, 20, width, height), QPoint(0, 0), 1.25, datetime(2026, 11, 22, 14, 2, 5)
    )


@pytest.fixture(params=[EMBER, None], ids=["ember", "high_contrast"])
def panel(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[SnapshotPanel]:
    apply_theme(qapp, request.param)
    root = QWidget()
    QVBoxLayout(root).addWidget(widget := SnapshotPanel())
    root.resize(300, 600)
    root.show()
    qapp.processEvents()
    yield widget
    root.close()
    root.deleteLater()


def test_starts_with_only_the_button(panel: SnapshotPanel) -> None:
    assert panel.capture_button.isVisible()
    assert panel.capture_button.text() == CAPTURE
    for widget in (panel.preview, panel.details, panel.send_to_ai, panel.problem):
        assert not widget.isVisible()


def test_describe_uses_physical_size_scale_and_time() -> None:
    assert describe(snapshot()) == "1600 x 900 px, skala 125%, diambil 14.02.05."


def test_preview_keeps_aspect_and_is_capped(qapp: QApplication, panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot())
    qapp.processEvents()

    assert panel.preview.heightForWidth(300) == round(300 * 900 / 1600)
    assert panel.preview.heightForWidth(2000) == PREVIEW_MAX_HEIGHT
    assert panel.capture_button.text() == CAPTURE_AGAIN


def test_preview_stores_a_small_copy_only(panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot(3840, 2160))

    assert panel.preview._image.width() == PREVIEW_MAX_WIDTH


def test_send_to_ai_is_visible_but_unavailable(qapp: QApplication, panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot())
    qapp.processEvents()

    assert panel.send_to_ai.isVisible()
    assert not panel.send_to_ai.isEnabled()
    assert not panel.send_to_ai.isChecked()
    assert "tidak dikirim" in panel.send_to_ai.accessibleDescription()


def test_preview_is_described_for_screen_readers(panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot())

    assert panel.preview.accessibleName() == "Contoh layar OBS"
    assert "1600 x 900" in panel.preview.accessibleDescription()


def test_problem_replaces_the_old_preview(qapp: QApplication, panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot())

    panel.show_problem("OBS sedang diperkecil.")
    qapp.processEvents()

    assert panel.problem.isVisible()
    assert not panel.preview.isVisible()
    assert not panel.preview.has_image
    assert panel.capture_button.text() == CAPTURE


def test_clear_drops_image_and_message(panel: SnapshotPanel) -> None:
    panel.show_problem("x")
    panel.show_snapshot(snapshot())

    panel.clear()

    assert not panel.preview.has_image
    assert not panel.problem.isVisible()


def test_preview_paints_the_image(qapp: QApplication, panel: SnapshotPanel) -> None:
    panel.show_snapshot(snapshot())
    qapp.processEvents()

    image = panel.preview.grab().toImage()

    center = image.pixelColor(image.width() // 2, image.height() // 2)
    assert center == QColor("#203040")
