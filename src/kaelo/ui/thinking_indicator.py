"""Indikator berpikir Kaelo (R.2), terinspirasi baris status Claude Code.

Baris atas: percik Kaelo yang berdenyut, kata kerja yang bergilir dengan kilau berjalan, dan
detik yang sudah lewat. Baris bawah: tahap yang benar-benar terjadi ("Melihat jendela
Spotify"). Kata bergilir memberi rasa hidup, tahapnya menjaga kejujuran.

Aturan gerak:
- Animasi tetap jalan saat compact tidak aktif. Kaelo sengaja membawa aplikasi pilihanmu ke
  depan saat berpikir, jadi justru di saat itu tanda hidupnya paling dibutuhkan. Timer hanya
  hidup selama indikator terlihat, dan berpikir biasanya hanya beberapa detik.
- Reduced motion, animasi dimatikan, atau High Contrast: tanpa kilau dan tanpa denyut, kata
  tidak bergilir. Detik dan tahap tetap diperbarui.
- Screen reader hanya diberi tahu tahap (lewat pemilik), tidak setiap kata bergilir.
"""

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from kaelo.ui.theme import (
    CREAM,
    EMBER,
    ORANGE,
    FontSize,
    Space,
    is_high_contrast,
    motion_allowed,
    on_motion_preference_changed,
)
from kaelo.ui.widgets import TextLabel

VERBS = (
    "Mengintip layar",
    "Menimbang",
    "Menelusuri",
    "Mencermati",
    "Meracik langkah",
    "Menerawang",
    "Menyisir tombol",
    "Memindai",
    "Menakar",
    "Mengamati",
    "Menyusun petunjuk",
    "Menajamkan mata",
    "Mencari tombolnya",
    "Merenung sebentar",
)
STILL_VERB = "Berpikir"
VERB_SECONDS = 2.6  # cukup lama untuk dibaca, cukup cepat untuk terasa hidup
FADE_SECONDS = 0.28
SHIMMER_SECONDS = 1.9
SHOW_ELAPSED_AFTER = 3  # di bawah ini angka detik hanya mengganggu
SLOW_AFTER = 15
SLOW_NOTE = "Lebih lama dari biasanya. Kaelo menunggu paling lama 30 detik."
FRAME_MS = 33  # 30 FPS: kilau halus tanpa membebani aplikasi yang sedang dipandu
SPARK = 18
SPARK_RAYS = 6


def elapsed_text(seconds: float) -> str:
    """'' sebelum 3 detik, lalu '4 dtk'. Di atas semenit: '1 mnt 5 dtk'."""
    whole = int(seconds)
    if whole < SHOW_ELAPSED_AFTER:
        return ""
    if whole < 60:
        return f"{whole} dtk"
    return f"{whole // 60} mnt {whole % 60} dtk"


