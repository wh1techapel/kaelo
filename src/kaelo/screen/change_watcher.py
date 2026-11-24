"""Mengawasi tampilan jendela target selama Kaelo menunggu klik (CP7, PRD §9).

Sekitar sekali per detik, hanya saat sumbernya memberi `SampleRequest` (pengguna sedang di
aplikasi target, jendelanya terlihat). Gambar diambil di thread latar, diperkecil, dan
dibandingkan oleh `ChangeDetector`. Tidak ada gambar yang dikirim ke AI dari sini: modul ini
hanya memberi tahu bahwa tampilannya berubah karena pengguna.

Jendela Kaelo tidak dikecualikan dari gambar (tidak ada kedipan). Letaknya ditutup lewat
`masks`, jadi animasi Kaelo sendiri tidak terbaca sebagai perubahan.
"""

import logging
import random
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from PySide6.QtCore import QObject, QRect, QTimer, Signal
from PySide6.QtGui import QImage

from kaelo.screen.capture import Grabber, MssGrabber
from kaelo.screen.change_detector import ChangeDetector, Verdict, changed_cells, make_frame
from kaelo.screen.windows import WindowSystem

logger = logging.getLogger("kaelo")

# Gambar awal sebelum pengguna sempat klik, tapi setelah lingkaran pertama selesai tergambar
# (jendela overlay baru butuh waktu untuk tampil pertama kali).
FIRST_SAMPLE_MS = 700
INTERVAL_MS = 1000  # PRD §9.2: sekitar sekali per detik, hanya selama menunggu
# Jeda diacak sedikit. Animasi yang periodenya pas dengan 1 detik (misalnya berkedip tiap
# 500 ms) akan selalu terambil di fase yang sama dan baru terlihat berubah sesekali, persis
# seperti hasil klik. Dengan jeda acak, ia cepat dikenali sebagai sel hidup.
JITTER_MS = 250
# Perubahan dianggap hasil pengguna bila mulai tampak paling lama sekian setelah input.
RECENT_INPUT_MS = 3000
# Tiap sampel dua gambar berjarak ini. Bagian yang berubah di antaranya sedang beranimasi.
PAIR_GAP_S = 0.2
# Setelah perubahan terlihat, sampel berikutnya lebih cepat supaya konfirmasi tidak lama.
# Diacak juga: jeda tetap 500 ms persis sefase dengan kedipan 500 ms (kursor teks, video).
CONFIRM_MS = 550
CONFIRM_JITTER_MS = 200


@dataclass(frozen=True)
class SampleRequest:
    rect: QRect  # jendela target, piksel fisik layar
    masks: tuple[QRect, ...] = ()  # jendela Kaelo, relatif ke `rect`
    focus: QRect | None = None  # kotak target langkah, relatif ke `rect`
    window: int = 0  # jendela target, untuk grabber per jendela (macOS)


