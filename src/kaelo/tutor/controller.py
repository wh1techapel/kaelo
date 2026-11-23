"""State machine sesi panduan (PRD §6.3). Tanpa window, capture, atau jaringan.

Controller hanya memutuskan kapan langkah baru dibutuhkan (`analysis_requested`).
Coordinator yang mengambil gambar dan menjalankan provider, lalu mengembalikan hasilnya
lewat `receive` atau `fail`. Dengan begitu mock dan Gemini memakai jalur yang sama.

Aturan kritis PRD §6.3:
- Tidak ada ANALYZING tanpa izin sesi.
- Satu permintaan aktif. Hasil hanya diterima saat ANALYZING.
- Batas permintaan per sesi. Setelah tercapai, pengguna yang memutuskan lanjut.
"""

import logging
from dataclasses import dataclass
from enum import StrEnum

from PySide6.QtCore import QObject, Signal

from kaelo.ai.guidance import GuidanceResult, Status, Target
from kaelo.ai.mock_provider import MockProvider
from kaelo.ai.provider import AIError, AIProvider, ErrorKind, Feedback
from kaelo.config import DEFAULT_MAX_REQUESTS
from kaelo.screen.windows import TargetWindow

logger = logging.getLogger("kaelo")

HISTORY_LENGTH = 5
# CP8: instruksi yang sama sebanyak ini berturut-turut berarti pengguna kemungkinan tertahan.
STUCK_REPEATS = 3
# CP7: berapa kali Kaelo boleh meminta langkah sendiri karena tampilan berubah, untuk satu
# instruksi yang sama. Sesudahnya menunggu Sudah kuklik atau Periksa lagi (pilihan pemilik).
AUTO_PER_STEP = 1


class State(StrEnum):
    IDLE = "idle"
    CONSENT_REQUIRED = "consent_required"
    ANALYZING = "analyzing"
    WAITING_FOR_USER = "waiting_for_user"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"
    STOPPED = "stopped"


# State dengan izin yang masih berlaku. Izin hangus hanya saat STOPPED.
SESSION_STATES = (
    State.ANALYZING,
    State.WAITING_FOR_USER,
    State.PAUSED,
    State.COMPLETED,
    State.ERROR,
)
STEPPING_STATES = (State.WAITING_FOR_USER, State.PAUSED)


@dataclass(frozen=True)
class Step:
    number: int
    total: int | None  # None: AI tidak tahu berapa langkah lagi
    guidance: GuidanceResult

    @property
    def instruction(self) -> str:
        return self.guidance.instruction

    @property
    def detail(self) -> str:
        return self.guidance.why


class Outcome(StrEnum):
    """Hasil akhir panduan (PRD CP8): Berhasil, Perlu konfirmasi, Tertahan."""

    DONE = "done"  # AI melihat buktinya
    CONFIRMED = "confirmed"  # pengguna yang memastikan berhasil
    BLOCKED = "blocked"  # tidak bisa lanjut di jendela ini
    STOPPED = "stopped"  # diakhiri sebelum selesai


@dataclass(frozen=True)
class Summary:
    """Sampai mana sesi terakhir berjalan, untuk pesan ringkasan di percakapan."""

    reached: int
    total: int | None
    completed: bool
    outcome: Outcome = Outcome.STOPPED
    reason: str = ""  # bukti (DONE) atau alasan (BLOCKED)


