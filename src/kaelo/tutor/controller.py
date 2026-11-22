"""State machine sesi panduan. Tanpa window, capture, atau jaringan.

Baru state PRD §6.3 yang sudah punya perilaku. Capture CP3 terjadi sekejap atas permintaan
pengguna dan tidak mengubah state. ANALYZING dan state setelahnya menyusul di CP5 sampai CP8.

Sejak CP4 langkah berasal dari provider (mock sekarang). Pengguna yang memindah langkah
lewat Lanjut, Kembali, dan Ulangi, karena Kaelo belum bisa melihat hasil kliknya.
"""

import logging
from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import QObject, Signal

from kaelo.ai.guidance import GuidanceResult
from kaelo.ai.mock_provider import MockProvider
from kaelo.screen.windows import TargetWindow

logger = logging.getLogger("kaelo")


class State(StrEnum):
    IDLE = "idle"
    CONSENT_REQUIRED = "consent_required"
    WAITING_FOR_USER = "waiting_for_user"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"


# State dengan izin yang masih berlaku. COMPLETED masih sesi yang sama sampai Selesai.
SESSION_STATES = (State.WAITING_FOR_USER, State.PAUSED, State.COMPLETED)
STEPPING_STATES = (State.WAITING_FOR_USER, State.PAUSED)


@dataclass(frozen=True)
class Step:
    number: int
    total: int
    guidance: GuidanceResult

    @property
    def instruction(self) -> str:
        return self.guidance.instruction

    @property
    def detail(self) -> str:
        return self.guidance.why


@dataclass(frozen=True)
class Summary:
    """Sampai mana sesi terakhir berjalan, untuk pesan ringkasan di percakapan."""

    reached: int
    total: int
    completed: bool


class GuidanceController(QObject):
    """Satu-satunya pemilik state panduan.

    Setiap aksi mengembalikan False jika tidak sah dari state sekarang. Panduan hanya
    bisa berjalan setelah `grant_consent`, dan izin itu hangus saat sesi berhenti.
    """

    state_changed = Signal(object)  # State
    step_changed = Signal(object)  # Step, saat nomor langkah berubah di state yang sama

    def __init__(self, provider: MockProvider | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._provider = provider or MockProvider()
        self._state = State.IDLE
        self._target: TargetWindow | None = None
        self._goal = ""
        self._number = 0
        self._summary: Summary | None = None

    @property
    def state(self) -> State:
        return self._state

    @property
    def is_active(self) -> bool:
        return self._state in SESSION_STATES

    @property
    def is_demo(self) -> bool:
        return self._provider.is_demo

    @property
    def target(self) -> TargetWindow | None:
        """Jendela yang diizinkan untuk sesi ini. None berarti tidak ada izin."""
        return self._target

    @property
    def goal(self) -> str:
        return self._goal

    @property
    def step(self) -> Step | None:
        if not self.is_active:
            return None
        return Step(self._number, self._provider.total, self._provider.step(self._number))

    @property
    def summary(self) -> Summary | None:
        """Ringkasan sesi yang baru berhenti. None jika sesi berhenti sebelum mulai."""
        return self._summary

    def request_guidance(self, goal: str = "") -> bool:
        if self._state not in (State.IDLE, State.STOPPED):
            return False
        self._goal = goal.strip()
        self._summary = None
        return self._move_to(State.CONSENT_REQUIRED)

    def grant_consent(self, target: TargetWindow | None) -> bool:
        if self._state is not State.CONSENT_REQUIRED or target is None:
            return False
        self._target = target
        self._number = 1
        return self._move_to(State.WAITING_FOR_USER)

    def decline_consent(self) -> bool:
        if self._state is not State.CONSENT_REQUIRED:
            return False
        self._goal = ""
        return self._move_to(State.IDLE)

    def pause(self) -> bool:
        if self._state is not State.WAITING_FOR_USER:
            return False
        return self._move_to(State.PAUSED)

    def resume(self) -> bool:
        if self._state is not State.PAUSED:
            return False
        return self._move_to(State.WAITING_FOR_USER)

    def next_step(self) -> bool:
        """Lanjut ke langkah berikutnya. Setelah langkah terakhir berarti demo selesai."""
        if self._state not in STEPPING_STATES:
            return False
        if self._number >= self._provider.total:
            return self._move_to(State.COMPLETED)
        return self._go_to(self._number + 1)

    def previous_step(self) -> bool:
        if self._state is State.COMPLETED:
            return self._go_to(self._number)
        if self._state not in STEPPING_STATES or self._number <= 1:
            return False
        return self._go_to(self._number - 1)

    def restart(self) -> bool:
        """Mulai lagi dari langkah 1 dengan izin yang sama."""
        if self._state not in SESSION_STATES:
            return False
        return self._go_to(1)

    def stop(self) -> bool:
        if self._state in (State.IDLE, State.STOPPED):
            return False
        if self.is_active:
            completed = self._state is State.COMPLETED
            self._summary = Summary(self._number, self._provider.total, completed)
        self._target = None
        self._goal = ""
        return self._move_to(State.STOPPED)

    def _go_to(self, number: int) -> bool:
        self._number = number
        logger.info("Panduan: langkah %d dari %d", number, self._provider.total)
        if self._state is State.WAITING_FOR_USER:
            self.step_changed.emit(self.step)
            return True
        return self._move_to(State.WAITING_FOR_USER)

    def _move_to(self, state: State) -> bool:
        # Hanya nama state. Judul jendela, tujuan, dan isi percakapan tidak masuk log (NFR-02).
        logger.info("Panduan: %s -> %s", self._state, state)
        self._state = state
        self.state_changed.emit(state)
        return True
