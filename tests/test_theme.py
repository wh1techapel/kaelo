"""Test pemilihan tema dan kontras warna."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from kaelo.ui.theme import DARK, LIGHT, Colors, apply_theme, choose_colors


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


@pytest.mark.parametrize("colors", [DARK, LIGHT], ids=["dark", "light"])
@pytest.mark.parametrize(
    ("foreground", "background", "minimum"),
    [
        ("text", "background", 4.5),
        ("text", "surface", 4.5),
        ("text", "hover", 4.5),
        ("muted_text", "background", 4.5),
        ("muted_text", "surface", 4.5),
        ("on_accent", "accent", 4.5),
        ("border", "background", 3.0),
        ("border", "surface", 3.0),
        ("accent", "background", 3.0),
        # WCAG mengecualikan kontrol nonaktif, tetapi teksnya tetap harus terbaca.
        ("disabled_text", "disabled_background", 3.0),
    ],
)
def test_color_contrast(colors: Colors, foreground: str, background: str, minimum: float) -> None:
    ratio = contrast_ratio(getattr(colors, foreground), getattr(colors, background))

    assert ratio >= minimum


@pytest.mark.parametrize(
    ("scheme", "expected"),
    [
        (Qt.ColorScheme.Dark, DARK),
        (Qt.ColorScheme.Light, LIGHT),
        (Qt.ColorScheme.Unknown, LIGHT),
    ],
)
def test_theme_follows_windows(scheme: Qt.ColorScheme, expected: Colors) -> None:
    assert choose_colors(scheme, Qt.ContrastPreference.NoPreference) is expected


def test_high_contrast_does_not_override_system_colors(qapp: QApplication) -> None:
    assert choose_colors(Qt.ColorScheme.Dark, Qt.ContrastPreference.HighContrast) is None

    apply_theme(qapp, DARK)
    assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(DARK.background)

    apply_theme(qapp, None)
    assert qapp.palette().color(QPalette.ColorRole.Window) != QColor(DARK.background)
    assert "#" + DARK.background[1:] not in qapp.styleSheet()
