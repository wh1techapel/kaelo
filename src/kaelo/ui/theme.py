"""Design system Kaelo: token dan style komponen (CP2-R.2, tema Ember sejak R.3).

Semua kode warna, ukuran teks, jarak, radius, dan shadow ada di file ini.
Aturan pemakaiannya ada di docs/DESIGN.md.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

HIGH_CONTRAST_PROPERTY = "kaelo_high_contrast"

# Qt menghapus panah bawaan QComboBox begitu kotaknya diberi style, jadi perlu gambar.
ICON_DIR = Path(__file__).resolve().parents[3] / "assets" / "icons"
CHEVRON_ICON = ICON_DIR / "chevron-down.svg"
CHECK_ICON = ICON_DIR / "check.svg"

# Palette final dari pemilik produk. Turunannya ada di EMBER.
ORANGE = "#CE7F20"
CREAM = "#EEDFC7"
OLIVE = "#607938"
BROWN = "#533416"
# Putih dan brown di atas orange gagal 4.5:1, jadi teks di atas orange memakai ini.
DEEP_BROWN = "#2B1A0B"

ICON_COLOR = ORANGE

# Highlight overlay tidak ikut tema, karena latarnya adalah aplikasi lain.
HIGHLIGHT = ORANGE
HIGHLIGHT_OUTLINE = BROWN
HIGHLIGHT_TEXT = DEEP_BROWN


def with_alpha(color: str, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(alpha)
    return result


class Ember:
    """Warna Kaelo si bola. Diturunkan dari orange brand dan gambar referensi pemilik."""

    SKY = "#0B0604"
    # (jarak dari pusat dalam radius, warna)
    HALO = (
        (0.99, "#D4631A"),
        (1.004, "#A84412"),
        (1.018, "#6C2A0C"),
        (1.04, "#401908"),
        (1.075, "#221006"),
        (1.13, "#120905"),
        (1.24, SKY),
    )
    BODY = (
        (0.0, "#0E0604"),
        (0.58, "#150804"),
        (0.74, "#250E06"),
        (0.85, "#4A1B08"),
        (0.93, "#8A350D"),
        (0.975, "#D05A16"),
        (1.0, "#FF8A32"),
    )
    # (posisi, warna, alpha)
    CAP = (
        (0.0, "#FFC066", 240),
        (0.09, "#F58E34", 226),
        (0.22, "#CC6A20", 198),
        (0.38, "#96451A", 158),
        (0.62, "#57230D", 98),
        (1.0, "#1A0A05", 0),
    )
    RIM = ((0.0, "#FFD58F", 255), (0.3, "#FFA04C", 230), (0.75, "#FF7A26", 170), (1.0, "#FF6A1A", 90))
    CURRENT = "#FF9A3C"
    # (kecepatan, sebaran, kedalaman, ukuran), semua relatif terhadap radius
    CURRENTS = ((0.31, 0.26, 0.085, 0.24), (0.23, 0.2, 0.12, 0.3), (0.43, 0.14, 0.07, 0.15))
    EYE = ((0.0, "#D98640", 255), (0.28, "#87401A", 235), (0.75, "#5A240C", 150), (1.0, "#5A240C", 0))
    EYE_EDGE = ((0.0, "#FFC978", 255), (0.4, "#E98A3C", 170), (1.0, "#E98A3C", 0))
    GLINT = "#FFD9A0"
    AVATAR = ((0.0, "#3A1508"), (0.55, "#8A380F"), (0.85, "#E5701F"), (1.0, "#FFB25C"))
    AVATAR_EYE = "#2A0F06"


class Glass:
    """Permukaan tembus di atas bola. Alpha dijaga tinggi supaya teks tetap kontras."""

    TOP = "#3A1B0D"
    TOP_ALPHA = 218
    BOTTOM = "#190B07"
    BOTTOM_ALPHA = 236
    CHIP = "#0E0604"
    CHIP_ALPHA = 200


class FontSize:
    """Ukuran teks dalam point. Pada 100%: 10.5pt = 14 px, 39pt = 52 px."""

    HERO = 39
    HERO_DENSE = 24
    DISPLAY = 24
    GUIDE = 19  # instruksi di compact: besar, tapi muat bersama jawaban di 340x600
    LEAD = 12
    STEP = 15
    BRAND = 14
    BODY = 10.5
    CAPTION = 10


class Space:
    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 20
    XXL = 32
    XXXL = 40


class Radius:
    CONTROL = 6
    STEP = 8
    BADGE = 11
    MESSAGE = 12
    CHIP = 22  # setengah tinggi chip. Lebih besar dari itu diabaikan Qt
    CHIP_DENSE = 16
    SEND = 10
    COMPOSER = 20


class ControlHeight:
    NORMAL = 36
    CHIP = 44
    CHIP_DENSE = 32
    HEADER_DENSE = 28  # tombol teks di header 32 px, tanpa menempel title bar
    ICON = 40


class Shadow:
    """Satu-satunya elevasi: pendar tipis di sekitar permukaan melayang seperti composer."""

    BLUR = 8
    OFFSET_Y = 2
    LAYER_ALPHA = 4  # dari 255, per lapisan blur


class ButtonVariant(StrEnum):
    PRIMARY = "primary"  # satu per layar
    SECONDARY = "secondary"
    STRONG = "strong"  # aksi tegas tanpa bersaing dengan primary
    GHOST = "ghost"  # navigasi header
    CHIP = "chip"  # quick action
    SEND = "send"  # kirim di composer, olive sesuai referensi


@dataclass(frozen=True)
class Colors:
    background: str
    surface: str
    surface_hover: str
    surface_pressed: str
    text: str
    muted_text: str
    border: str
    divider: str
    focus: str
    primary: str
    primary_hover: str
    primary_pressed: str
    on_primary: str
    secondary: str
    secondary_hover: str
    secondary_pressed: str
    on_secondary: str
    secondary_disabled: str
    on_secondary_disabled: str
    secondary_text: str
    track: str
    strong: str
    strong_hover: str
    strong_pressed: str
    on_strong: str
    error: str
    disabled_text: str
    disabled_background: str
    primary_disabled_text: str
    primary_disabled_background: str


EMBER = Colors(
    background=Ember.SKY,
    surface="#1C0E08",
    surface_hover="#2C160C",
    surface_pressed="#3A1D0F",
    text=CREAM,
    muted_text="#D9A97E",
    border="#9A5A32",
    divider="#3A2014",
    focus="#F0A24E",
    primary=ORANGE,
    primary_hover="#DC9036",
    primary_pressed="#C5781C",
    on_primary=DEEP_BROWN,
    secondary=OLIVE,
    secondary_hover="#6D8740",
    secondary_pressed="#4E632C",
    on_secondary=CREAM,
    secondary_disabled="#3A431F",
    on_secondary_disabled="#A8A98A",
    secondary_text="#9DAA5C",
    track="#24120A",
    strong=BROWN,
    strong_hover="#684421",
    strong_pressed="#3F2710",
    on_strong=CREAM,
    error="#FF7A68",
    disabled_text="#9C7E68",
    disabled_background="#24140D",
    primary_disabled_text="#B08A68",
    primary_disabled_background="#4A2A12",
)

# Tipografi, bentuk, dan indikator fokus berlaku juga untuk High Contrast.
STRUCTURE_STYLE = f"""
QLabel[role="hero"] {{ font-size: {FontSize.HERO}pt; font-weight: 700; }}
QLabel[role="hero"][dense="true"] {{ font-size: {FontSize.HERO_DENSE}pt; }}
QLabel[role="lead"] {{ font-size: {FontSize.LEAD}pt; }}
QLabel[role="lead"][dense="true"] {{ font-size: {FontSize.BODY}pt; }}
QLabel[role="display"] {{ font-size: {FontSize.DISPLAY}pt; font-weight: 600; }}
QLabel[role="guide"] {{ font-size: {FontSize.GUIDE}pt; font-weight: 600; }}
QLabel[role="brand"] {{ font-size: {FontSize.BRAND}pt; font-weight: 600; }}
QLabel[role="step"] {{ font-size: {FontSize.STEP}pt; font-weight: 600; }}
QLabel[role="field"] {{ font-weight: 600; }}
QLabel[role="eyebrow"] {{ font-size: {FontSize.CAPTION}pt; font-weight: 600; }}
QLabel[role="caption"], QLabel[role="privacy"], QLabel[role="error"] {{
    font-size: {FontSize.CAPTION}pt;
}}
QLabel[role="status"] {{
    font-size: {FontSize.CAPTION}pt;
    border: 1px solid palette(window-text);
    border-radius: {Radius.BADGE}px;
    padding: 3px 10px 3px 24px;
}}
QFrame#divider {{ background: palette(window-text); border: none; }}
QListWidget#history {{ border: 2px solid palette(mid); border-radius: {Radius.MESSAGE}px; }}
QListWidget#history::item {{ padding: {Space.M}px; }}
QListWidget#history:focus {{ border: 2px solid palette(highlight); }}
QScrollArea#content {{ border: 2px solid transparent; background: transparent; }}
QScrollArea#content:focus {{ border: 2px solid palette(highlight); }}
"""

# Hanya untuk High Contrast. Fusion menggambar batas kontrol terlalu redup di palette
# kontras tinggi. Warna teks tidak diatur supaya warna nonaktif tetap dari Windows.
HIGH_CONTRAST_STYLE = f"""
QPushButton {{
    background: palette(button);
    border: 1px solid palette(window-text);
    border-radius: {Radius.CONTROL}px;
    padding: 0 10px;
}}
QPushButton:hover {{ border: 2px solid palette(highlight); padding: 0 9px; }}
QPushButton:focus {{ border: 2px solid palette(highlight); padding: 0 9px; }}
QPushButton:pressed {{ background: palette(highlight); color: palette(highlighted-text); }}
QPushButton:disabled {{ border-style: dashed; }}
QPushButton[variant="chip"] {{ padding: 0 16px 0 44px; }}
QPushButton[variant="chip"][dense="true"] {{ padding: 0 10px 0 32px; }}
QPushButton[variant="chip"]:focus {{ padding: 0 15px 0 43px; }}
QPushButton[variant="chip"][dense="true"]:focus {{ padding: 0 9px 0 31px; }}
QPlainTextEdit[variant="composer"] {{ background: transparent; border: none; }}
QFrame[variant="message_user"] {{
    background: palette(window);
    border: 1px solid palette(window-text);
    border-radius: {Radius.MESSAGE}px;
}}
QLineEdit, QComboBox {{
    background: palette(base);
    border: 1px solid palette(window-text);
    border-radius: {Radius.CONTROL}px;
    padding: 0 10px;
}}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid palette(highlight); padding: 0 9px; }}
QLineEdit[invalid="true"] {{ border-width: 3px; }}
QComboBox:disabled {{ border-style: dashed; }}
QCheckBox {{ spacing: {Space.S}px; }}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 2px solid palette(window-text);
    background: palette(window);
}}
QCheckBox::indicator:checked {{ background: palette(highlight); image: url("{CHECK_ICON.as_posix()}"); }}
QCheckBox::indicator:focus {{ border-color: palette(highlight); }}
QProgressBar {{ background: palette(window); border: 1px solid palette(window-text); }}
QProgressBar::chunk {{ background: palette(highlight); }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_ICON.as_posix()}"); width: 12px; height: 12px; }}
"""


def choose_colors(contrast: Qt.ContrastPreference) -> Colors | None:
    """Kaelo selalu Ember (D-010). None berarti High Contrast: pakai warna sistem."""
    return None if contrast == Qt.ContrastPreference.HighContrast else EMBER


def motion_allowed(hints: object) -> bool:
    """False bila sistem meminta gerak dikurangi. `hints` dari styleHints().accessibility().

    Qt 6.11 (PySide6 di Mac, D-021) belum punya preferensi ini. Di sana hanya pengaturan
    animasi Kaelo sendiri yang berlaku.
    """
    preference = getattr(hints, "motionPreference", None)
    return preference is None or preference() == Qt.MotionPreference.NoPreference


def on_motion_preference_changed(hints: object, slot: Callable[..., object]) -> None:
    """Sambungkan `slot` bila Qt punya sinyal perubahan preferensi gerak (Qt 6.12+)."""
    changed = getattr(hints, "motionPreferenceChanged", None)
    if changed is not None:
        changed.connect(slot)


def is_high_contrast() -> bool:
    """Untuk widget yang dilukis sendiri: tanpa glow dan tanpa tembus pandang."""
    app = QApplication.instance()
    return bool(app and app.property(HIGH_CONTRAST_PROPERTY))


def apply_theme(app: QApplication, colors: Colors | None) -> None:
    app.setProperty(HIGH_CONTRAST_PROPERTY, colors is None)
    if colors is None:
        # Palette kosong mengembalikan kendali warna ke Windows.
        app.setPalette(QPalette())
        app.setStyleSheet(STRUCTURE_STYLE + HIGH_CONTRAST_STYLE)
        return
    app.setPalette(_build_palette(colors))
    app.setStyleSheet(STRUCTURE_STYLE + _build_color_style(colors))


def install_theme(app: QApplication) -> None:
    """Pasang tema dan ikuti High Contrast Windows selama aplikasi berjalan."""
    # Fusion dipakai karena style windows11 tidak menghormati semua warna palette.
    app.setStyle("Fusion")
    font = app.font()
    font.setFamilies(["Segoe UI Variable Text", "Segoe UI"])
    font.setPointSizeF(FontSize.BODY)
    app.setFont(font)

    hints = app.styleHints()

    def refresh() -> None:
        colors = choose_colors(hints.accessibility().contrastPreference())
        if colors is None:
            hints.unsetColorScheme()
        else:
            # Tanpa ini menu dan title bar tetap putih saat Windows memakai mode terang.
            hints.setColorScheme(Qt.ColorScheme.Dark)
        apply_theme(app, colors)

    hints.accessibility().contrastPreferenceChanged.connect(refresh)
    refresh()


def _build_palette(c: Colors) -> QPalette:
    """Peran palette untuk widget yang dilukis sendiri di widgets.py."""
    role = QPalette.ColorRole
    palette = QPalette()
    role_colors = {
        role.Window: c.background,
        role.WindowText: c.text,
        role.Base: c.surface,
        role.AlternateBase: c.surface_hover,
        role.Text: c.text,
        role.Button: c.surface,
        role.ButtonText: c.text,
        role.ToolTipBase: c.surface,
        role.ToolTipText: c.text,
        role.PlaceholderText: c.muted_text,
        role.Highlight: c.focus,  # fokus, seleksi, sudut bidik
        role.HighlightedText: c.surface,
        role.Accent: c.primary,  # daun besar logo
        role.Link: c.secondary_text,  # perisai privasi, daun kecil, ikon chip
        role.Mid: c.border,  # batas ElevatedSurface
        role.Shadow: c.focus,  # pendar ElevatedSurface
    }
    for color_role, value in role_colors.items():
        palette.setColor(color_role, QColor(value))
    for color_role in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, color_role, QColor(c.disabled_text))
    return palette


def _build_color_style(c: Colors) -> str:
    return _text_style(c) + _surface_style(c) + _field_style(c) + _button_style(c)


def _text_style(c: Colors) -> str:
    return f"""
