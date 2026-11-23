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
from kaelo.ai.provider import AIError, AIProvider, ErrorKind, GuidanceRequest

logger = logging.getLogger("kaelo")


class GuidanceWorker(QObject):
    # Dipancarkan dari thread latar. Penerima di thread GUI menerimanya lewat antrean Qt.
    _done = Signal(int, object)  # generasi, GuidanceResult
    _broken = Signal(int, object)  # generasi, AIError
    _retry = Signal(int)  # generasi

    finished = Signal(object)  # GuidanceResult, hanya untuk generasi sekarang
    failed = Signal(object)  # AIError, hanya untuk generasi sekarang
    busy_changed = Signal(bool)
    retrying = Signal()  # server sibuk, provider mencoba sekali lagi

    def __init__(self, provider: AIProvider, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.provider = provider
        self._generation = 0
        self._busy = False
        self._done.connect(self._on_done)
        self._broken.connect(self._on_broken)
        self._retry.connect(self._on_retry)

    @property
    def is_busy(self) -> bool:
        return self._busy

    def request(self, request: GuidanceRequest) -> bool:
        """False jika masih ada permintaan berjalan (PRD §6.3: satu permintaan aktif)."""
        if self._busy:
            return False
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

    def _run(self, generation: int, request: GuidanceRequest) -> None:
        if hasattr(self.provider, "on_retry"):
            self.provider.on_retry = partial(self._retry.emit, generation)
        try:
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
        self.finished.emit(result)

    def _on_broken(self, generation: int, error: AIError) -> None:
        if generation != self._generation:
            return
        self._set_busy(False)
        self.failed.emit(error)

    def _on_retry(self, generation: int) -> None:
        if generation == self._generation:
            self.retrying.emit()

    def _set_busy(self, busy: bool) -> None:
        if busy != self._busy:
            self._busy = busy
            self.busy_changed.emit(busy)
