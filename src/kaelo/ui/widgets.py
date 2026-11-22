"""Komponen kecil yang dipakai ulang di main window, compact window, dan overlay."""

from math import ceil

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPalette,
    QPen,
    QPixmap,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QScrollArea, QWidget

from kaelo.ui.icons import Icon, paint_icon
from kaelo.ui.orb_motion import Pose
from kaelo.ui.orb_painter import paint_avatar, paint_avatar_outline
from kaelo.ui.theme import (
    ICON_COLOR,
    OLIVE,
    ButtonVariant,
    ControlHeight,
    Glass,
    Radius,
    Shadow,
    Space,
    is_high_contrast,
    with_alpha,
)

STROKE_WIDTH = 2
LINE_SEPARATOR = " "  # pemisah baris yang dikenali QTextLayout


def _paint_mark(painter: QPainter, size: float, petal: QColor, leaf: QColor) -> None:
    """Logo dua daun dari gambar referensi pemilik, di grid 28."""
    large = QPainterPath(QPointF(2.5, 24.5))
    large.cubicTo(1.5, 11, 9.5, 2.5, 25.5, 2.5)
    large.cubicTo(24.5, 8.5, 21, 11.5, 16.5, 13)
    large.cubicTo(10.5, 15, 8.5, 19.5, 7.5, 23)
    large.closeSubpath()
    small = QPainterPath(QPointF(10, 25.5))
    small.cubicTo(10.5, 18.5, 16, 14.5, 24.5, 14.5)
    small.cubicTo(24.5, 22, 18, 26.5, 10, 25.5)
    small.closeSubpath()

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 28, size / 28)
    painter.fillPath(large, petal)
    painter.fillPath(small, leaf)
    painter.restore()


def line_pen(color: QColor, width: float = STROKE_WIDTH) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def paint_corners(painter: QPainter, box: QRectF, pen: QPen, arm: float, radius: float) -> None:
    """Empat sudut bidik. Satu bentuk sudut dicerminkan ke empat sisi."""
    corner = QPainterPath(QPointF(0, arm))
    corner.lineTo(0, radius)
    corner.quadTo(0, 0, radius, 0)
    corner.lineTo(arm, 0)

    painter.save()
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for x, y, flip_x, flip_y in (
        (box.left(), box.top(), 1, 1),
        (box.right(), box.top(), -1, 1),
        (box.left(), box.bottom(), 1, -1),
        (box.right(), box.bottom(), -1, -1),
    ):
        painter.save()
        painter.translate(x, y)
        painter.scale(flip_x, flip_y)
        painter.drawPath(corner)
        painter.restore()
    painter.restore()


def create_app_icon() -> QIcon:
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    _paint_mark(painter, 256, QColor(ICON_COLOR), QColor(OLIVE).lighter(130))
    painter.end()
    return QIcon(pixmap)


def create_button(text: str, variant: ButtonVariant = ButtonVariant.SECONDARY) -> QPushButton:
    button = QPushButton(text)
    _style_button(button, variant)
    return button


def _style_button(button: QPushButton, variant: ButtonVariant) -> None:
    button.setProperty("variant", variant.value)
    if variant is ButtonVariant.CHIP:
        # Radius pill hanya bekerja pada tinggi yang tetap.
        button.setFixedHeight(ControlHeight.CHIP)
    else:
        button.setMinimumHeight(ControlHeight.NORMAL)


def _set_style_flag(widget: QWidget, name: str, value: bool) -> None:
    if bool(widget.property(name)) == value:
        return
    widget.setProperty(name, value)
    _repolish(widget)


def _repolish(widget: QWidget) -> None:
    # Style sheet tidak membaca ulang property sebelum di-polish lagi.
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.updateGeometry()


def set_variant(button: QPushButton, variant: ButtonVariant) -> None:
    """Ganti peran tombol, misalnya Jeda menjadi Lanjutkan."""
    if button.property("variant") != variant.value:
        button.setProperty("variant", variant.value)
        _repolish(button)


def set_error(field: QWidget, has_error: bool) -> None:
    """Tandai field salah. Pesan errornya tetap harus ditulis di bawah field."""
    _set_style_flag(field, "invalid", has_error)


def set_dense(widget: QWidget, dense: bool) -> None:
    """Versi rapat untuk layar pendek atau sempit."""
    _set_style_flag(widget, "dense", dense)