QLabel {{ color: {c.text}; }}
QLabel[role="muted"], QLabel[role="caption"] {{ color: {c.muted_text}; }}
QLabel[role="eyebrow"] {{ color: {c.secondary_text}; }}
QLabel[role="error"] {{ color: {c.error}; }}
QLabel[role="status"] {{ color: {c.muted_text}; border-color: {c.border}; }}
"""


def _surface_style(c: Colors) -> str:
    return f"""
QFrame#divider {{ background: {c.divider}; border: none; }}
QFrame#stepPanel {{ background: {c.surface}; border: none; border-radius: {Radius.STEP}px; }}
QFrame#controls {{ background: {c.surface}; border: none; }}
QFrame#privacyPill {{
    background: {_rgba(Glass.CHIP, Glass.CHIP_ALPHA)};
    border: none;
    border-radius: {Radius.CONTROL}px;
}}
QFrame[variant="message_user"] {{
    background: {c.strong};
    border: none;
    border-radius: {Radius.MESSAGE}px;
}}
QFrame[variant="message_user"] QLabel {{ color: {c.on_strong}; }}

QListWidget#history {{ background: {c.surface}; color: {c.text}; border-color: {c.divider}; }}
QListWidget#history:focus {{ border-color: {c.focus}; }}
QListWidget#history::item:hover {{ background: {c.surface_hover}; }}
QListWidget#history::item:selected {{ background: {c.surface_pressed}; color: {c.text}; }}

