"""Menjalankan provider tanpa membekukan UI (PRD §5: GUI tidak boleh diblokir network).

Satu permintaan pada satu waktu. Setiap permintaan membawa nomor generasi. Jawaban dari
generasi lama (misalnya setelah Akhiri) dibuang, sehingga tidak pernah tampil seolah baru.

Provider demo dijalankan langsung: tidak ada jaringan, jadi tidak ada yang perlu ditunggu.
Thread-nya daemon, jadi menutup Kaelo tidak menunggu permintaan yang menggantung.
"""

import logging
import threading
from functools import partial

from PySide6.QtCore import QObject, Signal

from kaelo.ai.guidance import GuidanceResult
from kaelo.ai.provider import (
    AIError,
    AIProvider,
    Answer,
    ErrorKind,
    GuidanceRequest,
    QuestionRequest,
)

logger = logging.getLogger("kaelo")


class GuidanceWorker(QObject):
    # Dipancarkan dari thread latar. Penerima di thread GUI menerimanya lewat antrean Qt.
    _done = Signal(int, object)  # generasi, GuidanceResult
    _broken = Signal(int, object)  # generasi, AIError
    _retry = Signal(int)  # generasi

    finished = Signal(object)  # GuidanceResult, hanya untuk generasi sekarang
    failed = Signal(object)  # AIError, hanya untuk generasi sekarang
    answered = Signal(object)  # Answer untuk Tanya Kaelo
    answer_failed = Signal(object)  # AIError untuk Tanya Kaelo
    busy_changed = Signal(bool)
    retrying = Signal()  # server sibuk, provider mencoba sekali lagi

    def __init__(self, provider: AIProvider, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.provider = provider
        self._generation = 0
        self._busy = False
        self._asking = False  # permintaan sekarang adalah pertanyaan, bukan langkah
        self._done.connect(self._on_done)
        self._broken.connect(self._on_broken)
        self._retry.connect(self._on_retry)

    @property
    def is_busy(self) -> bool:
        return self._busy

    @property
    def asking(self) -> bool:
        """Permintaan yang berjalan adalah Tanya Kaelo."""
        return self._busy and self._asking

    def request(self, request: GuidanceRequest) -> bool:
        """False jika masih ada permintaan berjalan (PRD §6.3: satu permintaan aktif)."""
        return self._start(request, asking=False)

    def ask(self, question: QuestionRequest) -> bool:
        """Tanya Kaelo. Berbagi jalur dengan langkah: tetap satu permintaan aktif."""
        if not hasattr(self.provider, "answer"):
            return False
        return self._start(question, asking=True)

    def _start(self, request: "GuidanceRequest | QuestionRequest", *, asking: bool) -> bool:
        if self._busy:
            return False
        self._asking = asking
        self._generation += 1
        generation = self._generation
        self._set_busy(True)
        if self.provider.is_demo:
            self._run(generation, request)
        else:
            thread = threading.Thread(
                target=self._run, args=(generation, request), name="kaelo-ai", daemon=True
            )
            thread.start()
        return True

    def cancel(self) -> None:
        """Jawaban yang sedang dalam perjalanan akan diabaikan."""
        self._generation += 1
        self._set_busy(False)

    def _run(self, generation: int, request: "GuidanceRequest | QuestionRequest") -> None:
        if hasattr(self.provider, "on_retry"):
            self.provider.on_retry = partial(self._retry.emit, generation)
        try:
            if isinstance(request, QuestionRequest):
                result = self.provider.answer(request)  # type: ignore[attr-defined]
            else:
                result = self.provider.analyze(request)
        except AIError as error:
            self._broken.emit(generation, error)
        except Exception as error:  # jangan sampai thread mati diam-diam
            logger.exception("Provider gagal tanpa jenis: %s", type(error).__name__)
            self._broken.emit(generation, AIError(ErrorKind.SERVER))
        else:
            self._done.emit(generation, result)

    def _on_done(self, generation: int, result: GuidanceResult) -> None:
        if generation != self._generation:
            logger.info("Jawaban AI lama diabaikan")
            return
        self._set_busy(False)
        if isinstance(result, Answer):
            self.answered.emit(result)
        else:
            self.finished.emit(result)

    def _on_broken(self, generation: int, error: AIError) -> None:
        if generation != self._generation:
            return
        self._set_busy(False)
        (self.answer_failed if self._asking else self.failed).emit(error)

    def _on_retry(self, generation: int) -> None:
        if generation == self._generation:
            self.retrying.emit()

    def _set_busy(self, busy: bool) -> None:
        if busy != self._busy:
            self._busy = busy
            self.busy_changed.emit(busy)
