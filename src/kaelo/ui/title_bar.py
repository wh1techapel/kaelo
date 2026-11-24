"""Mewarnai title bar asli supaya menyatu dengan langit Kaelo.

Windows 11: warna caption lewat DWM. macOS (D-021): seluruh aplikasi memakai tampilan
gelap (darkAqua), jadi title bar tetap gelap walau Mac memakai mode terang. High Contrast
kembali ke tampilan sistem di keduanya.

Title bar asli dipertahankan, bukan diganti tiruan, supaya Snap Layouts, drag, double
click, keyboard, dan screen reader tetap bekerja seperti aplikasi lain.
"""

from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QWidget

from kaelo.ui.theme import CREAM, Ember, is_high_contrast

DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DWMWA_COLOR_DEFAULT = 0xFFFFFFFF


def style_title_bar(window: QWidget) -> bool:
    """False berarti sistem menolak (misalnya Windows 10) dan warna default dipakai."""
    platform = QGuiApplication.platformName()
    if platform == "windows":
        return _style_windows(window)
    if platform == "cocoa":
        return _style_mac()
    return False


def _style_windows(window: QWidget) -> bool:
    import ctypes
    from ctypes import wintypes

    if is_high_contrast():
        values = (DWMWA_COLOR_DEFAULT,) * 3
    else:
        values = (_color_ref(Ember.SKY), _color_ref(CREAM), _color_ref(Ember.SKY))
    attributes = (DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR, DWMWA_BORDER_COLOR)

    dwm = ctypes.WinDLL("dwmapi")
    handle = wintypes.HWND(int(window.winId()))
    succeeded = True
    for attribute, value in zip(attributes, values):
        color = wintypes.DWORD(value)
        result = dwm.DwmSetWindowAttribute(handle, attribute, ctypes.byref(color), 4)
        succeeded = succeeded and result == 0
    return succeeded


def _style_mac() -> bool:
    """Satu pengaturan untuk semua jendela Kaelo, termasuk dialog. Aman dipanggil berulang."""
    try:
        from AppKit import NSAppearance, NSAppearanceNameDarkAqua, NSApplication
    except ImportError:  # pyobjc belum terpasang: title bar ikut sistem
        return False
    dark = None if is_high_contrast() else NSAppearance.appearanceNamed_(NSAppearanceNameDarkAqua)
    NSApplication.sharedApplication().setAppearance_(dark)
    return True


def _color_ref(color: str) -> int:
    red, green, blue, _ = QColor(color).getRgb()
    return red | green << 8 | blue << 16  # COLORREF Windows urutannya BGR
