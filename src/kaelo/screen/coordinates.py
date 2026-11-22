"""Dari kotak 0..1000 di jendela ke posisi overlay (PRD §8.3), tanpa Win32.

Win32 dan MSS memakai piksel fisik. Overlay Qt memakai koordinat logis: titik awal tiap
layar sama dengan titik fisiknya, lalu ukurannya dibagi skala layar itu.
"""

from PySide6.QtCore import QPoint, QRect

from kaelo.ai.guidance import NORMALIZED


def bbox_to_physical(bbox: tuple[int, int, int, int], window: QRect) -> QRect:
    """Kotak normalized_1000 relatif ke jendela, menjadi piksel fisik layar."""
    left, top, right, bottom = bbox
    x1 = window.x() + round(window.width() * left / NORMALIZED)
    y1 = window.y() + round(window.height() * top / NORMALIZED)
    x2 = window.x() + round(window.width() * right / NORMALIZED)
    y2 = window.y() + round(window.height() * bottom / NORMALIZED)
    return QRect(QPoint(x1, y1), QPoint(x2 - 1, y2 - 1))


def physical_to_logical(rect: QRect, screen_origin: QPoint, scale: float) -> QRect:
    """Piksel fisik pada satu layar ke koordinat logis Qt.

    Qt tidak menskalakan titik awal layar, jadi titik awal fisik dan logisnya sama.
    Hanya jarak dari titik itu yang dibagi skala. Diuji di jendela asli (qa_guidance.py).
    """
    scale = scale or 1.0
    x = screen_origin.x() + round((rect.x() - screen_origin.x()) / scale)
    y = screen_origin.y() + round((rect.y() - screen_origin.y()) / scale)
    return QRect(x, y, max(1, round(rect.width() / scale)), max(1, round(rect.height() / scale)))
