"""Ikon garis Kaelo, digambar di grid 24. Tanpa font ikon dan tanpa paket tambahan."""

from enum import StrEnum

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

GRID = 24
STROKE = 1.8


class Icon(StrEnum):
    MONITOR = "monitor"
    BOOK = "book"
    DOCUMENT = "document"
    WRENCH = "wrench"
    LAYERS = "layers"
    SCAN = "scan"
    PAPERCLIP = "paperclip"
    ARROW_UP = "arrow_up"
    PLUS = "plus"
    HISTORY = "history"
    SETTINGS = "settings"
    BACK = "back"


def paint_icon(painter: QPainter, icon: Icon, box: QRectF, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(box.topLeft())
    painter.scale(box.width() / GRID, box.height() / GRID)
    pen = QPen(color, STROKE)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.strokePath(_SHAPES[icon](), pen)
    painter.restore()


def _lines(*strokes: tuple[tuple[float, float], ...]) -> QPainterPath:
    path = QPainterPath()
    for stroke in strokes:
        path.moveTo(*stroke[0])
        for point in stroke[1:]:
            path.lineTo(*point)
    return path


def _monitor() -> QPainterPath:
    path = _lines(((8, 21), (16, 21)), ((12, 17), (12, 21)))
    path.addRoundedRect(QRectF(2, 3, 20, 14), 2, 2)
    return path


def _book() -> QPainterPath:
    path = QPainterPath(QPointF(12, 7))
    path.cubicTo(12, 4.8, 10.2, 3, 8, 3)
    path.lineTo(2, 3)
    path.lineTo(2, 18)
    path.lineTo(9, 18)
    path.cubicTo(10.7, 18, 12, 19.3, 12, 21)
    path.lineTo(12, 7)
    path.cubicTo(12, 4.8, 13.8, 3, 16, 3)
    path.lineTo(22, 3)
    path.lineTo(22, 18)
    path.lineTo(15, 18)
    path.cubicTo(13.3, 18, 12, 19.3, 12, 21)
    return path


def _document() -> QPainterPath:
    return _lines(
        ((14, 2), (5, 2), (5, 22), (19, 22), (19, 7), (14, 2), (14, 7), (19, 7)),
        ((9, 13), (15, 13)),
        ((9, 17), (15, 17)),
    )


def _wrench() -> QPainterPath:
    path = QPainterPath(QPointF(14.7, 6.3))
    path.lineTo(17.7, 9.3)
    path.lineTo(21.5, 5.6)
    path.cubicTo(22.8, 9.4, 20.4, 13.4, 16.4, 13.6)
    path.lineTo(14.2, 13.3)
    path.lineTo(7, 20.5)
    path.cubicTo(6, 21.5, 4.4, 21.5, 3.5, 20.5)
    path.cubicTo(2.5, 19.5, 2.5, 18, 3.5, 17)
    path.lineTo(10.7, 9.8)
    path.lineTo(10.4, 7.6)
    path.cubicTo(10.6, 3.6, 14.6, 1.2, 18.4, 2.5)
    path.closeSubpath()
    return path


def _layers() -> QPainterPath:
    return _lines(
        ((12, 2), (22, 7), (12, 12), (2, 7), (12, 2)),
        ((2, 12), (12, 17), (22, 12)),
        ((2, 17), (12, 22), (22, 17)),
    )


def _scan() -> QPainterPath:
    return _lines(
        ((3, 8), (3, 3), (8, 3)),
        ((16, 3), (21, 3), (21, 8)),
        ((21, 16), (21, 21), (16, 21)),
        ((8, 21), (3, 21), (3, 16)),
        ((9, 12), (15, 12)),
        ((12, 9), (12, 15)),
    )


def _paperclip() -> QPainterPath:
    path = QPainterPath(QPointF(21.4, 11))
    path.lineTo(12.2, 20.2)
    path.cubicTo(9.9, 22.6, 6.1, 22.6, 3.8, 20.2)
    path.cubicTo(1.4, 17.9, 1.4, 14.1, 3.8, 11.8)
    path.lineTo(12.9, 2.6)
    path.cubicTo(14.5, 1.1, 17, 1.1, 18.6, 2.6)
    path.cubicTo(20.1, 4.2, 20.1, 6.7, 18.6, 8.3)
    path.lineTo(9.4, 17.4)
    path.cubicTo(8.6, 18.2, 7.4, 18.2, 6.6, 17.4)
    path.cubicTo(5.8, 16.6, 5.8, 15.4, 6.6, 14.6)
    path.lineTo(15, 6.1)
    return path


def _arrow_up() -> QPainterPath:
    return _lines(((12, 19), (12, 5)), ((6, 11), (12, 5), (18, 11)))


def _plus() -> QPainterPath:
    return _lines(((12, 5), (12, 19)), ((5, 12), (19, 12)))


def _history() -> QPainterPath:
    path = _lines(((12, 7), (12, 12), (15.5, 14)))
    path.addEllipse(QPointF(12, 12), 9, 9)
    return path


def _settings() -> QPainterPath:
    path = _lines(((3, 7), (13, 7)), ((19, 7), (21, 7)), ((3, 17), (5, 17)), ((11, 17), (21, 17)))
    path.addEllipse(QPointF(16, 7), 3, 3)
    path.addEllipse(QPointF(8, 17), 3, 3)
    return path


def _back() -> QPainterPath:
    return _lines(((19, 12), (5, 12)), ((11, 6), (5, 12), (11, 18)))


_SHAPES = {
    Icon.MONITOR: _monitor,
    Icon.BOOK: _book,
    Icon.DOCUMENT: _document,
    Icon.WRENCH: _wrench,
    Icon.LAYERS: _layers,
    Icon.SCAN: _scan,
    Icon.PAPERCLIP: _paperclip,
    Icon.ARROW_UP: _arrow_up,
    Icon.PLUS: _plus,
    Icon.HISTORY: _history,
    Icon.SETTINGS: _settings,
    Icon.BACK: _back,
}