class GuidanceController(QObject):
    """Satu-satunya pemilik state panduan.

    Setiap aksi mengembalikan False jika tidak sah dari state sekarang. Panduan hanya
    bisa berjalan setelah `grant_consent`, dan izin itu hangus saat sesi berhenti.
    """

    state_changed = Signal(object)  # State
    step_changed = Signal()  # langkah yang sama, tapi yang ditunjuk berubah (Tanya Kaelo)
    analysis_requested = Signal()  # baca `pending` untuk detailnya

    def __init__(
        self,
        provider: AIProvider | None = None,
        max_requests: int = DEFAULT_MAX_REQUESTS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.provider: AIProvider = provider or MockProvider()
        self._max_requests = max_requests
        self._state = State.IDLE
        self._target: TargetWindow | None = None
        self._goal = ""
        self._number = 0
        self._guidance: GuidanceResult | None = None
        self._history: list[str] = []
        self._pending: tuple[Feedback, int] = (Feedback.START, 1)
        self._used = 0
        self._allowed = max_requests
        self._auto_used = 0
        self._auto_instruction = ""
        self._repeats = 0
        self._confirmed = False
        self._error: AIError | None = None
        self._completion: GuidanceResult | None = None
        self._summary: Summary | None = None

    # Keadaan

    @property
    def state(self) -> State:
        return self._state

    @property
    def is_active(self) -> bool:
        return self._state in SESSION_STATES

    @property
    def is_demo(self) -> bool:
        return self.provider.is_demo

    @property
    def target(self) -> TargetWindow | None:
        """Jendela yang diizinkan untuk sesi ini. None berarti tidak ada izin."""
        return self._target

    @property
    def goal(self) -> str:
        return self._goal

    @property
    def step(self) -> Step | None:
        if not self.is_active or self._guidance is None:
            return None
        return Step(self._number, self._total(), self._guidance)

    @property
    def pending(self) -> tuple[Feedback, int]:
        """Alasan dan nomor langkah yang sedang atau akan diminta."""
        return self._pending

    @property
    def history(self) -> tuple[str, ...]:
        return tuple(self._history)

    @property
    def error(self) -> AIError | None:
        return self._error if self._state is State.ERROR else None

    @property
    def completion(self) -> GuidanceResult | None:
        """Jawaban yang menyatakan tujuan tercapai, beserta buktinya."""
        return self._completion if self._state is State.COMPLETED else None

    @property
    def needs_confirmation(self) -> bool:
        """CP8: AI belum yakin tujuan tercapai. Pengguna menjawab Ya atau Belum."""
        step = self.step
        return (
            step is not None
            and not self.provider.is_demo
            and self._state in STEPPING_STATES
            and step.guidance.status is Status.VERIFY
        )

    @property
    def is_blocked(self) -> bool:
        step = self.step
        return step is not None and step.guidance.status is Status.BLOCKED

    @property
    def stuck(self) -> bool:
        """Instruksi yang sama sudah diberikan beberapa kali berturut-turut."""
        return self._repeats >= STUCK_REPEATS

    @property
    def confirmed_by_user(self) -> bool:
        return self._confirmed and self._state is State.COMPLETED

    @property
    def auto_available(self) -> bool:
        """Masih boleh lanjut sendiri untuk instruksi ini. Demo tidak pernah lanjut sendiri."""
        return not self.provider.is_demo and self._auto_used < AUTO_PER_STEP

    @property
    def requests_used(self) -> int:
        return self._used

    @property
    def requests_allowed(self) -> int:
        return self._allowed

    @property
    def summary(self) -> Summary | None:
        """Ringkasan sesi yang baru berhenti. None jika sesi berhenti sebelum ada langkah."""
        return self._summary

    # Aksi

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
        self._number = 0
        self._guidance = None
        self._history.clear()
        self._used = 0
        self._auto_used = 0
        self._auto_instruction = ""
        self._repeats = 0
        self._confirmed = False
        self._allowed = self._max_requests
        return self._ask(Feedback.START, 1)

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
        """Pengguna bilang sudah klik. AI melihat lagi dan memberi langkah berikutnya."""
        if self._state not in STEPPING_STATES:
            return False
        return self._ask(Feedback.CLICKED, self._number + 1)

    def auto_next(self) -> bool:
        """Tampilan berubah setelah pengguna memakai mouse atau keyboard (CP7)."""
        if self._state is not State.WAITING_FOR_USER or not self.auto_available:
            return False
        self._auto_used += 1
        return self._ask(Feedback.CHANGED, self._number + 1)

    def confirm_done(self) -> bool:
        """CP8: pengguna memastikan tujuannya tercapai. Ditandai dikonfirmasi pengguna."""
        if not self.needs_confirmation:
            return False
        self._confirmed = True
        self._completion = self._guidance
        return self._move_to(State.COMPLETED)

    def not_done(self) -> bool:
        """CP8: pengguna bilang belum berhasil. AI mencari langkah perbaikan."""
        if not self.needs_confirmation:
            return False
        return self._ask(Feedback.NOT_DONE, self._number + 1)

    def not_found(self) -> bool:
        """CP8: pengguna tidak menemukan elemen yang ditunjuk. AI mencari cara lain."""
        if self._state not in STEPPING_STATES or self.provider.is_demo:
            return False
        return self._ask(Feedback.NOT_FOUND, max(1, self._number))

    def use_request(self) -> bool:
        """Tanya Kaelo memakai jatah permintaan yang sama. False bila batas sudah tercapai."""
        if not self.is_active or self.provider.is_demo:
            return False
        if self._used >= self._allowed:
            return False
        self._used += 1
        return True

    def point_to(self, target: Target) -> bool:
        """Tanya Kaelo menunjuk elemen lain: lingkaran langkah ini pindah ke sana."""
        if self._state not in STEPPING_STATES or self._guidance is None:
            return False
        self._guidance = self._guidance.model_copy(update={"target": target})
        self.step_changed.emit()
        return True

    def recheck(self) -> bool:
        """Lihat lagi langkah yang sama, misalnya karena kotaknya meleset."""
        if self._state not in (*STEPPING_STATES, State.COMPLETED):
            return False
        return self._ask(Feedback.RECHECK, max(1, self._number))

    def previous_step(self) -> bool:
        """Hanya mock: AI tidak bisa memutar balik keadaan aplikasi."""
        if not self.provider.supports_back:
            return False
        if self._state is State.COMPLETED:
            return self._ask(Feedback.BACK, self._number)
        if self._state not in STEPPING_STATES or self._number <= 1:
            return False
        return self._ask(Feedback.BACK, self._number - 1)

    def restart(self) -> bool:
        """Mulai lagi dari langkah 1 dengan izin yang sama."""
        if self._state not in (*STEPPING_STATES, State.COMPLETED):
            return False
        self._history.clear()
        return self._ask(Feedback.START, 1)

    def retry(self) -> bool:
        """Dari ERROR: coba lagi permintaan yang gagal. Batas tercapai berarti izin lanjut."""
        if self._state is not State.ERROR:
            return False
        if self._error is not None and self._error.kind is ErrorKind.LIMIT:
            self._allowed += self._max_requests
        feedback, number = self._pending
        return self._ask(feedback, number)

    def receive(self, result: GuidanceResult) -> bool:
        if self._state is not State.ANALYZING:
            return False
        feedback, number = self._pending
        if result.status is Status.COMPLETE:
            self._completion = result
            self._guidance = result if self._guidance is None else self._guidance
            return self._move_to(State.COMPLETED)
        self._number = number
        self._guidance = result
        instruction = " ".join(result.instruction.casefold().split())
        self._repeats = self._repeats + 1 if instruction == self._auto_instruction else 1
        if instruction != self._auto_instruction:
            # Instruksi baru: jatah lanjut sendiri dipulihkan. Instruksi yang sama diulang
            # (misalnya karena yang terlihat hanya hover) tidak memulihkannya.
            self._auto_instruction = instruction
            self._auto_used = 0
        if feedback is not Feedback.RECHECK or not self._history:
            self._history.append(result.instruction)
            del self._history[:-HISTORY_LENGTH]
        return self._move_to(State.WAITING_FOR_USER)

    def fail(self, error: AIError) -> bool:
        if self._state is not State.ANALYZING:
            return False
        self._error = error
        return self._move_to(State.ERROR)

    def stop(self) -> bool:
        if self._state in (State.IDLE, State.STOPPED):
            return False
        if self.is_active and self._guidance is not None:
            completed = self._state is State.COMPLETED
            self._summary = Summary(
                self._number, self._total(), completed, *self._outcome(completed)
            )
        self._target = None
        self._goal = ""
        self._guidance = None
        self._error = None
        return self._move_to(State.STOPPED)

    # Internal

    def _ask(self, feedback: Feedback, number: int) -> bool:
        self._pending = (feedback, number)
        self._confirmed = False
        if not self.provider.is_demo:
            if self._used >= self._allowed:
                self._error = AIError(ErrorKind.LIMIT)
                return self._move_to(State.ERROR)
            self._used += 1
        logger.info("Panduan: minta langkah %d (%s)", number, feedback)
        self._move_to(State.ANALYZING)
        self.analysis_requested.emit()
        return True

    def _outcome(self, completed: bool) -> tuple[Outcome, str]:
        if completed and self._confirmed:
            return Outcome.CONFIRMED, ""
        if completed:
            evidence = self._completion.verification if self._completion else ""
            return Outcome.DONE, evidence
        if self._guidance is not None and self._guidance.status is Status.BLOCKED:
            return Outcome.BLOCKED, self._guidance.instruction
        return Outcome.STOPPED, ""

    def _total(self) -> int | None:
        total = getattr(self.provider, "total", None)
        return total if self.provider.is_demo else None

    def _move_to(self, state: State) -> bool:
        # Hanya nama state. Judul jendela, tujuan, dan isi percakapan tidak masuk log (NFR-02).
        logger.info("Panduan: %s -> %s", self._state, state)
        self._state = state
        self.state_changed.emit(state)
        return True