QProgressBar {{ background: {c.track}; border: none; border-radius: 2px; max-height: 5px; }}
QProgressBar::chunk {{ background: {c.secondary}; border-radius: 2px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{
    background: {c.border};
    border-radius: 3px;
    min-height: 24px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{ background: {c.muted_text}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; border: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
"""


def _field_style(c: Colors) -> str:
    # Garis fokus dan error 2 px, jadi padding dikurangi 1 supaya isi tidak bergeser.
    return f"""
QLineEdit, QComboBox {{
    background: {c.surface};
    color: {c.text};
    border: 1px solid {c.border};
    border-radius: {Radius.CONTROL}px;
    padding: 0 10px;
    selection-background-color: {c.focus};
    selection-color: {c.surface};
}}
QLineEdit {{ placeholder-text-color: {c.muted_text}; }}
QLineEdit:hover, QComboBox:hover {{ border-color: {c.text}; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {c.focus}; padding: 0 9px; }}
QLineEdit[invalid="true"], QComboBox[invalid="true"] {{
    border: 2px solid {c.error};
    padding: 0 9px;
}}
QLineEdit:disabled, QComboBox:disabled {{
    background: {c.disabled_background};
    color: {c.disabled_text};
    border-color: {c.divider};
}}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_ICON.as_posix()}"); width: 12px; height: 12px; }}

QCheckBox {{ spacing: {Space.S}px; color: {c.text}; }}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 2px solid {c.muted_text};
    border-radius: 4px;
    background: {c.surface};
}}
QCheckBox::indicator:checked {{
    background: {c.primary};
    border-color: {c.primary};
    image: url("{CHECK_ICON.as_posix()}");
}}
QCheckBox:focus {{ color: {c.focus}; }}
QCheckBox::indicator:focus {{ border-color: {c.focus}; }}

QPlainTextEdit[variant="composer"] {{
    background: transparent;
    color: {c.text};
    placeholder-text-color: {c.muted_text};
    border: none;
    selection-background-color: {c.focus};
    selection-color: {c.surface};
}}
"""


@dataclass(frozen=True)
class _Look:
    background: str
    text: str
    border: str


def _button_style(c: Colors) -> str:
    clear = "transparent"
    primary_off = c.primary_disabled_background
    chip_glass = _rgba(Glass.CHIP, Glass.CHIP_ALPHA)
    chip = {
        "rest": _Look(chip_glass, c.text, c.border),
        "hover": _Look(c.surface_hover, c.text, c.focus),
        "pressed": _Look(c.surface_pressed, c.text, c.focus),
        "disabled": _Look(chip_glass, c.disabled_text, c.divider),
        "ring": c.focus,
        "weight": 600,
    }
    return "".join(
        (
            # Tanpa variant (misalnya tombol QMessageBox) sama dengan secondary.
            _button_rules(
                "QPushButton",
                rest=_Look(c.surface, c.text, c.border),
                hover=_Look(c.surface_hover, c.text, c.text),
                pressed=_Look(c.surface_pressed, c.text, c.text),
                disabled=_Look(clear, c.disabled_text, c.divider),
                ring=c.focus,
            ),
            _button_rules(
                _variant(ButtonVariant.PRIMARY),
                rest=_Look(c.primary, c.on_primary, c.primary),
                hover=_Look(c.primary_hover, c.on_primary, c.focus),
                pressed=_Look(c.primary_pressed, c.on_primary, c.text),
                disabled=_Look(primary_off, c.primary_disabled_text, primary_off),
                ring=c.on_primary,
                weight=600,
            ),
            _button_rules(
                _variant(ButtonVariant.STRONG),
                rest=_Look(c.strong, c.on_strong, c.strong),
                hover=_Look(c.strong_hover, c.on_strong, c.strong_hover),
                pressed=_Look(c.strong_pressed, c.on_strong, c.strong_pressed),
                disabled=_Look(c.disabled_background, c.disabled_text, c.divider),
                ring=c.primary,
                weight=600,
            ),
            _button_rules(
                _variant(ButtonVariant.GHOST),
                rest=_Look(clear, c.text, clear),
                hover=_Look(c.surface, c.text, clear),
                pressed=_Look(c.surface_pressed, c.text, c.divider),
                disabled=_Look(clear, c.disabled_text, clear),
                ring=c.focus,
            ),
            _button_rules(
                _variant(ButtonVariant.CHIP),
                **chip,
                radius=Radius.CHIP,
                padding=16,
                padding_left=44,
            ),
            _button_rules(
                _variant(ButtonVariant.CHIP) + '[dense="true"]',
                **chip,
                radius=Radius.CHIP_DENSE,
                padding=10,
                padding_left=32,
            ),
            _button_rules(
                _variant(ButtonVariant.SEND),
                rest=_Look(c.secondary, c.on_secondary, c.secondary),
                hover=_Look(c.secondary_hover, c.on_secondary, c.secondary_hover),
                pressed=_Look(c.secondary_pressed, c.on_secondary, c.secondary_pressed),
                disabled=_Look(
                    c.secondary_disabled, c.on_secondary_disabled, c.secondary_disabled
                ),
                ring=c.text,
                radius=Radius.SEND,
            ),
        )
    )


def _rgba(color: str, alpha: int) -> str:
    red, green, blue, _ = QColor(color).getRgb()
    return f"rgba({red}, {green}, {blue}, {alpha})"


def _variant(variant: ButtonVariant) -> str:
    return f'QPushButton[variant="{variant}"]'


def _button_rules(
    selector: str,
    *,
    rest: _Look,
    hover: _Look,
    pressed: _Look,
    disabled: _Look,
    ring: str,
    weight: int = 400,
    radius: int = Radius.CONTROL,
    padding: int = 10,
    padding_left: int | None = None,
) -> str:
    """Lima state untuk satu jenis tombol. Urutannya penting: aturan terakhir menang."""

    left = padding if padding_left is None else padding_left

    def paint(look: _Look) -> str:
        return f"background: {look.background}; color: {look.text}; border-color: {look.border};"

    return f"""
{selector} {{
    {paint(rest)}
    border-width: 1px;
    border-style: solid;
    border-radius: {radius}px;
    padding: 0 {padding}px 0 {left}px;
    font-weight: {weight};
}}
{selector}:hover {{ {paint(hover)} }}
{selector}:pressed {{ {paint(pressed)} }}
{selector}:focus {{
    border-width: 2px;
    border-color: {ring};
    padding: 0 {padding - 1}px 0 {left - 1}px;
}}
{selector}:disabled {{ {paint(disabled)} }}
"""
