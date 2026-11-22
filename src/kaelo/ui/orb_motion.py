"""Gerak dan ekspresi Kaelo si bola, tanpa menggambar apa pun.

Semua perubahan lewat pegas, bukan animasi berdurasi tetap. Karena itu ekspresi bisa
dipotong kapan saja oleh ekspresi lain tanpa lompat.
"""

import math
import random
from dataclasses import dataclass
from enum import StrEnum

MAX_SUBSTEP = 1 / 120
BREATH_PERIOD = 4.8  # detik, setenang napas orang santai
QUICK_GAZE = 0.25  # kecepatan lirikan yang butuh frame rate penuh
QUICK_STRETCH = 0.02
BLINK_DURATION = 0.24
BLINK_GAP = (2.4, 5.5)
DOUBLE_BLINK_CHANCE = 0.15
HAPPY_DURATION = 1.7


class Mood(StrEnum):
    IDLE = "idle"  # bernapas, melirik kursor
    LISTENING = "listening"  # pengguna mengetik: melihat ke composer
    THINKING = "thinking"  # menyiapkan jawaban: melirik ke atas, cahaya mengalir cepat
    HAPPY = "happy"  # jawaban tiba: mata tersenyum sebentar


@dataclass(frozen=True)
class _MoodStyle:
    flow_speed: float
    wobble: float
    glow: float


MOOD_STYLES = {
    Mood.IDLE: _MoodStyle(flow_speed=1.0, wobble=1.0, glow=1.0),
    Mood.LISTENING: _MoodStyle(flow_speed=1.3, wobble=1.2, glow=1.06),
    Mood.THINKING: _MoodStyle(flow_speed=2.6, wobble=1.55, glow=1.14),
    Mood.HAPPY: _MoodStyle(flow_speed=1.8, wobble=1.4, glow=1.2),
}


@dataclass(frozen=True)
class Pose:
    """Semua yang perlu diketahui painter untuk satu frame."""

    flow: float = 0.0  # fase aliran cahaya dan riak, selalu naik
    breath: float = 0.0  # -1 sampai 1
    wobble: float = 1.0  # kekuatan riak permukaan
    glow: float = 1.0
    stretch: float = 0.0  # positif memanjang ke atas
    openness: float = 1.0  # 0 terpejam
    happiness: float = 0.0  # 1 mata tersenyum
    look_x: float = 0.0  # -1 kiri, 1 kanan
    look_y: float = 0.0  # -1 atas, 1 bawah


class Spring:
    """Pegas teredam. Stabil di frame rate berapa pun karena langkahnya dipecah."""

    def __init__(self, value: float, stiffness: float = 90.0, damping: float = 15.0) -> None:
        self.value = value
        self.target = value
        self.velocity = 0.0
        self._stiffness = stiffness
        self._damping = damping

    @property
    def settled(self) -> bool:
        tolerance = 0.005 * max(1.0, abs(self.target))
        return abs(self.value - self.target) < tolerance and abs(self.velocity) < tolerance * 10

    def step(self, seconds: float) -> None:
        remaining = seconds
        while remaining > 1e-9:
            step = min(remaining, MAX_SUBSTEP)
            force = (self.target - self.value) * self._stiffness - self.velocity * self._damping
            self.velocity += force * step
            self.value += self.velocity * step
            remaining -= step

    def finish(self) -> None:
        self.value, self.velocity = self.target, 0.0


