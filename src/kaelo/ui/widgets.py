"""Widget kecil yang dipakai ulang di panel Kaelo."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPaintEvent, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QWidget

# Ikon taskbar memakai teal tengah supaya terlihat di taskbar gelap dan terang.
ICON_COLOR = "#14B8A6"


def _paint_mark(painter: QPainter, size: float, color: QColor) -> None:
    unit = size / 28
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(color, 3 * unit))
    painter.drawEllipse(QRectF(3 * unit, 3 * unit, 22 * unit, 22 * unit))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(QPointF(14 * unit, 14 * unit), 4 * unit, 4 * unit)


def create_app_icon() -> QIcon:
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    _paint_mark(painter, 256, QColor(ICON_COLOR))
    painter.end()
    return QIcon(pixmap)


class BrandMark(QWidget):
    """Logo vektor sederhana yang mengikuti warna aksen tema."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(28, 28)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        _paint_mark(painter, self.width(), self.palette().highlight().color())
        painter.end()


class TextLabel(QLabel):
    """Label yang selalu plain text.

    Default QLabel merender HTML secara otomatis. Teks dari AI dan judul jendela
    adalah input tidak tepercaya, jadi tidak boleh dirender sebagai HTML.
    """

    def __init__(self, text: str, role: str = "body", *, wrap: bool = True) -> None:
        super().__init__(text)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(wrap)
        # Dibaca oleh selector QLabel[role="..."] di theme.py.
        self.setProperty("role", role)


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)
