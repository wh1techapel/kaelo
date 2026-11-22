"""Overlay highlight yang tembus klik (CP2).

Tiga keputusan penting:

1. Overlay tidak pernah menerima input. Qt menerjemahkan WindowTransparentForInput
   menjadi WS_EX_LAYERED | WS_EX_TRANSPARENT, jadi klik dan scroll jatuh ke aplikasi
   di bawahnya, termasuk pada piksel yang dilukis.
2. Jendelanya hanya sebesar highlight, bukan selayar. Windows menganggap jendela
   topmost selayar sebagai aplikasi fullscreen dan bisa menurunkan taskbar.
3. Koordinat memakai sistem global Qt (logical pixel). Konversi dari piksel fisik
   screenshot menjadi tugas screen/coordinates.py di CP6, bukan modul ini.
"""

import math
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QScreen,
)
from PySide6.QtWidgets import QWidget

from kaelo.ui.theme import HIGHLIGHT, HIGHLIGHT_OUTLINE, HIGHLIGHT_TEXT, with_alpha

# Elips melingkari target seperti dilingkari spidol (CP6). Sumbu elips = sisi target / akar 2
# ditambah RING_OFFSET, jadi sudut target selalu di dalam elips. Pendar hanya ke luar.
RING_OFFSET = 10
GLOW_WIDTH = 14
RING_MARGIN = GLOW_WIDTH // 2 + 1  # ruang pendar di luar elips
FRAME_RADIUS = 12
MIN_TARGET_SIDE = 4
# Di atas ini highlight praktis menutup seluruh layar dan tidak menunjuk apa pun.
MAX_SCREEN_COVERAGE = 0.95

OUTLINE_WIDTH = 5
ACCENT_WIDTH = 3
GLOW_ALPHA = 70

LABEL_GAP = 4
LABEL_PADDING = 10
LABEL_MAX_WIDTH = 320
LABEL_MAX_CHARACTERS = 80
LABEL_FONT_PIXELS = 14

