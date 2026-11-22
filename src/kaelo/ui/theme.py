"""Warna dan style Kaelo. Semua kode warna panel ada di file ini."""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Qt menghapus panah bawaan QComboBox begitu kotaknya diberi style, jadi perlu gambar.
CHEVRON_ICON = Path(__file__).resolve().parents[3] / "assets" / "icons" / "chevron-down.svg"


@dataclass(frozen=True)
class Colors:
    background: str
    surface: str
    hover: str
    text: str
    muted_text: str
    border: str
    divider: str
    accent: str
    on_accent: str
    disabled_text: str
    disabled_background: str


DARK = Colors(
    background="#181C1C",
    surface="#222827",
    hover="#2B3332",
    text="#EEF3F2",
    muted_text="#A3B0AE",
    border="#6F7D7B",
    divider="#333B3A",
    accent="#2DD4BF",
    on_accent="#062A27",
    disabled_text="#8A9694",
    disabled_background="#252B2A",
)

LIGHT = Colors(
    background="#F6F8F8",
    surface="#FFFFFF",
    hover="#EAF0EF",
    text="#17211F",
    muted_text="#4F5E5C",
    border="#758481",
    divider="#DCE3E2",
    accent="#0F766E",
    on_accent="#FFFFFF",
    disabled_text="#687472",
    disabled_background="#E7ECEB",
)

# Ukuran teks dan indikator fokus berlaku juga untuk High Contrast.
STRUCTURE_STYLE = """
QLabel[role="brand"], QLabel[role="step"] { font-size: 15pt; font-weight: 600; }
QLabel[role="field"] { font-weight: 600; }
QLabel[role="caption"], QLabel[role="status"] { font-size: 10pt; }
QFrame#divider { background: palette(window-text); border: none; }
QScrollArea#content { border: 2px solid transparent; }
QScrollArea#content:focus { border: 2px solid palette(highlight); }
"""


def choose_colors(scheme: Qt.ColorScheme, contrast: Qt.ContrastPreference) -> Colors | None:
    """Pilih warna. None berarti warna sistem dipakai apa adanya (High Contrast)."""
    if contrast == Qt.ContrastPreference.HighContrast:
        return None
    return DARK if scheme == Qt.ColorScheme.Dark else LIGHT


def apply_theme(app: QApplication, colors: Colors | None) -> None:
    if colors is None:
        # Palette kosong mengembalikan kendali warna ke Windows.
        app.setPalette(QPalette())
        app.setStyleSheet(STRUCTURE_STYLE)
        return
    app.setPalette(_build_palette(colors))
    app.setStyleSheet(STRUCTURE_STYLE + _build_color_style(colors))


def install_theme(app: QApplication) -> None:
    """Pasang tema dan ikuti perubahan setting Windows selama aplikasi berjalan."""
    # Fusion dipakai karena style windows11 tidak menghormati semua warna palette.
    app.setStyle("Fusion")
    font = app.font()
    font.setFamilies(["Segoe UI Variable Text", "Segoe UI"])
    font.setPointSizeF(10.5)  # setara 14 px pada skala 100%
    app.setFont(font)

    hints = app.styleHints()

    def refresh() -> None:
        contrast = hints.accessibility().contrastPreference()
        apply_theme(app, choose_colors(hints.colorScheme(), contrast))

    hints.colorSchemeChanged.connect(refresh)
    hints.accessibility().contrastPreferenceChanged.connect(refresh)
    refresh()


def _build_palette(colors: Colors) -> QPalette:
    role = QPalette.ColorRole
    palette = QPalette()
    role_colors = {
        role.Window: colors.background,
        role.WindowText: colors.text,
        role.Base: colors.surface,
        role.AlternateBase: colors.hover,
        role.Text: colors.text,
        role.Button: colors.surface,
        role.ButtonText: colors.text,
        role.ToolTipBase: colors.surface,
        role.ToolTipText: colors.text,
        role.PlaceholderText: colors.muted_text,
        role.Highlight: colors.accent,
        role.HighlightedText: colors.on_accent,
    }
    for color_role, value in role_colors.items():
        palette.setColor(color_role, QColor(value))
    for color_role in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, color_role, QColor(colors.disabled_text))
    return palette


def _build_color_style(colors: Colors) -> str:
    c = colors
    return f"""
QLabel {{ color: {c.text}; }}
QLabel[role="muted"], QLabel[role="caption"] {{ color: {c.muted_text}; }}
QLabel[role="status"] {{
    color: {c.muted_text};
    border: 1px solid {c.border};
    border-radius: 11px;
    padding: 3px 10px;
}}
QFrame#divider {{ background: {c.divider}; border: none; }}

QLineEdit, QComboBox {{
    background: {c.surface};
    color: {c.text};
    border: 1px solid {c.border};
    border-radius: 6px;
    padding: 0 10px;
    selection-background-color: {c.accent};
    selection-color: {c.on_accent};
}}
QLineEdit {{ placeholder-text-color: {c.muted_text}; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {c.accent}; padding: 0 9px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_ICON.as_posix()}"); width: 12px; height: 12px; }}
QComboBox:disabled {{
    background: {c.disabled_background};
    color: {c.disabled_text};
    border-color: {c.divider};
}}

QPushButton {{
    background: {c.surface};
    color: {c.text};
    border: 1px solid {c.border};
    border-radius: 6px;
    padding: 0 8px;
}}
QPushButton:hover {{ background: {c.hover}; }}
QPushButton:pressed {{ background: {c.divider}; }}
QPushButton:focus {{ border: 2px solid {c.accent}; }}
QPushButton#primary {{
    background: {c.accent};
    color: {c.on_accent};
    border-color: {c.accent};
    font-weight: 600;
}}
QPushButton#primary:focus {{ border: 2px solid {c.text}; }}
QPushButton:disabled, QPushButton#primary:disabled {{
    background: {c.disabled_background};
    color: {c.disabled_text};
    border: 1px solid {c.divider};
    font-weight: 400;
}}
"""
