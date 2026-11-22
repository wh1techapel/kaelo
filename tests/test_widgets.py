"""Test komponen kecil, termasuk regresi B1 dan B2 dari audit CP2-R.1."""

from collections.abc import Iterator

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout, QWidget

from kaelo.ui.theme import EMBER, Space, apply_theme
from kaelo.ui.widgets import ElevatedSurface, OrbAvatar, StatusBadge, TextLabel

URL = "https://example.com/" + "a" * 120


@pytest.fixture(params=[EMBER, None], ids=["ember", "high_contrast"])
def stage(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[QWidget]:
    apply_theme(qapp, request.param)
    root = QWidget()
    column = QVBoxLayout(root)
    column.setContentsMargins(0, 0, 0, 0)
    root.resize(280, 500)
    yield root
    root.close()
    root.deleteLater()


def place(qapp: QApplication, stage: QWidget, widget: QWidget) -> None:
    stage.layout().addWidget(widget)
    stage.layout().addStretch()
    stage.show()
    for _ in range(3):
        qapp.processEvents()


# B1


def test_status_is_announced_as_shown(qapp: QApplication, stage: QWidget) -> None:
    badge = StatusBadge("Belum mulai")

    badge.setText("Terjeda")

    assert badge.text() == "Terjeda"
    assert badge.accessibleName() == "Status: Terjeda"


# B2


@pytest.mark.parametrize("role", ["body", "step", "caption"])
@pytest.mark.parametrize(
    "text",
    [URL, "W" * 160, "Buka " + URL + " lalu klik OK", "設定" * 60, "👩‍💻" * 40],
    ids=["url", "wide", "mixed", "cjk", "emoji"],
)
def test_long_tokens_wrap_inside_the_width(
    qapp: QApplication, stage: QWidget, role: str, text: str
) -> None:
    label = TextLabel(text, role)
    place(qapp, stage, label)

    assert label.width() <= 280
    assert label.minimumSizeHint().width() <= 80
    assert label.height() >= label.heightForWidth(label.width())
    lines = label.visual_lines(label.width())
    assert len(lines) > 1
    assert "".join(lines).replace(" ", "") == text.replace(" ", "")
    metrics = label.fontMetrics()
    for line in lines:
        assert metrics.horizontalAdvance(line.rstrip()) <= label.contentsRect().width() + 2


def test_normal_sentences_still_break_between_words(qapp: QApplication, stage: QWidget) -> None:
    text = "Klik tombol tambah di bawah panel Sources lalu pilih perangkat kamera kamu"
    label = TextLabel(text, "step")
    place(qapp, stage, label)

    lines = label.visual_lines(label.width())

    words = [word for line in lines for word in line.split()]
    assert len(lines) > 1
    assert words == text.split()


def test_line_breaks_are_kept(qapp: QApplication, stage: QWidget) -> None:
    label = TextLabel("Satu\nDua\n\nEmpat")
    place(qapp, stage, label)

    assert [line.strip() for line in label.visual_lines(label.width())] == ["Satu", "Dua", "", "Empat"]


def test_height_follows_new_text(qapp: QApplication, stage: QWidget) -> None:
    label = TextLabel("Pendek")
    place(qapp, stage, label)
    before = label.height()

    label.setText(URL)
    for _ in range(3):
        qapp.processEvents()

    assert label.height() > before
    assert label.height() >= label.heightForWidth(label.width())


def test_markup_is_shown_as_text(qapp: QApplication, stage: QWidget) -> None:
    markup = '<b>Klik</b><img src="file://server/share/x.png">'
    label = TextLabel(markup)
    place(qapp, stage, label)

    assert "".join(label.visual_lines(label.width())).replace(" ", "") == markup.replace(" ", "")


def test_short_text_does_not_wrap_by_itself(qapp: QApplication, stage: QWidget) -> None:
    label = TextLabel("Belum ada langkah", "step")
    place(qapp, stage, label)

    assert len(label.visual_lines(label.sizeHint().width())) == 1


@pytest.mark.parametrize("text", ["", "Kaelo"])
def test_label_paints_without_error(qapp: QApplication, stage: QWidget, text: str) -> None:
    label = TextLabel(text)
    place(qapp, stage, label)

    image = label.grab().toImage()

    shades = {
        image.pixelColor(x, y).name() for x in range(image.width()) for y in range(image.height())
    }
    assert (len(shades) > 1) == bool(text)


def test_bubble_text_uses_the_bubble_color(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    bubble = QFrame()
    bubble.setProperty("variant", "message_user")
    column = QVBoxLayout(bubble)
    label = TextLabel("Bantu tambahkan webcam")
    column.addWidget(label)
    bubble.resize(300, 60)
    bubble.show()
    qapp.processEvents()

    assert label.palette().color(label.foregroundRole()) == QColor(EMBER.on_strong)
    bubble.close()


# Surface dengan shadow


def test_elevated_surface_has_shadow_and_focus_state(qapp: QApplication, stage: QWidget) -> None:
    surface = ElevatedSurface()
    surface.setMinimumHeight(100)
    place(qapp, stage, surface)
    resting = surface.grab().toImage()

    outside = resting.pixelColor(surface.width() // 2, surface.height() - 3)
    assert outside.name() != resting.pixelColor(0, 0).name()
    assert surface.contentsMargins().bottom() >= Space.M

    surface.set_focused(True)
    qapp.processEvents()

    assert surface.grab().toImage() != resting


# High Contrast (isu R.4, diperbaiki R.6)


def test_user_bubble_has_a_border_in_high_contrast(qapp: QApplication) -> None:
    apply_theme(qapp, None)
    bubble = QFrame()
    bubble.setProperty("variant", "message_user")
    QVBoxLayout(bubble).addWidget(TextLabel("Bantu tambahkan webcam"))
    bubble.resize(300, 60)
    bubble.show()
    qapp.processEvents()

    image = bubble.grab().toImage()

    edge = image.pixelColor(0, bubble.height() // 2)
    assert edge == bubble.palette().windowText().color()
    bubble.close()


def test_avatar_uses_only_system_colors_in_high_contrast(qapp: QApplication) -> None:
    apply_theme(qapp, None)
    avatar = OrbAvatar()
    # Seperti High Contrast Black: semua campuran hitam dan kuning punya biru 0.
    palette = avatar.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#000000"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#FFFF00"))
    avatar.setPalette(palette)
    avatar.show()
    qapp.processEvents()

    image = avatar.grab().toImage()
    pixels = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())]

    assert all(pixel.blue() == 0 for pixel in pixels if pixel.alpha() == 255)
    assert any(pixel.red() > 200 and pixel.green() > 200 for pixel in pixels)
    avatar.close()


def test_avatar_keeps_ember_colors_outside_high_contrast(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    avatar = OrbAvatar()
    avatar.show()
    qapp.processEvents()

    image = avatar.grab().toImage()

    center = image.pixelColor(image.width() // 2, image.height() - 4)
    assert center.blue() > 0
    avatar.close()