OVERLAY_FLAGS = (
    Qt.WindowType.Tool  # tidak muncul di taskbar dan Alt+Tab
    | Qt.WindowType.FramelessWindowHint  # syarat latar transparan di Windows
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowTransparentForInput
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


@dataclass(frozen=True)
class HighlightLayout:
    """Semua rect memakai koordinat global Qt."""

    window: QRect
    ring: QRect
    label: QRect | None
    target: QRect
    ellipse: bool = True  # False: target terlalu besar, pakai bingkai bulat sudut


def layout_highlight(
    target: QRect, screen: QRect, label_size: QSize | None
) -> HighlightLayout | None:
    """Hitung area highlight. None berarti target tidak layak, jadi jangan menggambar."""
    if target.width() < MIN_TARGET_SIDE or target.height() < MIN_TARGET_SIDE:
        return None
    if not screen.contains(target):
        return None
    if (
        target.width() >= screen.width() * MAX_SCREEN_COVERAGE
        and target.height() >= screen.height() * MAX_SCREEN_COVERAGE
    ):
        return None

    # Elips untuk target biasa. Target sangat besar memakai bingkai yang tetap muat di layar.
    ellipse = screen.contains(ring_rect(target))
    ring = (ring_rect(target) if ellipse else frame_rect(target)).intersected(screen)
    label = _place_label(ring, screen, label_size) if label_size else None
    window = ring.united(label) if label else ring
    if window == screen:
        return None
    return HighlightLayout(
        window=window, ring=ring, label=label, target=QRect(target), ellipse=ellipse
    )


def ellipse_box(target: QRect) -> QRectF:
    """Elips terkecil (dengan jarak RING_OFFSET) yang memuat keempat sudut target."""
    center = QRectF(target).center()
    half_width = target.width() / math.sqrt(2) + RING_OFFSET
    half_height = target.height() / math.sqrt(2) + RING_OFFSET
    return QRectF(
        center.x() - half_width, center.y() - half_height, 2 * half_width, 2 * half_height
    )


def frame_box(target: QRect) -> QRectF:
    return QRectF(target).adjusted(-RING_OFFSET, -RING_OFFSET, RING_OFFSET, RING_OFFSET)


def frame_rect(target: QRect) -> QRect:
    box = frame_box(target).adjusted(-RING_MARGIN, -RING_MARGIN, RING_MARGIN, RING_MARGIN)
    return box.toAlignedRect()


def ring_rect(target: QRect) -> QRect:
    """Area jendela overlay untuk elips beserta pendarnya."""
    box = ellipse_box(target).adjusted(-RING_MARGIN, -RING_MARGIN, RING_MARGIN, RING_MARGIN)
    return box.toAlignedRect()


def _place_label(ring: QRect, screen: QRect, size: QSize) -> QRect | None:
    """Coba bawah, atas, kanan, lalu kiri. Kalau tidak ada ruang, tanpa label."""
    width, height = size.width(), size.height()
    screen_right = screen.x() + screen.width()
    screen_bottom = screen.y() + screen.height()
    x = max(screen.x(), min(ring.x(), screen_right - width))
    y = max(screen.y(), min(ring.y(), screen_bottom - height))

    candidates = (
        QPoint(x, ring.y() + ring.height() + LABEL_GAP),
        QPoint(x, ring.y() - LABEL_GAP - height),
        QPoint(ring.x() + ring.width() + LABEL_GAP, y),
        QPoint(ring.x() - LABEL_GAP - width, y),
    )
    for corner in candidates:
        label = QRect(corner, size)
        if screen.contains(label):
            return label
    return None


class OverlayWindow(QWidget):
    """Satu highlight pada satu waktu. Tidak bisa diklik dan tidak bisa difokus."""

    highlight_changed = Signal(bool)

    def __init__(self) -> None:
        # Sengaja tanpa parent: jendela yang dimiliki panel akan selalu menutupi panel.
        super().__init__(None, OVERLAY_FLAGS)
        self.setWindowTitle("Kaelo Highlight")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        # Overlay tidak boleh menahan aplikasi tetap hidup setelah panel ditutup.
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._font = QFont(self.font())
        self._font.setPixelSize(LABEL_FONT_PIXELS)
        self._font.setWeight(QFont.Weight.DemiBold)
        self._layout: HighlightLayout | None = None
        self._suppressed = False
        self.label_text = ""

        self._watch_screens()

    @property
    def has_highlight(self) -> bool:
        """Ada target yang sedang ditandai, terlihat atau sedang disembunyikan sementara."""
        return self._layout is not None

    def set_suppressed(self, suppressed: bool) -> None:
        """Sembunyikan sementara tanpa membuang posisi, misalnya saat pengguna pindah aplikasi.

        Tidak memancarkan `highlight_changed`, karena panduannya tidak berhenti.
        """
        self._suppressed = suppressed
        if suppressed:
            self.hide()
        elif self._layout is not None:
            self.show()
            self.raise_()

    def show_highlight(self, rect: QRect, label: str = "") -> bool:
        """Tampilkan highlight. False berarti target ditolak dan highlight lama dihapus."""
        screen = self._screen_containing(rect)
        if screen is None:
            self.clear_highlight()
            return False

        text, size = self._fit_label(label)
        layout = layout_highlight(rect, screen.geometry(), size)
        if layout is None:
            self.clear_highlight()
            return False

        self._layout = layout
        self.label_text = text
        self.setGeometry(layout.window)
        if not self._suppressed:
            self.show()
            self.raise_()
        self.update()
        self.highlight_changed.emit(True)
        return True

    def clear_highlight(self) -> None:
        if self._layout is None:
            return
        self._layout = None
        self.label_text = ""
        self.hide()
        self.highlight_changed.emit(False)

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._layout is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Layout memakai koordinat global, sedangkan painter memakai koordinat jendela.
        painter.translate(-self._layout.window.topLeft())
        self._paint_ring(painter, self._layout)
        if self._layout.label is not None:
            self._paint_label(painter, self._layout.label)
        painter.end()

    def _paint_ring(self, painter: QPainter, layout: HighlightLayout) -> None:
        """Elips bercahaya di sekitar target, bahasa visual pendar Kaelo."""
        ellipse = QPainterPath()
        if layout.ellipse:
            ellipse.addEllipse(ellipse_box(layout.target))
        else:
            # Sudut 12 dengan jarak 10: sudut target tetap di dalam garis.
            ellipse.addRoundedRect(frame_box(layout.target), FRAME_RADIUS, FRAME_RADIUS)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Pendar hanya di luar elips, supaya target tetap jernih.
        outside = QPainterPath()
        outside.addRect(QRectF(self._layout.window).adjusted(-GLOW_WIDTH, -GLOW_WIDTH, GLOW_WIDTH, GLOW_WIDTH))
        painter.save()
        painter.setClipPath(outside.subtracted(ellipse))
        # Tiga lapis makin tipis makin pekat: pendar memudar keluar, bukan pita datar.
        for scale, alpha in ((1.0, GLOW_ALPHA // 3), (0.65, GLOW_ALPHA // 2), (0.35, GLOW_ALPHA)):
            painter.setPen(QPen(with_alpha(HIGHLIGHT, alpha), GLOW_WIDTH * scale))
            painter.drawPath(ellipse)
        painter.restore()
        # Garis luar gelap supaya oranye tetap terlihat di aplikasi terang.
        for color, width in ((QColor(HIGHLIGHT_OUTLINE), OUTLINE_WIDTH), (QColor(HIGHLIGHT), ACCENT_WIDTH)):
            painter.setPen(QPen(color, width))
            painter.drawPath(ellipse)

    def _paint_label(self, painter: QPainter, label: QRect) -> None:
        painter.setPen(QPen(QColor(HIGHLIGHT_OUTLINE), 1))
        painter.setBrush(QColor(HIGHLIGHT))
        box = QRectF(label).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.drawRoundedRect(box, box.height() / 2, box.height() / 2)
        painter.setPen(QColor(HIGHLIGHT_TEXT))
        painter.setFont(self._font)
        # drawText tidak merender HTML, jadi aman untuk teks dari AI.
        painter.drawText(label, int(Qt.AlignmentFlag.AlignCenter), self.label_text)

    def _fit_label(self, label: str) -> tuple[str, QSize | None]:
        text = " ".join(label.split())[:LABEL_MAX_CHARACTERS]
        if not text:
            return "", None
        metrics = QFontMetrics(self._font)
        available = LABEL_MAX_WIDTH - 2 * LABEL_PADDING
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, available)
        width = metrics.horizontalAdvance(text) + 2 * LABEL_PADDING
        return text, QSize(width, metrics.height() + LABEL_PADDING)

    def _screen_containing(self, rect: QRect) -> QScreen | None:
        if rect.isEmpty():
            return None
        screens = QGuiApplication.screens()
        return next((screen for screen in screens if screen.geometry().contains(rect)), None)

    def _watch_screens(self) -> None:
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._on_screens_changed)
        app.screenRemoved.connect(self._on_screens_changed)
        for screen in QGuiApplication.screens():
            screen.geometryChanged.connect(self._on_screens_changed)
            screen.logicalDotsPerInchChanged.connect(self._on_screens_changed)

    def _on_screens_changed(self, *_: object) -> None:
        # Posisi lama tidak bisa dipercaya lagi setelah resolusi, DPI, atau monitor berubah.
        self.clear_highlight()
