"""Menggambar Kaelo si bola dengan QPainter murni.

Sengaja tanpa OpenGL: gradient raster Qt sudah cukup cepat, tidak membangunkan GPU
diskrit saat OBS sedang bekerja, dan bisa diuji offscreen.

Lapisan dari belakang: langit, halo, badan, cahaya di puncak, cahaya yang mengalir,
pendar tepi, lalu garis tepi dan mata.

Semua kecuali dua terakhir adalah gradient lembut, jadi dilukis pada setengah resolusi
lalu diperbesar. Bedanya tak terlihat, pikselnya sembilan kali lebih sedikit di skala 150%.
"""

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPolygonF,
    QRadialGradient,
    QTransform,
)

from kaelo.ui.orb_motion import Pose
from kaelo.ui.theme import Ember, with_alpha

HALO_EXTENT = 1.24  # halo habis pada 1.24 kali radius
RIPPLE_POINTS = 120
LIGHT_SCALE = 0.5  # resolusi lapisan cahaya, dibanding logical pixel
SOFT_RIM = ((14.0, 0.06), (7.0, 0.09), (3.0, 0.16))
SHARP_RIM = ((1.2, 0.58),)
EYE_SPACING = 0.967  # jarak pusat mata dari tengah, dalam lebar mata
MIN_VISIBLE_EYE = 4.0


@dataclass(frozen=True)
class OrbShape:
    """Letak bola. `peek` adalah tinggi wajah, dari puncak sampai tepi composer."""

    center_x: float
    top: float
    radius: float
    peek: float


def paint_orb(
    painter: QPainter,
    area: QRectF,
    shape: OrbShape,
    pose: Pose,
    visible: QRectF | None = None,
    buffer: QImage | None = None,
) -> QImage:
    """Lukis Kaelo. Simpan QImage yang dikembalikan dan berikan lagi di frame berikutnya."""
    width = max(1, math.ceil(area.width() * LIGHT_SCALE))
    height = max(1, math.ceil(area.height() * LIGHT_SCALE))
    if buffer is None or buffer.width() != width or buffer.height() != height:
        buffer = QImage(width, height, QImage.Format.Format_RGB32)
        buffer.fill(QColor(Ember.SKY))
        visible = None  # buffer baru harus diisi penuh
    dirty = area if visible is None else visible.adjusted(-4, -4, 4, 4).intersected(area)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)

    radius = max(1.0, shape.radius * (1 + pose.breath * 0.004))
    lift = pose.stretch * radius * 0.35
    center = QPointF(shape.center_x, shape.top + shape.radius - lift)
    top = QPointF(center.x(), center.y() - radius)

    body = _body_path(center, radius, pose) if top.y() < area.bottom() else None

    light = QPainter(buffer)
    light.setRenderHint(QPainter.RenderHint.Antialiasing)
    light.setPen(Qt.PenStyle.NoPen)
    light.scale(LIGHT_SCALE, LIGHT_SCALE)
    light.setClipRect(dirty)
    _paint_sky_and_halo(light, dirty, center, radius, pose.glow)
    if body is not None:
        _paint_body(light, body, center, top, radius, pose.glow)
        _paint_flowing_light(light, top, radius, pose)
        _paint_rim(light, body, center, radius, SOFT_RIM)
    light.end()

    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    scaled = QRectF(0, 0, width / LIGHT_SCALE, height / LIGHT_SCALE)
    painter.drawImage(scaled, buffer)
    if body is not None:
        _paint_rim(painter, body, center, radius, SHARP_RIM)
        _paint_face(painter, top, shape.peek, pose)
    painter.restore()
    return buffer


def paint_outline(painter: QPainter, area: QRectF, shape: OrbShape, palette: QPalette) -> None:
    """Kaelo untuk High Contrast: garis warna sistem, tanpa glow."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(area, palette.window())
    line = palette.highlight().color()
    painter.setPen(QPen(line, 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    center = QPointF(shape.center_x, shape.top + shape.radius)
    painter.drawEllipse(center, shape.radius, shape.radius)
    width = shape.peek * 0.5
    if width >= MIN_VISIBLE_EYE:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(line)
        base = shape.top + shape.peek * 0.55
        for side in (-1, 1):
            eye = QPointF(shape.center_x + side * width * EYE_SPACING, base)
            painter.drawEllipse(eye, width * 0.2, width * 0.2)
    painter.restore()


def paint_avatar_outline(painter: QPainter, box: QRectF, palette: QPalette) -> None:
    """Kaelo kecil untuk High Contrast: lingkaran dan mata warna sistem, tanpa gradien."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    size = min(box.width(), box.height())
    center = box.center()
    radius = size / 2 - 1.5
    line = palette.windowText().color()
    painter.setPen(QPen(line, 2))
    painter.setBrush(palette.window())
    painter.drawEllipse(center, radius, radius)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(line)
    width = size * 0.23
    for side in (-1, 1):
        eye = QPointF(center.x() + side * width * 0.82, center.y())
        painter.drawEllipse(eye, width * 0.32, width * 0.45)
    painter.restore()


