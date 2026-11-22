"""Mewarnai title bar asli Windows 11 supaya menyatu dengan langit Kaelo.

Title bar asli dipertahankan, bukan diganti tiruan, supaya Snap Layouts, drag, double
click, keyboard, dan screen reader tetap bekerja seperti aplikasi Windows lain.
"""

import ctypes
from ctypes import wintypes

from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QWidget

from kaelo.ui.theme import CREAM, Ember, is_high_contrast

DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DWMWA_COLOR_DEFAULT = 0xFFFFFFFF


def style_title_bar(window: QWidget) -> bool:
    """False berarti Windows menolak (misalnya Windows 10) dan warna default dipakai."""
    if QGuiApplication.platformName() != "windows":
        return False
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


def _color_ref(color: str) -> int:
    red, green, blue, _ = QColor(color).getRgb()
    return red | green << 8 | blue << 16  # COLORREF Windows urutannya BGR
