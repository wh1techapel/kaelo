"""Widget latar tempat Kaelo si bola hidup.

Aturan hemat: animasi hanya berjalan saat jendela terlihat, aktif, tidak di-minimize,
dan pengguna tidak meminta gerak dikurangi. Saat OBS yang aktif, Kaelo memakai 0 CPU.
"""

import time

from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QHideEvent, QImage, QPainter, QPaintEvent, QShowEvent
from PySide6.QtWidgets import QWidget

from kaelo.ui.orb_motion import Mood, OrbMotion, Spring
from kaelo.ui.orb_painter import OrbShape, paint_orb, paint_outline
from kaelo.ui.theme import is_high_contrast

FAST_FRAME_MS = 16  # 60 FPS selama berkedip, melirik, bereaksi, dan berpindah
CALM_FRAME_MS = 50  # 20 FPS saat hanya bernapas. Geraknya di bawah 3 px per frame
LIVELY_SECONDS = 1.2
LONGEST_STEP = 0.1  # detik, supaya tidak melompat setelah proses sempat tertahan


class OrbView(QWidget):
    def __init__(self, parent: QWidget, motion: OrbMotion | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.motion = motion or OrbMotion()
        self._center_x = Spring(0.0, stiffness=80, damping=15)
        self._top = Spring(0.0, stiffness=80, damping=15)
        self._radius = Spring(1.0, stiffness=80, damping=16)
        self._peek = Spring(0.0, stiffness=90, damping=16)
        self._has_shape = False
        self._animation_allowed = True
        self._only_bottom = False
        self._lively_until = 0.0
        self._last_tick = 0.0
        self._light: QImage | None = None

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)

        # Referensi keduanya disimpan, kalau tidak objek hint ikut terhapus oleh PySide.
        self._style_hints = QGuiApplication.styleHints()
        self._accessibility = self._style_hints.accessibility()
        self._accessibility.motionPreferenceChanged.connect(self.refresh)
        QGuiApplication.instance().applicationStateChanged.connect(self.refresh)
        parent.installEventFilter(self)

    @property
    def is_animating(self) -> bool:
        return self._timer.isActive()

    def can_animate(self) -> bool:
        window = self.window()
        return (
            self._animation_allowed
            and not is_high_contrast()
            and self._accessibility.motionPreference() == Qt.MotionPreference.NoPreference
            and self.isVisible()
            and not window.isMinimized()
            # Saat berpikir Kaelo membawa aplikasi pilihanmu ke depan. Justru saat itu
            # bola harus tetap hidup, jadi berpikir boleh bergerak walau jendela tidak aktif.
            and (window.isActiveWindow() or self.motion.mood is Mood.THINKING)
        )

    def set_animation_allowed(self, allowed: bool) -> None:
        self._animation_allowed = allowed
        self.refresh()

    def set_mood(self, mood: Mood) -> None:
        if mood is self.motion.mood:
            return
        self.motion.set_mood(mood)
        self.refresh()
        self._be_lively()
        if not self.is_animating:
            self.update()

    def look_toward(self, position: QPointF) -> None:
        eyes_y = self._top.value + self._peek.value * 0.6
        x = (position.x() - self._center_x.value) / max(1.0, self.width() / 2)
        y = (position.y() - eyes_y) / max(1.0, self.height() / 2)
        self.motion.look_at(x, y)

    def set_shape(self, shape: OrbShape, *, immediate: bool = False) -> None:
        """Pindahkan bola. Biasanya meluncur, langsung lompat saat resize."""
        immediate = immediate or not self._has_shape or not self.can_animate()
        self._has_shape = True
        targets = (
            (self._center_x, shape.center_x),
            (self._top, shape.top),
            (self._radius, shape.radius),
            (self._peek, shape.peek),
        )
        for spring, value in targets:
            spring.target = value
            if immediate:
                spring.finish()
        if immediate:
            self.update()
        else:
            self._be_lively()

    def set_only_bottom(self, only_bottom: bool) -> None:
        """Saat percakapan, cukup gambar ulang strip bawah supaya pesan tidak ikut digambar."""
        self._only_bottom = only_bottom
        self.update()

    def refresh(self, *_: object) -> None:
        if self.can_animate():
            if not self.is_animating:
                self._last_tick = time.monotonic()
                self._timer.start(CALM_FRAME_MS)
        else:
            self._timer.stop()
            for spring in (self._center_x, self._top, self._radius, self._peek):
                spring.finish()
            self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        handle = self.window().windowHandle()
        if handle is not None:
            # Hanya gerakan mouse di atas jendela Kaelo sendiri. Bukan hook global.
            handle.installEventFilter(self)
        self.refresh()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.MouseMove and not isinstance(watched, QWidget):
            self.look_toward(event.position())
        elif kind == QEvent.Type.Leave:
            self.motion.look_at(0, 0)
        elif kind in (
            QEvent.Type.WindowActivate,
            QEvent.Type.WindowDeactivate,
            QEvent.Type.WindowStateChange,
        ):
            self.refresh()
        return False

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setClipRect(event.rect())
        area = QRectF(self.rect())
        shape = OrbShape(
            center_x=self._center_x.value,
            top=self._top.value,
            radius=self._radius.value,
            peek=self._peek.value,
        )
        if is_high_contrast():
            paint_outline(painter, area, shape, self.palette())
        else:
            frozen = not self._animation_allowed or (
                self._accessibility.motionPreference() != Qt.MotionPreference.NoPreference
            )
            pose = self.motion.still_pose() if frozen else self.motion.pose()
            visible = QRectF(event.rect())
            self._light = paint_orb(painter, area, shape, pose, visible, self._light)
        painter.end()

    def _tick(self) -> None:
        if not self.can_animate():
            self.refresh()
            return
        now = time.monotonic()
        seconds = min(LONGEST_STEP, now - self._last_tick)
        self._last_tick = now

        self.motion.step(seconds)
        moving = False
        top_before = self._top.value
        for spring in (self._center_x, self._top, self._radius, self._peek):
            spring.step(seconds)
            moving = moving or not spring.settled

        lively = moving or now < self._lively_until or self.motion.needs_smooth_frames
        wanted = FAST_FRAME_MS if lively else CALM_FRAME_MS
        if self._timer.interval() != wanted:
            self._timer.setInterval(wanted)

        if self._only_bottom and not moving:
            start = int(max(0.0, min(top_before, self._top.value) - self._radius.value * 0.1))
            self.update(QRect(0, start, self.width(), self.height() - start))
        else:
            self.update()

    def _be_lively(self) -> None:
        self._lively_until = time.monotonic() + LIVELY_SECONDS
        if self.is_animating:
            self._timer.setInterval(FAST_FRAME_MS)
