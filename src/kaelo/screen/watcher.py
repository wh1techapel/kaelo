"""Mengawasi jendela target selama panduan (CP6): di mana pengguna dan di mana jendelanya.

Hanya menanyakan Windows posisi dan jendela yang aktif, tidak mengambil gambar dan tidak
memanggil AI. Berjalan sekitar 7 kali per detik selama sesi panduan, dan berhenti total di
luar sesi.
"""

import os
from enum import StrEnum

from PySide6.QtCore import QObject, QTimer, Signal

from kaelo.screen.windows import Problem, TargetWindow, WindowState, WindowSystem

INTERVAL_MS = 150
# Pindah ke aplikasi lain harus bertahan dua pemeriksaan. Klik sekilas di taskbar tidak
# membuat compact mengecil lalu membesar lagi.
AWAY_CHECKS = 2


class Presence(StrEnum):
    TARGET = "target"  # pengguna sedang di jendela yang dipandu
    KAELO = "kaelo"  # pengguna sedang di jendela Kaelo
    ELSEWHERE = "elsewhere"  # aplikasi lain, atau jendela target diperkecil
    UNKNOWN = "unknown"


class TargetWatcher(QObject):
    changed = Signal()  # presence, posisi, atau masalah jendela berubah

    def __init__(
        self, windows: WindowSystem, own_process: int | None = None, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._windows = windows
        self._own = os.getpid() if own_process is None else own_process
        self._target: TargetWindow | None = None
        self._state = WindowState(Problem.GONE)
        self._presence = Presence.UNKNOWN
        self._away = 0
        self._title = ""
        self._timer = QTimer(self)
        self._timer.setInterval(INTERVAL_MS)
        self._timer.timeout.connect(self.check)

    @property
    def presence(self) -> Presence:
        return self._presence

    @property
    def state(self) -> WindowState:
        return self._state

    @property
    def title(self) -> str:
        """Judul jendela target sekarang. Hanya dibaca di sini untuk peringatan layar sensitif."""
        return self._title

    @property
    def watching(self) -> bool:
        return self._timer.isActive()

    def watch(self, target: TargetWindow) -> None:
        if target != self._target:
            self._presence = Presence.UNKNOWN
            self._away = 0
        self._target = target
        if not self._timer.isActive():
            self._timer.start()
        self.check()

    def stop(self) -> None:
        self._timer.stop()
        self._target = None
        self._presence = Presence.UNKNOWN
        self._away = 0
        self._title = ""

    def check(self) -> None:
        if self._target is None:
            return
        state = self._windows.inspect(self._target)
        presence = self._presence_now(state)
        if presence is Presence.ELSEWHERE:
            self._away += 1
            if self._away < AWAY_CHECKS and self._presence is not Presence.ELSEWHERE:
                presence = self._presence
        else:
            self._away = 0
        moved = state.rect != self._state.rect or state.problem != self._state.problem
        title = self._windows.window_title(self._target) if state.problem is None else self._title
        renamed = title != self._title
        if presence is self._presence and not moved and not renamed:
            return
        self._state, self._presence, self._title = state, presence, title
        self.changed.emit()

    def _presence_now(self, state: WindowState) -> Presence:
        if state.problem in (Problem.GONE, Problem.MINIMIZED, Problem.HIDDEN):
            return Presence.ELSEWHERE
        foreground = self._windows.foreground_process_id()
        if self._target is not None and foreground == self._target.process_id:
            return Presence.TARGET
        if foreground == self._own:
            return Presence.KAELO
        return Presence.ELSEWHERE
