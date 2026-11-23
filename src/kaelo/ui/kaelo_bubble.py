"""Bola Kaelo kecil (CP6): pengganti compact saat pengguna sedang di aplikasi lain.

Compact yang selalu di atas akan menutupi aplikasi yang tidak sedang dipandu. Selama itu
Kaelo mengecil menjadi bola di tempat compact tadi. Klik bola untuk kembali ke panduan.
Bola tidak merebut fokus saat muncul, dan tidak ada di taskbar.

R.2: saat Kaelo berpikir, busur oranye berputar di sekeliling bola, supaya tetap jelas
Kaelo sedang bekerja walau compact sedang mengecil. Tanpa gerak saat reduced motion atau
High Contrast: busurnya diam.
"""

import time


from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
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
THINKING_TOOLTIP = "Kaelo sedang berpikir. Klik untuk kembali ke panduan."
ARC_SPAN = 100  # derajat
ARC_TURN_SECONDS = 1.1
FRAME_MS = 33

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
        self._thinking = False
        self._started = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.update)
        self._accessibility = QGuiApplication.styleHints().accessibility()

    @property
    def is_thinking(self) -> bool:
        return self._thinking

    @property
    def is_animating(self) -> bool:
        return self._timer.isActive()

    def set_thinking(self, thinking: bool) -> None:
        if thinking == self._thinking:
            return
        self._thinking = thinking
        self._started = time.monotonic()
        text = THINKING_TOOLTIP if thinking else TOOLTIP
        self.setToolTip(text)
        self.setAccessibleName(text)
        self._refresh()
        self.update()

    def _can_animate(self) -> bool:
        return (
            self._thinking
            and self.isVisible()
            and not is_high_contrast()
            and self._accessibility.motionPreference() == Qt.MotionPreference.NoPreference
        )

    def _refresh(self) -> None:
        if self._can_animate():
            if not self._timer.isActive():
                self._timer.start(FRAME_MS)
        else:
            self._timer.stop()

    def showEvent(self, event) -> None:  # noqa: ANN001
        super().showEvent(event)
        self._refresh()

    def hideEvent(self, event) -> None:  # noqa: ANN001
        super().hideEvent(event)
        self._timer.stop()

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
        if self._thinking:
            self._paint_arc(painter)
        painter.end()

    def _paint_arc(self, painter: QPainter) -> None:
        contrast = is_high_contrast()
        color = self.palette().highlight().color() if contrast else with_alpha(HIGHLIGHT, 235)
        pen = QPen(color, 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        turn = (time.monotonic() - self._started) / ARC_TURN_SECONDS if self.is_animating else 0
        start = 90 - (turn % 1.0) * 360  # searah jarum jam
        ring = QRectF(GLOW - 4, GLOW - 4, ORB + 8, ORB + 8)
        painter.drawArc(ring, int(start * 16), int(-ARC_SPAN * 16))