class IconButton(QPushButton):
    """Tombol dengan ikon vektor. Tanpa teks berarti wajib diberi accessible name."""

    ICON_SIZE = 20
    ICON_SIZE_DENSE = 16

    def __init__(
        self,
        icon: Icon,
        variant: ButtonVariant,
        text: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._icon = icon
        self._variant = variant
        _style_button(self, variant)

    def set_dense(self, dense: bool) -> None:
        set_dense(self, dense)
        self.setFixedHeight(ControlHeight.CHIP_DENSE if dense else ControlHeight.CHIP)

    def chip_width(self) -> int:
        # sizeHint Qt tidak selalu menghitung padding kiri untuk ikon, jadi dihitung sendiri.
        left, right = (32, 10) if self.property("dense") else (44, 16)
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold)
        text_width = QFontMetrics(font).horizontalAdvance(self.text())
        return text_width + left + right + 2 * STROKE_WIDTH + Space.XS

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        dense = bool(self.property("dense")) or self.height() < ControlHeight.NORMAL
        size = self.ICON_SIZE_DENSE if dense else self.ICON_SIZE
        if self.text():
            left = Space.M if dense else Space.L + 1
        else:
            left = (self.width() - size) / 2
        box = QRectF(left, (self.height() - size) / 2, size, size)

        palette = self.palette()
        if self.text() and self.isEnabled():
            color = palette.color(QPalette.ColorRole.Link)
        else:
            color = palette.color(QPalette.ColorRole.ButtonText)
        painter = QPainter(self)
        paint_icon(painter, self._icon, box, color)
        painter.end()


class ContentScroll(QScrollArea):
    """Area scroll transparan di atas bola, dan hanya fokus kalau memang bisa di-scroll."""

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("content")
        self.setAccessibleName(name)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.verticalScrollBar().rangeChanged.connect(self._update_focus_policy)

    def set_content(self, content: QWidget) -> None:
        self.setWidget(content)
        # setWidget menyalakan auto fill, padahal bola harus terlihat di belakangnya.
        content.setAutoFillBackground(False)

    def _update_focus_policy(self, _minimum: int, maximum: int) -> None:
        policy = Qt.FocusPolicy.StrongFocus if maximum else Qt.FocusPolicy.NoFocus
        self.setFocusPolicy(policy)


class OrbAvatar(QWidget):
    """Kaelo kecil di samping balasannya. Diam, supaya percakapan tidak ramai."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(30, 30)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if is_high_contrast():
            paint_avatar_outline(painter, QRectF(self.rect()), self.palette())
        else:
            paint_avatar(painter, QRectF(self.rect()), Pose())
        painter.end()


class BrandMark(QWidget):
    """Logo dua daun: aksen dan olive."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(28, 28)

    def paintEvent(self, event: QPaintEvent) -> None:
        palette = self.palette()
        petal = palette.color(QPalette.ColorRole.Accent)
        leaf = palette.color(QPalette.ColorRole.Link)
        painter = QPainter(self)
        _paint_mark(painter, self.width(), petal, leaf)
        painter.end()


