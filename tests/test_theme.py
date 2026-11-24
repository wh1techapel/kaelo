"""Test design token, kontras, dan state komponen."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QMouseEvent, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kaelo.ui.theme import (
    BROWN,
    CHEVRON_ICON,
    CREAM,
    HIGHLIGHT,
    HIGHLIGHT_OUTLINE,
    HIGHLIGHT_TEXT,
    ICON_COLOR,
    EMBER,
    OLIVE,
    ORANGE,
    ButtonVariant,
    Ember,
    FontSize,
    Glass,
    Space,
    apply_theme,
    choose_colors,
    install_theme,
)
from kaelo.ui.widgets import create_button, set_error

SOURCE_DIR = Path(__file__).resolve().parents[1] / "src" / "kaelo"
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}\b")


def contrast_ratio(first: str, second: str) -> float:
    """Rasio kontras sesuai rumus WCAG 2.x."""

    def luminance(value: str) -> float:
        channels = QColor(value).getRgbF()[:3]
        red, green, blue = (
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
        )
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    darker, lighter = sorted((luminance(first), luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


# Token


def test_palette_is_the_approved_one() -> None:
    assert (ORANGE, CREAM, OLIVE, BROWN) == ("#CE7F20", "#EEDFC7", "#607938", "#533416")
    assert EMBER.text == CREAM
    assert QColor(EMBER.background).lightness() < 20
    assert EMBER.primary == ORANGE
    assert EMBER.secondary == OLIVE
    assert EMBER.strong == BROWN
    assert HIGHLIGHT == ORANGE
    assert ICON_COLOR == ORANGE


@pytest.mark.parametrize(
    ("foreground", "background", "minimum"),
    [
        # Teks
        ("text", "background", 4.5),
        ("text", "surface", 4.5),
        ("text", "surface_hover", 4.5),
        ("text", "surface_pressed", 4.5),
        ("muted_text", "background", 4.5),
        ("muted_text", "surface", 4.5),
        ("secondary_text", "background", 4.5),
        ("secondary_text", "surface", 4.5),
        ("on_primary", "primary", 4.5),
        ("on_primary", "primary_hover", 4.5),
        ("on_primary", "primary_pressed", 4.5),
        ("on_strong", "strong", 4.5),
        ("on_secondary", "secondary", 3.0),  # ikon kirim
        ("on_secondary", "secondary_hover", 3.0),
        ("on_secondary", "secondary_pressed", 3.0),
        ("on_secondary_disabled", "secondary_disabled", 3.0),
        ("on_strong", "strong_hover", 4.5),
        ("on_strong", "strong_pressed", 4.5),
        ("error", "background", 4.5),
        ("error", "surface", 4.5),
        ("surface", "focus", 4.5),  # teks terseleksi
        # Batas kontrol, fokus, dan progress
        ("border", "background", 3.0),
        ("border", "surface", 3.0),
        ("focus", "background", 3.0),
        ("focus", "surface", 3.0),
        ("on_primary", "primary", 3.0),  # cincin fokus di tombol utama
        ("secondary", "track", 3.0),
        # WCAG mengecualikan kontrol nonaktif, tetapi teksnya tetap harus terbaca.
        ("disabled_text", "background", 3.0),
        ("disabled_text", "surface", 3.0),
        ("disabled_text", "disabled_background", 3.0),
        ("primary_disabled_text", "primary_disabled_background", 3.0),
    ],
)
def test_color_contrast(foreground: str, background: str, minimum: float) -> None:
    assert contrast_ratio(getattr(EMBER, foreground), getattr(EMBER, background)) >= minimum


def test_highlight_is_readable_on_dark_and_light_apps() -> None:
    assert contrast_ratio(HIGHLIGHT_TEXT, HIGHLIGHT) >= 4.5
    assert contrast_ratio(HIGHLIGHT, "#1D1F26") >= 3  # aplikasi gelap seperti OBS
    assert contrast_ratio(HIGHLIGHT_OUTLINE, "#FFFFFF") >= 3  # aplikasi terang
    assert contrast_ratio(HIGHLIGHT, HIGHLIGHT_OUTLINE) >= 3


@pytest.mark.parametrize(
    ("foreground", "minimum"),
    [("text", 4.5), ("muted_text", 4.5), ("disabled_text", 3.0), ("secondary_text", 3.0)],
)
@pytest.mark.parametrize(
    ("glass", "alpha"),
    [(Glass.TOP, Glass.TOP_ALPHA), (Glass.BOTTOM, Glass.BOTTOM_ALPHA), (Glass.CHIP, Glass.CHIP_ALPHA)],
    ids=["composer_top", "composer_bottom", "chip"],
)
def test_text_on_glass_is_readable_over_the_brightest_glow(
    foreground: str, minimum: float, glass: str, alpha: int
) -> None:
    # Skenario terburuk: kaca berada tepat di atas bagian bola yang paling terang.
    front, back = QColor(glass), QColor(Ember.CAP[1][1])
    share = alpha / 255
    mixed = QColor.fromRgbF(
        front.redF() * share + back.redF() * (1 - share),
        front.greenF() * share + back.greenF() * (1 - share),
        front.blueF() * share + back.blueF() * (1 - share),
    )

    assert contrast_ratio(getattr(EMBER, foreground), mixed.name()) >= minimum


def test_dropdown_chevron_is_visible() -> None:
    color = HEX_COLOR.findall(CHEVRON_ICON.read_text(encoding="utf-8").split("stroke=")[1])[0]

    assert contrast_ratio(color, EMBER.surface) >= 3
    assert contrast_ratio(color, EMBER.disabled_background) >= 3
    assert contrast_ratio(color, "#FFFFFF") >= 3


@pytest.mark.parametrize("colors", [EMBER, None], ids=["ember", "high_contrast"])
@pytest.mark.parametrize("enabled", [False, True])
def test_dropdown_has_a_visible_arrow(qapp: QApplication, colors: object, enabled: bool) -> None:
    # Regresi CP1: style sheet QComboBox membuat panah bawaan Qt hilang.
    apply_theme(qapp, colors)
    select = QComboBox()
    select.addItem("Pemilihan jendela belum tersedia")
    select.setEnabled(enabled)
    select.resize(300, 36)
    image = select.grab().toImage()
    ratio = image.devicePixelRatio()
    width, height = select.width(), select.height()

    shades = {
        image.pixelColor(int(x * ratio), int(y * ratio)).lightness()
        for x in range(width - 24, width - 5)
        for y in range(height // 2 - 4, height // 2 + 5)
    }

    # Panah nonaktif bawaan Fusion memang redup, jadi batasnya 30 dari 255.
    assert max(shades) - min(shades) > 30
    select.deleteLater()


def test_spacing_uses_a_four_point_scale() -> None:
    values = [value for name, value in vars(Space).items() if not name.startswith("_")]

    assert values
    assert all(value % 4 == 0 for value in values)


def test_no_text_is_smaller_than_ten_points() -> None:
    values = [value for name, value in vars(FontSize).items() if not name.startswith("_")]

    assert min(values) >= 10


def test_components_do_not_hardcode_colors() -> None:
    offenders = [
        path.name
        for path in SOURCE_DIR.rglob("*.py")
        if path.name != "theme.py" and HEX_COLOR.search(path.read_text(encoding="utf-8"))
    ]

    assert offenders == []


# Pemilihan tema


def test_kaelo_is_ember_unless_high_contrast_is_on() -> None:
    assert choose_colors(Qt.ContrastPreference.NoPreference) is EMBER
    assert choose_colors(Qt.ContrastPreference.HighContrast) is None


def test_install_theme_uses_ember(qapp: QApplication) -> None:
    install_theme(qapp)

    assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(EMBER.background)


def test_high_contrast_does_not_override_system_colors(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(EMBER.background)

    apply_theme(qapp, None)
    assert qapp.palette().color(QPalette.ColorRole.Window) != QColor(EMBER.background)
    assert not HEX_COLOR.search(qapp.styleSheet())


# State komponen


@pytest.fixture
def stage(qapp: QApplication) -> Iterator[QWidget]:
    apply_theme(qapp, EMBER)
    root = QWidget()
    QVBoxLayout(root)
    root.resize(260, 160)
    yield root
    root.close()
    root.deleteLater()


def rendered(qapp: QApplication, button: QPushButton) -> QImage:
    qapp.processEvents()
    button.repaint()
    return button.grab().toImage()


def hover(qapp: QApplication, button: QPushButton) -> None:
    # QPushButton menyimpan state hover sendiri dari event mouse move.
    # Event sintetis dikirim ke widget, kursor asli tidak disentuh.
    button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse)
    center = QPointF(button.rect().center())
    position = QPointF(button.mapToGlobal(center.toPoint()))
    none = Qt.MouseButton.NoButton
    move = QMouseEvent(
        QEvent.Type.MouseMove, center, position, none, none, Qt.KeyboardModifier.NoModifier
    )
    qapp.sendEvent(button, move)


def place_unfocused(qapp: QApplication, stage: QWidget, button: QPushButton) -> None:
    stage.layout().addWidget(button)
    stage.show()
    stage.activateWindow()
    qapp.processEvents()
    button.clearFocus()


@pytest.mark.parametrize("variant", list(ButtonVariant))
@pytest.mark.parametrize("state", ["hover", "pressed", "focus", "disabled"])
def test_every_button_state_looks_different_without_moving(
    qapp: QApplication, stage: QWidget, variant: ButtonVariant, state: str
) -> None:
    button = create_button("Mulai panduan", variant)
    place_unfocused(qapp, stage, button)
    resting, size = rendered(qapp, button), button.size()

    if state == "hover":
        hover(qapp, button)
    elif state == "pressed":
        button.setDown(True)
    elif state == "focus":
        button.setFocus()
    else:
        button.setEnabled(False)

    assert rendered(qapp, button) != resting
    assert button.size() == size


@pytest.mark.parametrize("variant", list(ButtonVariant))
def test_focus_ring_is_visible(qapp: QApplication, stage: QWidget, variant: ButtonVariant) -> None:
    button = create_button("Mulai panduan", variant)
    place_unfocused(qapp, stage, button)
    button.setFocus()

    image = rendered(qapp, button)
    middle = image.height() // 2
    ring = image.pixelColor(1, middle).name()
    inside = image.pixelColor(5, middle).name()

    # Cincin harus kontras dengan latar di luar atau isi tombol di dalamnya.
    assert max(contrast_ratio(ring, EMBER.background), contrast_ratio(ring, inside)) >= 3


def test_error_state_changes_the_field_border(qapp: QApplication, stage: QWidget) -> None:
    field = QLineEdit()
    stage.layout().addWidget(field)
    stage.show()
    qapp.processEvents()
    field.clearFocus()

    set_error(field, True)
    qapp.processEvents()
    image = field.grab().toImage()

    edge = image.pixelColor(1, image.height() // 2).name()
    assert contrast_ratio(edge, EMBER.surface) >= 3
    assert QColor(edge).red() > QColor(edge).green() * 2


def test_composer_placeholder_is_readable(qapp: QApplication, stage: QWidget) -> None:
    editor = QPlainTextEdit()
    editor.setProperty("variant", "composer")
    editor.setPlaceholderText("Tulis pesan untuk Kaelo")
    stage.layout().addWidget(editor)
    stage.show()
    qapp.processEvents()

    color = editor.palette().color(QPalette.ColorRole.PlaceholderText)

    assert color.alpha() == 255
    assert contrast_ratio(color.name(), EMBER.surface) >= 4.5


@pytest.mark.parametrize(("ground", "ink"), [("#000000", "#FFFFFF"), ("#FFFFFF", "#000000")])
@pytest.mark.parametrize("kind", ["button", "disabled_button", "field", "dropdown"])
def test_high_contrast_controls_have_an_outline(
    qapp: QApplication, stage: QWidget, ground: str, ink: str, kind: str
) -> None:
    apply_theme(qapp, None)
    system = QPalette()
    role = QPalette.ColorRole
    for color_role in (role.Window, role.Base, role.Button):
        system.setColor(color_role, QColor(ground))
    for color_role in (role.WindowText, role.Text, role.ButtonText):
        system.setColor(color_role, QColor(ink))
    qapp.setPalette(system)

    control: QWidget
    if kind == "field":
        control = QLineEdit()
    elif kind == "dropdown":
        control = QComboBox()
    else:
        control = create_button("Jeda")
        control.setEnabled(kind == "button")
    control.setMinimumHeight(36)
    stage.layout().addWidget(control)
    stage.show()
    qapp.processEvents()
    control.clearFocus()
    qapp.processEvents()

    image = control.grab().toImage()
    middle = image.height() // 2
    # Garis putus-putus punya celah, jadi periksa beberapa piksel di tepi kiri.
    edge = [image.pixelColor(0, y).name() for y in range(middle - 6, middle + 6)]
    qapp.setPalette(QPalette())

    assert max(contrast_ratio(color, ground) for color in edge) >= 3


def test_checkbox_outline_is_visible(qapp: QApplication, stage: QWidget) -> None:
    box = QCheckBox("Animasi Kaelo")
    stage.layout().addWidget(box)
    stage.show()
    qapp.processEvents()
    box.clearFocus()

    image = box.grab().toImage()
    middle = image.height() // 2
    outline = [image.pixelColor(x, middle).name() for x in range(0, 6)]

    assert max(contrast_ratio(color, EMBER.background) for color in outline) >= 3


# Qt 6.11 di Mac (D-021): QAccessibilityHints belum punya preferensi gerak.


def test_motion_preference_is_optional_for_qt_611(qapp: QApplication) -> None:
    from kaelo.ui.theme import motion_allowed, on_motion_preference_changed

    class Qt611Hints:  # hanya contrastPreference, tanpa motionPreference
        pass

    assert motion_allowed(Qt611Hints())
    on_motion_preference_changed(Qt611Hints(), lambda: None)  # tidak crash

    hints = QGuiApplication.styleHints().accessibility()
    assert isinstance(motion_allowed(hints), bool)