def verb_at(order: list[str], seconds: float) -> tuple[str, float]:
    """Kata ke berapa pada detik ini, dan seberapa terlihat (0..1) karena memudar."""
    index = int(seconds // VERB_SECONDS)
    into = seconds - index * VERB_SECONDS
    # Kata pertama langsung terlihat: tanda berpikir tidak boleh kosong di detik pertama.
    fade_in = 1.0 if index == 0 else min(1.0, into / FADE_SECONDS)
    fade_out = min(1.0, (VERB_SECONDS - into) / FADE_SECONDS)
    return order[index % len(order)], max(0.0, min(fade_in, fade_out))


def spark_reach(phase: float) -> float:
    """Panjang sinar percik, 0.35..1, naik turun seperti napas cepat."""
    return 0.35 + 0.65 * (0.5 - 0.5 * math.cos(phase * 2 * math.pi))


class VerbLine(QWidget):
    """Satu baris yang dilukis sendiri: percik, kata berkilau, detik."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        font = QFont(self.font())
        font.setPointSizeF(FontSize.STEP)
        font.setWeight(QFont.Weight.DemiBold)
        self._verb_font = font
        small = QFont(self.font())
        small.setPointSizeF(FontSize.CAPTION)
        self._small_font = small
        self.verb = STILL_VERB
        self.opacity = 1.0
        self.shimmer = -1.0  # posisi kilau 0..1, negatif berarti tanpa kilau
        self.spark = 1.0
        self.spin = 0.0
        self.elapsed = ""

    def sizeHint(self) -> QSize:
        height = math.ceil(QFontMetricsF(self._verb_font).height()) + Space.XS
        return QSize(240, max(height, SPARK + Space.XS))

    def minimumSizeHint(self) -> QSize:
        return QSize(SPARK * 4, self.sizeHint().height())

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        contrast = is_high_contrast()
        palette = self.palette()
        accent = palette.highlight().color() if contrast else QColor(ORANGE)
        text_color = palette.windowText().color() if contrast else QColor(ORANGE)
        muted = palette.windowText().color() if contrast else QColor(EMBER.muted_text)
        middle = self.height() / 2

        self._paint_spark(painter, QPointF(SPARK / 2, middle), accent)

        left = SPARK + Space.S
        painter.setFont(self._small_font)
        small = QFontMetricsF(self._small_font)
        elapsed_width = small.horizontalAdvance(self.elapsed) if self.elapsed else 0.0
        if self.elapsed:
            painter.setPen(muted)
            painter.drawText(
                QRectF(self.width() - elapsed_width, 0, elapsed_width, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                self.elapsed,
            )

        painter.setFont(self._verb_font)
        metrics = QFontMetricsF(self._verb_font)
        room = max(0.0, self.width() - left - elapsed_width - Space.S)
        text = metrics.elidedText(f"{self.verb}…", Qt.TextElideMode.ElideRight, room)
        width = metrics.horizontalAdvance(text)
        area = QRectF(left, 0, width + 1, self.height())
        painter.setOpacity(self.opacity)
        painter.setPen(self._text_pen(text_color, area, contrast))
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        painter.end()

    def _text_pen(self, base: QColor, area: QRectF, contrast: bool) -> QPen:
        if contrast or self.shimmer < 0:
            return QPen(base)
        # Pita terang berjalan dari kiri ke kanan, seperti kilau di Claude Code.
        band = 0.22
        center = -band + self.shimmer * (1 + 2 * band)
        gradient = QLinearGradient(area.left(), 0, area.right(), 0)
        gradient.setColorAt(0.0, base)
        for offset, color in (
            (center - band, base),
            (center, QColor(CREAM)),
            (center + band, base),
        ):
            if 0.0 < offset < 1.0:
                gradient.setColorAt(offset, color)
        gradient.setColorAt(1.0, base)
        return QPen(gradient, 1)

    def _paint_spark(self, painter: QPainter, center: QPointF, color: QColor) -> None:
        """Bintang kecil bersinar enam, sinarnya memanjang dan memendek."""
        radius = SPARK / 2
        reach = radius * self.spark
        inner = radius * 0.16
        path = QPainterPath()
        for ray in range(SPARK_RAYS):
            angle = self.spin + ray * math.pi / (SPARK_RAYS / 2)
            tip = center + QPointF(math.cos(angle) * reach, math.sin(angle) * reach)
            side = angle + math.pi / 2
            offset = QPointF(math.cos(side) * inner, math.sin(side) * inner)
            path.moveTo(center + offset)
            path.lineTo(tip)
            path.lineTo(center - offset)
            path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPath(path)
        painter.drawEllipse(center, inner * 1.3, inner * 1.3)


class ThinkingIndicator(QWidget):
    """Tanda Kaelo sedang berpikir. Pemilik memanggil `start`, `set_stage`, dan `stop`."""

    stage_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None, *, seed: int | None = None) -> None:
        super().__init__(parent)
        self._random = random.Random(seed)
        self._order = list(VERBS)
        self._started = 0.0
        self._running = False
        self._animation_allowed = True
        self._stage = ""
        self.line = VerbLine()
        self.stage_label = TextLabel("", "caption")
        self.stage_label.setContentsMargins(SPARK + Space.S, 0, 0, 0)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.line)
        column.addLayout(row)
        column.addWidget(self.stage_label)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._clock = QTimer(self)  # detik tetap berjalan meski tanpa animasi
        self._clock.setInterval(250)
        self._clock.timeout.connect(self._tick)
        self._style_hints = QGuiApplication.styleHints()
        self._accessibility = self._style_hints.accessibility()
        on_motion_preference_changed(self._accessibility, self._refresh)
        self.hide()

    # API

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_animating(self) -> bool:
        return self._timer.isActive()

    @property
    def stage(self) -> str:
        return self._stage

    @property
    def verb(self) -> str:
        return self.line.verb

    def start(self, stage: str = "") -> None:
        if not self._running:
            self._running = True
            self._random.shuffle(self._order)
            self._started = time.monotonic()
        self.set_stage(stage)
        self.show()
        self._refresh()
        self._tick()

    def stop(self) -> None:
        self._running = False
        self._stage = ""
        self._timer.stop()
        self._clock.stop()
        self.hide()

    def set_stage(self, stage: str) -> None:
        if stage == self._stage:
            return
        self._stage = stage
        self._show_stage()
        self.setAccessibleName(f"Kaelo sedang berpikir. {stage}".strip())
        self.stage_changed.emit(stage)

    def set_animation_allowed(self, allowed: bool) -> None:
        self._animation_allowed = allowed
        self._refresh()

    def can_animate(self) -> bool:
        return (
            self._animation_allowed
            and not is_high_contrast()
            and motion_allowed(self._accessibility)
            and self.isVisible()
            and not self.window().isMinimized()
        )

    def elapsed_seconds(self) -> float:
        return time.monotonic() - self._started if self._running else 0.0

    # Internal

    def _show_stage(self) -> None:
        slow = self.elapsed_seconds() >= SLOW_AFTER
        text = f"{self._stage} {SLOW_NOTE}".strip() if slow else self._stage
        if text != self.stage_label.text():
            self.stage_label.setText(text)
        self.stage_label.setVisible(bool(text))

    def _refresh(self, *_: object) -> None:
        if not self._running or not self.isVisible():
            self._timer.stop()
            self._clock.stop()
            return
        self._clock.start()
        if self.can_animate():
            if not self._timer.isActive():
                self._timer.start(FRAME_MS)
        else:
            self._timer.stop()

    def _tick(self) -> None:
        seconds = self.elapsed_seconds()
        line = self.line
        if self.can_animate():
            line.verb, line.opacity = verb_at(self._order, seconds)
            line.shimmer = (seconds % SHIMMER_SECONDS) / SHIMMER_SECONDS
            line.spark = spark_reach(seconds / 1.2)
            line.spin = seconds * 0.9
        else:
            line.verb, line.opacity, line.shimmer, line.spark, line.spin = (
                STILL_VERB, 1.0, -1.0, 1.0, 0.0
            )
            if self._timer.isActive():
                self._timer.stop()
        line.elapsed = elapsed_text(seconds)
        self._show_stage()
        line.update()

    def showEvent(self, event) -> None:  # noqa: ANN001
        super().showEvent(event)
        self._refresh()

    def hideEvent(self, event) -> None:  # noqa: ANN001
        super().hideEvent(event)
        self._timer.stop()
        self._clock.stop()