class ChangeWatcher(QObject):
    changed = Signal()  # tampilan berubah stabil setelah ada input pengguna
    _sampled = Signal(int, str)  # generasi, Verdict. Dari thread latar ke thread GUI

    def __init__(
        self,
        windows: WindowSystem,
        grabber: Grabber | None = None,
        parent: QObject | None = None,
        *,
        threaded: bool = True,
        pair_gap_s: float = PAIR_GAP_S,
    ) -> None:
        super().__init__(parent)
        self._windows = windows
        self._grabber = grabber or MssGrabber()
        self._threaded = threaded
        self._pair_gap_s = pair_gap_s
        self._source: Callable[[], SampleRequest | None] | None = None
        self._detector = ChangeDetector()
        self._generation = 0
        self._busy = False
        self._armed_at = 0.0
        self.last_verdict = ""
        self.last_cells: list[int] = []
        self.samples = 0
        self.trace: deque[str] = deque(maxlen=20)
        # Hanya alat uji: menerima gambar sampel untuk diputar ulang. Aplikasi tidak memakainya.
        self.dump: Callable[[QImage, QImage, SampleRequest, bool], None] | None = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._sampled.connect(self._on_sampled)

    @property
    def armed(self) -> bool:
        return self._source is not None

    def arm(self, source: Callable[[], SampleRequest | None]) -> None:
        """Mulai mengawasi langkah baru dari awal. Sampel lama diabaikan."""
        self._generation += 1
        self._detector = ChangeDetector()  # objek baru: thread lama tidak bisa mengubahnya
        self._source = source
        self._armed_at = time.monotonic()
        self._busy = False
        self.samples = 0
        self.trace.clear()
        self.last_verdict = ""
        self._timer.start(FIRST_SAMPLE_MS)

    def disarm(self) -> None:
        self._generation += 1
        self._source = None
        self._busy = False
        self._timer.stop()

    def _tick(self) -> None:
        if self.last_verdict != Verdict.SETTLING:
            self._timer.setInterval(INTERVAL_MS + random.randint(-JITTER_MS, JITTER_MS))
        if self._source is None or self._busy:
            return
        request = self._source()
        if request is None or request.rect.isEmpty():
            return  # pengguna di aplikasi lain atau jendela tidak bisa dilihat
        self._busy = True
        job = partial(self._sample, self._generation, self._detector, request, self._armed_at)
        if self._threaded:
            threading.Thread(target=job, name="kaelo-change", daemon=True).start()
        else:
            job()

    def _sample(
        self, generation: int, detector: ChangeDetector, request: SampleRequest, armed_at: float
    ) -> None:
        try:
            masks = list(request.masks)
            first = self._grabber.grab(request.rect, request.window)
            if self._pair_gap_s > 0:
                time.sleep(self._pair_gap_s)  # thread latar: UI tidak ikut menunggu
            second = self._grabber.grab(request.rect, request.window)
            if first.isNull() or second.isNull():
                raise OSError("gambar kosong")
            # Sesudah gambar kedua: klik yang jatuh di antara dua gambar ikut terhitung.
            # Input harus sesudah langkah tampil, dan baru saja.
            armed_ms = (time.monotonic() - armed_at) * 1000
            recent_input = self._windows.idle_ms() < min(armed_ms, RECENT_INPUT_MS)
            if self.dump is not None:
                self.dump(first, second, request, recent_input)
            early = make_frame(first, masks, request.focus)
            frame = make_frame(second, masks, request.focus)
            flicker = changed_cells(early, frame) if early.size == frame.size else set()
            verdict = detector.feed(frame, recent_input, flicker)
            note = f"{verdict}:{len(detector.last_change)}c:{'input' if recent_input else '-'}"
            note += f":f{len(flicker)}:l{len(detector.lively)}"
        except Exception as error:  # jendela tertutup di tengah jalan, layar terkunci, dsb.
            logger.info("Sampel perubahan gagal: %s", type(error).__name__)
            verdict = Verdict.QUIET
            note = f"gagal:{type(error).__name__}"
        self.trace.append(note)  # hanya angka, untuk alat uji. Tanpa isi gambar.
        self._sampled.emit(generation, str(verdict))

    def _on_sampled(self, generation: int, verdict: str) -> None:
        if generation != self._generation:
            return
        self._busy = False
        self.samples += 1
        self.last_verdict = verdict
        self.last_cells = sorted(self._detector.last_change)
        if verdict == Verdict.SETTLING and self.armed:
            jitter = random.randint(-CONFIRM_JITTER_MS, CONFIRM_JITTER_MS)
            self._timer.setInterval(CONFIRM_MS + jitter)
        if verdict == Verdict.CHANGED:
            # Hanya status, bukan isi gambar (NFR-02).
            logger.info("Perubahan tampilan terdeteksi setelah %d sampel", self.samples)
            self.disarm()
            self.changed.emit()