class OrbMotion:
    def __init__(self, seed: int | None = None) -> None:
        self.mood = Mood.IDLE
        self._random = random.Random(seed)
        self._resting_mood = Mood.IDLE
        self._time = 0.0
        self._flow = 0.0
        self._happy_left = 0.0
        self._gaze = (0.0, 0.0)
        self._blink_in = self._random.uniform(*BLINK_GAP)
        self._blink_time: float | None = None

        self._speed = Spring(1.0, stiffness=20, damping=9)
        self._wobble = Spring(1.0, stiffness=20, damping=9)
        self._glow = Spring(1.0, stiffness=30, damping=11)
        self._look_x = Spring(0.0, stiffness=70, damping=14)
        self._look_y = Spring(0.0, stiffness=70, damping=14)
        self._happiness = Spring(0.0, stiffness=110, damping=19)
        # Redaman kecil supaya badannya membal seperti jeli.
        self._stretch = Spring(0.0, stiffness=120, damping=8)

    def set_mood(self, mood: Mood) -> None:
        if mood is Mood.HAPPY:
            self._happy_left = HAPPY_DURATION
            self._stretch.velocity = 0.22  # lompatan kecil
        else:
            self._resting_mood = mood
            self._happy_left = 0.0
        self._apply(mood)

    def rest_as(self, mood: Mood) -> None:
        """Ganti ekspresi setelah senyum selesai, tanpa memotong senyumnya."""
        self._resting_mood = mood

    @property
    def needs_smooth_frames(self) -> bool:
        """Gerak cepat butuh 60 FPS. Napas dan aliran cahaya cukup jauh di bawahnya."""
        gazing = max(abs(self._look_x.velocity), abs(self._look_y.velocity)) > QUICK_GAZE
        bouncing = abs(self._stretch.velocity) > QUICK_STRETCH
        busy = self.mood in (Mood.THINKING, Mood.HAPPY) or not self._happiness.settled
        return self._blink_time is not None or gazing or bouncing or busy

    def look_at(self, x: float, y: float) -> None:
        """Arah lirikan saat santai, relatif terhadap wajah: -1 sampai 1."""
        self._gaze = (max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y)))

    def step(self, seconds: float) -> None:
        self._time += seconds
        if self.mood is Mood.HAPPY:
            self._happy_left -= seconds
            if self._happy_left <= 0:
                self._apply(self._resting_mood)

        self._look_x.target, self._look_y.target = self._look_target()
        for spring in (
            self._speed,
            self._wobble,
            self._glow,
            self._look_x,
            self._look_y,
            self._happiness,
            self._stretch,
        ):
            spring.step(seconds)
        self._flow += seconds * self._speed.value
        self._step_blink(seconds)

    def pose(self) -> Pose:
        pulse = math.sin(self._time * 3.2) * 0.05 * max(0.0, self._speed.value - 1.0)
        return Pose(
            flow=self._flow,
            breath=math.sin(self._time * math.tau / BREATH_PERIOD),
            wobble=self._wobble.value,
            glow=self._glow.value + pulse,
            stretch=self._stretch.value,
            openness=self._openness(),
            happiness=max(0.0, min(1.0, self._happiness.value)),
            look_x=self._look_x.value,
            look_y=self._look_y.value,
        )

    def still_pose(self) -> Pose:
        """Pose diam untuk reduced motion, animasi dimatikan, dan avatar."""
        looking_down = 0.5 if self.mood is Mood.LISTENING else 0.0
        return Pose(wobble=0.0, look_y=looking_down)

    def _apply(self, mood: Mood) -> None:
        self.mood = mood
        style = MOOD_STYLES[mood]
        self._speed.target = style.flow_speed
        self._wobble.target = style.wobble
        self._glow.target = style.glow
        self._happiness.target = 1.0 if mood is Mood.HAPPY else 0.0

    def _look_target(self) -> tuple[float, float]:
        if self.mood is Mood.LISTENING:
            return self._gaze[0] * 0.5, 0.65
        if self.mood is Mood.THINKING:
            return math.sin(self._time * 1.9) * 0.7, -0.6 + math.cos(self._time * 3.8) * 0.12
        if self.mood is Mood.HAPPY:
            return 0.0, -0.2
        # Sedikit melayang, supaya tidak menatap kaku.
        drift_x = math.sin(self._time * 0.53) * 0.16
        drift_y = math.sin(self._time * 0.37) * 0.09
        return self._gaze[0] + drift_x, self._gaze[1] + drift_y

    def _step_blink(self, seconds: float) -> None:
        if self._blink_time is not None:
            self._blink_time += seconds
            if self._blink_time >= BLINK_DURATION:
                self._blink_time = None
                again = self._random.random() < DOUBLE_BLINK_CHANCE
                self._blink_in = 0.12 if again else self._random.uniform(*BLINK_GAP)
            return
        self._blink_in -= seconds
        if self._blink_in <= 0:
            self._blink_time = 0.0

    def _openness(self) -> float:
        if self._blink_time is None:
            return 1.0
        return 1.0 - math.sin(math.pi * self._blink_time / BLINK_DURATION) ** 2