class ShieldMark(QWidget):
    """Penanda baris privasi. Maknanya sudah ada di teks sebelahnya."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(16, 18)

    def paintEvent(self, event: QPaintEvent) -> None:
        shield = QPainterPath(QPointF(8, 2))
        shield.lineTo(14, 4.5)
        shield.lineTo(14, 9)
        shield.quadTo(14, 14, 8, 16.5)
        shield.quadTo(2, 14, 2, 9)
        shield.lineTo(2, 4.5)
        shield.closeSubpath()

        check = QPainterPath(QPointF(5.5, 9))
        check.lineTo(7.3, 10.8)
        check.lineTo(10.7, 7.2)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(line_pen(self.palette().color(QPalette.ColorRole.Link), 1.6))
        painter.drawPath(shield)
        painter.drawPath(check)
        painter.end()


class TextLabel(QLabel):
    """Label plain text yang selalu muat di lebarnya.

    Dua perbedaan dari QLabel biasa:

    - Tidak pernah merender HTML. Teks dari AI dan judul jendela tidak tepercaya.
    - Kata tanpa spasi (URL, path) dipecah jika tidak muat. QLabel hanya memecah di
      spasi, jadi teks seperti itu terpotong. Karena itu layout teksnya dihitung
      sendiri dengan QTextLayout.
    """

    PREFERRED_MAX_WIDTH = 480
    MINIMUM_WIDTH = 48

    def __init__(self, text: str, role: str = "body", *, wrap: bool = True) -> None:
        super().__init__(text)
        self._layouts: dict[tuple, tuple[QTextLayout, int]] = {}
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(wrap)
        # Dibaca oleh selector QLabel[role="..."] di theme.py.
        self.setProperty("role", role)

    def setText(self, text: str) -> None:
        self._layouts.clear()
        super().setText(text)
        self.updateGeometry()

    def heightForWidth(self, width: int) -> int:
        if not self.wordWrap():
            return super().heightForWidth(width)
        self.ensurePolished()
        extra_width, extra_height = self._padding()
        _, height = self._lay_out(width - extra_width)
        return height + extra_height

    def sizeHint(self) -> QSize:
        if not self.wordWrap():
            return super().sizeHint()
        self.ensurePolished()
        width = min(self._natural_width(), self.PREFERRED_MAX_WIDTH) + self._padding()[0]
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:
        if not self.wordWrap():
            return super().minimumSizeHint()
        self.ensurePolished()
        extra_width, extra_height = self._padding()
        width = min(self._natural_width(), self.MINIMUM_WIDTH) + extra_width
        return QSize(width, self.fontMetrics().height() + extra_height)

    def visual_lines(self, width: int) -> list[str]:
        """Baris seperti yang benar-benar dilukis pada lebar ini."""
        layout, _ = self._lay_out(width - self._padding()[0])
        # Qt menghitung posisi dalam UTF-16, Python dalam code point (beda pada emoji).
        encoded = layout.text().encode("utf-16-le")
        lines = []
        for index in range(layout.lineCount()):
            line = layout.lineAt(index)
            start = line.textStart() * 2
            part = encoded[start : start + line.textLength() * 2].decode("utf-16-le")
            lines.append(part.replace(LINE_SEPARATOR, ""))
        return lines

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.wordWrap():
            super().paintEvent(event)
            return
        QFrame.paintEvent(self, event)  # latar dan border saja, tanpa teks bawaan QLabel
        area = self.contentsRect()
        layout, height = self._lay_out(area.width())
        top = area.y() + max(0, area.height() - height) // 2

        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        layout.draw(painter, QPointF(area.x(), top))
        painter.end()

    def _lay_out(self, width: int) -> tuple[QTextLayout, int]:
        # Di atas bola yang beranimasi label dilukis 30-60 kali per detik, jadi di-cache.
        key = (width, self.font().key(), self.alignment(), self.devicePixelRatioF())
        if key in self._layouts:
            return self._layouts[key]
        text = self.text().replace("\r\n", "\n").replace("\n", LINE_SEPARATOR)
        option = QTextOption(self.alignment() & Qt.AlignmentFlag.AlignHorizontal_Mask)
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout = QTextLayout(text, self.font(), self)
        layout.setTextOption(option)

        layout.beginLayout()
        height = 0.0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(max(1, width))
            line.setPosition(QPointF(0, height))
            height += line.height()
        layout.endLayout()
        if len(self._layouts) >= 16:
            self._layouts.clear()
        self._layouts[key] = (layout, max(ceil(height), self.fontMetrics().height()))
        return self._layouts[key]

    def _natural_width(self) -> int:
        layout, _ = self._lay_out(100_000)
        widths = [layout.lineAt(i).naturalTextWidth() for i in range(layout.lineCount())]
        return ceil(max(widths, default=0)) + 1

    def _padding(self) -> tuple[int, int]:
        inner = self.contentsRect()
        return self.width() - inner.width(), self.height() - inner.height()


class StatusBadge(TextLabel):
    """Status sesi: titik ditambah teks, jadi maknanya tidak bergantung pada warna."""

    DOT_CENTER_X = 14
    DOT_RADIUS = 3.5

    def __init__(self, text: str) -> None:
        super().__init__(text, "status", wrap=False)
        self._announce(text)

    def setText(self, text: str) -> None:
        super().setText(text)
        self._announce(text)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(line_pen(self.palette().color(self.foregroundRole()), 1.5))
        center = QPointF(self.DOT_CENTER_X, self.height() / 2)
        painter.drawEllipse(center, self.DOT_RADIUS, self.DOT_RADIUS)
        painter.end()

    def _announce(self, text: str) -> None:
        self.setAccessibleName(f"Status: {text}")


class StepDots(QWidget):
    """Progres langkah sebagai titik: yang sudah lewat, sekarang (lebih panjang), dan sisanya.

    Warnanya dari palette, jadi ikut High Contrast. Nomor langkah juga ada di accessible name,
    karena warna saja tidak cukup.
    """

    DOT = 6
    CURRENT = 16
    GAP = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._number = 0
        self._total = 0
        self.setFixedHeight(self.DOT + 4)

    def set_step(self, number: int, total: int) -> None:
        self._number, self._total = number, max(0, total)
        width = max(0, total - 1) * (self.DOT + self.GAP) + self.CURRENT if total else 0
        self.setFixedWidth(width)
        self.setAccessibleName(f"Langkah {number} dari {total}")
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        palette = self.palette()
        x = 0.0
        y = (self.height() - self.DOT) / 2
        for index in range(1, self._total + 1):
            if index == self._number:
                color, width = palette.color(QPalette.ColorRole.Accent), self.CURRENT
            elif index < self._number:
                color, width = palette.color(QPalette.ColorRole.Link), self.DOT
            else:
                color, width = palette.color(QPalette.ColorRole.Mid), self.DOT
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x, y, width, self.DOT), self.DOT / 2, self.DOT / 2)
            x += width + self.GAP
        painter.end()


class StepPanel(QFrame):
    """Wadah langkah sekarang dengan empat sudut bidik, seperti highlight di layar."""

    ARM_LENGTH = 18

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("stepPanel")

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        edge = STROKE_WIDTH / 2
        box = QRectF(self.rect()).adjusted(edge, edge, -edge, -edge)
        pen = line_pen(self.palette().highlight().color())

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_corners(painter, box, pen, self.ARM_LENGTH - edge, Radius.STEP - edge)
        painter.end()


class ElevatedSurface(QFrame):
    """Permukaan melayang dengan shadow lembut, untuk composer.

    Shadow dilukis sendiri di dalam margin. Qt Style Sheets tidak punya box-shadow,
    dan QGraphicsDropShadowEffect ikut merender ulang semua widget di dalamnya.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._focused = False
        self._cache: tuple[tuple, QPixmap] | None = None
        # Ruang bawah lebih besar karena shadow digeser ke bawah.
        self.setContentsMargins(Space.S, Space.S, Space.S, Space.M)

    def set_focused(self, focused: bool) -> None:
        self._focused = focused
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        # Di atas bola yang bergerak ini dilukis tiap frame, jadi kacanya cukup digambar sekali.
        ratio = self.devicePixelRatioF()
        state = (self.size(), ratio, self._focused, self.palette().cacheKey(), is_high_contrast())
        if self._cache is None or self._cache[0] != state:
            self._cache = (state, self._draw_surface(ratio))
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._cache[1])
        painter.end()

    def _draw_surface(self, ratio: float) -> QPixmap:
        pixmap = QPixmap(ceil(self.width() * ratio), ceil(self.height() * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        palette = self.palette()
        body = QRectF(self.contentsRect())
        radius = Radius.COMPOSER

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        shade = QColor(palette.color(QPalette.ColorRole.Shadow))
        shade.setAlpha(Shadow.LAYER_ALPHA)
        painter.setBrush(shade)
        for spread in range(1, Shadow.BLUR + 1):
            layer = body.adjusted(-spread, -spread, spread, spread)
            layer.translate(0, Shadow.OFFSET_Y)
            painter.drawRoundedRect(layer, radius + spread, radius + spread)

        width = 1.5 if self._focused else 1
        inset = width / 2
        outline = body.adjusted(inset, inset, -inset, -inset)
        role = QPalette.ColorRole.Highlight if self._focused else QPalette.ColorRole.Mid
        edge = palette.color(role)

        if is_high_contrast():
            painter.setPen(QPen(edge, width))
            painter.setBrush(palette.color(QPalette.ColorRole.Base))
        else:
            # Kaca: tertembus cahaya bola di atas, hampir padat di bawah.
            glass = QLinearGradient(body.topLeft(), body.bottomLeft())
            glass.setColorAt(0, with_alpha(Glass.TOP, Glass.TOP_ALPHA))
            glass.setColorAt(0.55, with_alpha(Glass.BOTTOM, Glass.BOTTOM_ALPHA))
            glass.setColorAt(1, with_alpha(Glass.BOTTOM, Glass.BOTTOM_ALPHA))
            # Tepi atas menyala, memudar ke bawah.
            light = QLinearGradient(body.topLeft(), body.bottomLeft())
            light.setColorAt(0, palette.color(QPalette.ColorRole.Highlight))
            sides = with_alpha(edge.name(), 180) if self._focused else edge
            light.setColorAt(0.22, sides)
            light.setColorAt(1, sides)
            painter.setPen(QPen(QBrush(light), width))
            painter.setBrush(glass)
        painter.drawRoundedRect(outline, radius, radius)
        painter.end()
        return pixmap


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)
