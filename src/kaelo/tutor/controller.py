"""State machine sesi panduan. Tanpa window, capture, atau jaringan.

Baru state PRD §6.3 yang sudah punya perilaku. Capture CP3 terjadi sekejap atas permintaan
pengguna dan tidak mengubah state. ANALYZING dan state setelahnya menyusul di CP5 sampai CP8.
"""

import logging
from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import QObject, Signal

from kaelo.screen.windows import TargetWindow

logger = logging.getLogger("kaelo")


class State(StrEnum):
    IDLE = "idle"
    CONSENT_REQUIRED = "consent_required"
    WAITING_FOR_USER = "waiting_for_user"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass(frozen=True)
class Step:
    number: int
    total: int
    instruction: str
    detail: str


# Alur enam langkah dan perpindahan antar langkah dibuat di CP4.
DEMO_STEP = Step(
    number=1,
    total=6,
    instruction="Klik tombol + di bawah panel Sources.",
    detail=(
        "Kotak DEMO di layar hanya area contoh, bukan posisi tombol ini. "
        "Langkah berikutnya belum tersedia."
    ),
)


class GuidanceController(QObject):
    """Satu-satunya pemilik state panduan.

    Setiap aksi mengembalikan False jika tidak sah dari state sekarang. Panduan hanya
    bisa berjalan setelah `grant_consent`, dan izin itu hangus saat sesi berhenti.
    """

    state_changed = Signal(object)  # State

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._state = State.IDLE
        self._target: TargetWindow | None = None

    @property
    def state(self) -> State:
        return self._state

    @property
    def is_active(self) -> bool:
        return self._state in (State.WAITING_FOR_USER, State.PAUSED)

    @property
    def target(self) -> TargetWindow | None:
        """Jendela yang diizinkan untuk sesi ini. None berarti tidak ada izin."""
        return self._target

    @property
    def step(self) -> Step | None:
        return DEMO_STEP if self.is_active else None

    def request_guidance(self) -> bool:
        if self._state not in (State.IDLE, State.STOPPED):
            return False
        return self._move_to(State.CONSENT_REQUIRED)

    def grant_consent(self, target: TargetWindow | None) -> bool:
        if self._state is not State.CONSENT_REQUIRED or target is None:
            return False
        self._target = target
        return self._move_to(State.WAITING_FOR_USER)

    def decline_consent(self) -> bool:
        if self._state is not State.CONSENT_REQUIRED:
            return False
        return self._move_to(State.IDLE)

    def pause(self) -> bool:
        if self._state is not State.WAITING_FOR_USER:
            return False
        return self._move_to(State.PAUSED)

    def resume(self) -> bool:
        if self._state is not State.PAUSED:
            return False
        return self._move_to(State.WAITING_FOR_USER)

    def stop(self) -> bool:
        if self._state in (State.IDLE, State.STOPPED):
            return False
        self._target = None
        return self._move_to(State.STOPPED)

    def _move_to(self, state: State) -> bool:
        # Hanya nama state. Judul jendela dan isi percakapan tidak masuk log (NFR-02).
        logger.info("Panduan: %s -> %s", self._state, state)
        self._state = state
        self.state_changed.emit(state)
        return True
