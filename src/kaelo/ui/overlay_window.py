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

from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPaintEvent,
    QPen,
    QScreen,
)
from PySide6.QtWidgets import QWidget

from kaelo.ui.theme import HIGHLIGHT, HIGHLIGHT_OUTLINE, HIGHLIGHT_TEXT
from kaelo.ui.widgets import line_pen, paint_corners

RING_PADDING = 8
MIN_TARGET_SIDE = 4
# Di atas ini highlight praktis menutup seluruh layar dan tidak menunjuk apa pun.
MAX_SCREEN_COVERAGE = 0.95

OUTLINE_WIDTH = 6
ACCENT_WIDTH = 3
ARM_LENGTH = 18
CORNER_RADIUS = 6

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

    padding = RING_PADDING
    ring = target.adjusted(-padding, -padding, padding, padding).intersected(screen)
    label = _place_label(ring, screen, label_size) if label_size else None
    window = ring.united(label) if label else ring
    if window == screen:
        return None
    return HighlightLayout(window=window, ring=ring, label=label)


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
        self.label_text = ""

        self._watch_screens()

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
        self._paint_ring(painter, self._layout.ring)
        if self._layout.label is not None:
            self._paint_label(painter, self._layout.label)
        painter.end()

    def _paint_ring(self, painter: QPainter, ring: QRect) -> None:
        # Seluruh garis berada di padding, supaya target sendiri tidak tertutup.
        inset = OUTLINE_WIDTH / 2 + 0.5
        box = QRectF(ring).adjusted(inset, inset, -inset, -inset)
        arm = min(ARM_LENGTH, box.width() / 2, box.height() / 2)
        radius = min(CORNER_RADIUS, arm)
        # Garis luar gelap membuat oranye tetap terlihat di aplikasi terang.
        for color, width in ((HIGHLIGHT_OUTLINE, OUTLINE_WIDTH), (HIGHLIGHT, ACCENT_WIDTH)):
            paint_corners(painter, box, line_pen(QColor(color), width), arm, radius)

    def _paint_label(self, painter: QPainter, label: QRect) -> None:
        painter.setPen(QPen(QColor(HIGHLIGHT_OUTLINE), 1))
        painter.setBrush(QColor(HIGHLIGHT))
        painter.drawRoundedRect(QRectF(label).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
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