def paint_avatar(painter: QPainter, box: QRectF, pose: Pose) -> None:
    """Kaelo kecil untuk percakapan dan compact window."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    size = min(box.width(), box.height())
    center = box.center()
    radius = size / 2 - 0.5

    fill = QRadialGradient(
        QPointF(center.x(), center.y()), radius, QPointF(center.x(), center.y() + radius * 0.5)
    )
    for position, color in Ember.AVATAR:
        fill.setColorAt(position, QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawEllipse(center, radius, radius)

    width = size * 0.23
    base = center.y() + pose.look_y * size * 0.03
    for side in (-1, 1):
        eye = QPointF(center.x() + side * width * 0.82 + pose.look_x * size * 0.04, base)
        painter.setBrush(QColor(Ember.AVATAR_EYE))
        height = max(1.2, width * 1.15 * pose.openness)
        painter.drawEllipse(eye, width / 2, height / 2)
        if pose.openness > 0.5:
            painter.setBrush(QColor(Ember.GLINT))
            painter.drawEllipse(eye + QPointF(width * 0.14, -width * 0.16), width * 0.17, width * 0.17)
    painter.restore()


def _paint_sky_and_halo(
    painter: QPainter, area: QRectF, center: QPointF, radius: float, glow: float
) -> None:
    sky = QColor(Ember.SKY)
    halo = QRadialGradient(center, radius * HALO_EXTENT)
    halo.setColorAt(0, QColor(Ember.HALO[0][1]))
    for distance, color in Ember.HALO:
        mixed = _mix(sky, QColor(color), glow)
        halo.setColorAt(min(1.0, distance / HALO_EXTENT), mixed)
    painter.fillRect(area, halo)


def _body_path(center: QPointF, radius: float, pose: Pose) -> QPainterPath:
    """Lingkaran dengan riak pelan, supaya tepinya terasa cair dan bukan benda padat."""
    ripple = radius * 0.0022 * pose.wobble
    flow = pose.flow
    points = []
    for index in range(RIPPLE_POINTS):
        angle = math.tau * index / RIPPLE_POINTS
        offset = (
            math.sin(angle * 7 + flow * 1.1)
            + math.sin(angle * 11 - flow * 0.8) * 0.6
            + math.sin(angle * 4 + flow * 0.5) * 0.8
        ) * ripple
        distance = radius + offset
        points.append(
            QPointF(
                center.x() + math.cos(angle) * distance,
                center.y() + math.sin(angle) * distance,
            )
        )
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    return path


def _paint_body(
    painter: QPainter,
    body: QPainterPath,
    center: QPointF,
    top: QPointF,
    radius: float,
    glow: float,
) -> None:
    shade = QRadialGradient(center, radius)
    for position, color in Ember.BODY:
        shade.setColorAt(position, QColor(color))
    painter.fillPath(body, shade)

    # Puncak lebih terang dan lebar daripada sisi, seperti matahari terbit.
    cap = QRadialGradient(QPointF(0, 0), radius * 0.44)
    for position, color, alpha in Ember.CAP:
        cap.setColorAt(position, with_alpha(color, min(255, int(alpha * glow))))
    brush = QBrush(cap)
    brush.setTransform(QTransform().translate(top.x(), top.y()).scale(2.2, 1.0))
    painter.fillPath(body, brush)


def _paint_flowing_light(painter: QPainter, top: QPointF, radius: float, pose: Pose) -> None:
    """Gumpalan cahaya lembut yang hanyut di dalam puncak bola, seperti lava lamp."""
    for index, (speed, spread, depth, size) in enumerate(Ember.CURRENTS):
        phase = pose.flow * speed + index * 2.1
        x = top.x() + math.sin(phase) * radius * spread
        y = top.y() + radius * (depth + math.cos(phase * 1.3) * 0.015)
        reach_y = radius * size * 0.42
        light = QRadialGradient(QPointF(0, 0), 1.0)
        light.setColorAt(0, with_alpha(Ember.CURRENT, 34))
        light.setColorAt(0.55, with_alpha(Ember.CURRENT, 13))
        light.setColorAt(1, with_alpha(Ember.CURRENT, 0))

        painter.save()
        painter.translate(x, y)
        painter.rotate(math.sin(phase) * spread * 50)
        painter.scale(radius * size, reach_y)
        painter.fillRect(QRectF(-1, -1, 2, 2), light)
        painter.restore()


def _paint_rim(
    painter: QPainter,
    body: QPainterPath,
    center: QPointF,
    radius: float,
    strokes: tuple[tuple[float, float], ...],
) -> None:
    top = QPointF(center.x(), center.y() - radius)
    for width, strength in strokes:
        edge = QLinearGradient(top, center)
        for position, color, alpha in Ember.RIM:
            edge.setColorAt(position, with_alpha(color, int(alpha * strength)))
        painter.strokePath(body, QPen(QBrush(edge), width))


def _paint_face(painter: QPainter, top: QPointF, peek: float, pose: Pose) -> None:
    width = peek * 0.5
    if width < MIN_VISIBLE_EYE:
        return
    base = top.y() + peek * 0.746 + pose.look_y * width * 0.08
    middle = top.x() + pose.look_x * width * 0.16
    for side in (-1, 1):
        anchor = QPointF(middle + side * width * EYE_SPACING, base)
        if pose.happiness < 0.98:
            _paint_eye(painter, anchor, width, pose)
        if pose.happiness > 0.02:
            _paint_smiling_eye(painter, anchor, width, pose.happiness)


def _paint_eye(painter: QPainter, anchor: QPointF, width: float, pose: Pose) -> None:
    """Mata kubah: terang di puncak, melebur ke badan di bawah."""
    half = width / 2
    dome = QPainterPath(QPointF(-half, 0))
    dome.lineTo(-half, -width * 0.08)
    dome.arcTo(QRectF(-half, -width * 0.58, width, width), 180, -180)
    dome.lineTo(half, 0)
    dome.closeSubpath()

    outline = QPainterPath(QPointF(-half, 0))
    outline.lineTo(-half, -width * 0.08)
    outline.arcTo(QRectF(-half, -width * 0.58, width, width), 180, -180)
    outline.lineTo(half, 0)

    painter.save()
    painter.setOpacity(1 - pose.happiness)
    painter.translate(anchor)
    # Berkedip berarti kubah memipih ke garis bawah-tengahnya.
    openness = max(0.07, pose.openness)
    painter.translate(0, -width * 0.2 * (1 - openness))
    painter.scale(1 + (1 - openness) * 0.08, openness)

    fill = QLinearGradient(0, -width * 0.58, 0, 0)
    for position, color, alpha in Ember.EYE:
        fill.setColorAt(position, with_alpha(color, alpha))
    painter.fillPath(dome, fill)

    light = QLinearGradient(0, -width * 0.58, 0, 0)
    for position, color, alpha in Ember.EYE_EDGE:
        light.setColorAt(position, with_alpha(color, alpha))
    painter.strokePath(outline, QPen(QBrush(light), max(1.0, width * 0.028)))

    if openness > 0.35:
        glint = QPointF(
            width * (0.17 + pose.look_x * 0.12),
            width * (-0.32 + pose.look_y * 0.11),
        )
        painter.setBrush(QColor(Ember.GLINT))
        painter.drawEllipse(glint, width * 0.075, width * 0.075)
    painter.restore()


def _paint_smiling_eye(painter: QPainter, anchor: QPointF, width: float, amount: float) -> None:
    smile = QPainterPath(QPointF(-width * 0.38, -width * 0.12))
    smile.quadTo(QPointF(0, -width * (0.2 + 0.5 * amount)), QPointF(width * 0.38, -width * 0.12))
    pen = QPen(QColor(Ember.GLINT), max(1.5, width * 0.085))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)

    painter.save()
    painter.setOpacity(amount)
    painter.translate(anchor)
    painter.strokePath(smile, pen)
    painter.restore()


def _mix(start: QColor, end: QColor, amount: float) -> QColor:
    def channel(a: int, b: int) -> int:
        return max(0, min(255, round(a + (b - a) * amount)))

    return QColor(
        channel(start.red(), end.red()),
        channel(start.green(), end.green()),
        channel(start.blue(), end.blue()),
    )
