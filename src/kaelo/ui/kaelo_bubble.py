"""Bola Kaelo kecil (CP6): pengganti compact saat pengguna sedang di aplikasi lain.

Compact yang selalu di atas akan menutupi aplikasi yang tidak sedang dipandu. Selama itu
Kaelo mengecil menjadi bola di tempat compact tadi. Klik bola untuk kembali ke panduan.
Bola tidak merebut fokus saat muncul, dan tidak ada di taskbar.
"""

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from kaelo.ui.orb_motion import Pose
from kaelo.ui.orb_painter import paint_avatar, paint_avatar_outline
from kaelo.ui.theme import HIGHLIGHT, Space, is_high_contrast, with_alpha

ORB = 44
GLOW = 10
SIZE = ORB + 2 * GLOW
TOOLTIP = "Kembali ke panduan Kaelo"

FLAGS = (
    Qt.WindowType.Tool  # tanpa taskbar: compact yang mewakili Kaelo di sana
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
)


def bubble_position(compact_frame: QRect, area: QRect) -> QPoint:
    """Di pojok kanan atas tempat compact tadi, tetap utuh di layar."""
    x = compact_frame.x() + compact_frame.width() - SIZE - Space.S
    y = compact_frame.y() + Space.S
    x = min(max(area.x(), x), area.x() + area.width() - SIZE)
    y = min(max(area.y(), y), area.y() + area.height() - SIZE)
    return QPoint(x, y)


class KaeloBubble(QWidget):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__(None, FLAGS)
        self.setWindowTitle("Kaelo")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setFixedSize(QSize(SIZE, SIZE))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(TOOLTIP)
        self.setAccessibleName(TOOLTIP)

    def show_near(self, compact_frame: QRect, area: QRect) -> None:
        self.move(bubble_position(compact_frame, area))
        self.show()
        self.raise_()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            event.accept()
            self.clicked.emit()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        orb = QRectF(GLOW, GLOW, ORB, ORB)
        if is_high_contrast():
            paint_avatar_outline(painter, orb, self.palette())
        else:
            # Pendar tipis: bola ini Kaelo yang sedang menunggu, bukan tombol biasa.
            glow = QRadialGradient(QPointF(SIZE / 2, SIZE / 2), SIZE / 2)
            glow.setColorAt(0.6, with_alpha(HIGHLIGHT, 110))
            glow.setColorAt(1.0, with_alpha(HIGHLIGHT, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QRectF(0, 0, SIZE, SIZE))
            paint_avatar(painter, orb, Pose())
        painter.end()
