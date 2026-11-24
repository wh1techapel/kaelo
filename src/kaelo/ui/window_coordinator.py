"""Penghubung controller, main window, compact window, overlay, dan provider AI.

Aturan lifecycle (docs/CP2-R.md):

- Tepat satu dari main dan compact terlihat. Tujuan ditampilkan dulu, baru asal di-hide.
- Highlight hanya ada saat WAITING_FOR_USER, yang selalu berarti compact. Letaknya di
  dalam jendela pilihan pengguna, dari kotak langkah.
- X pada compact berarti Akhiri panduan. X pada main berarti keluar.
- Qt tidak keluar sendiri. Hanya `shutdown` yang mengakhiri aplikasi.
- Gambar jendela hanya diambil selama sesi berizin: atas permintaan (contoh layar) dan
  setiap kali langkah diminta dari AI. Highlight sudah hilang saat gambar diambil.
- Gemini berjalan di thread latar (ai/worker.py). Jawaban setelah Akhiri dibuang.
- CP6: sebelum melihat, Kaelo membawa jendela target ke depan. Selama sesi, TargetWatcher
  memantau jendela itu: highlight ikut bergeser, dan saat pengguna pindah ke aplikasi lain
  highlight disembunyikan dan compact mengecil menjadi bola Kaelo.
- CP7: selama menunggu klik, ChangeWatcher memotret kecil jendela target sekali per detik
  (hanya di memori). Bila tampilan berubah stabil setelah ada input, Kaelo meminta langkah
  berikutnya sendiri, paling banyak sekali per instruksi. Sudah kuklik tetap jadi cadangan.
- Tanya Kaelo: pertanyaan di compact dijawab Gemini dari gambar jendela yang sama. Bila
  jawabannya menunjuk elemen, lingkaran langkah ini pindah ke sana. Memakai jatah yang sama.
- CP8: langkah `verify` meminta Ya atau Belum, Tidak ketemu meminta cara lain, langkah yang
  terus berulang diberi saran, dan ringkasan akhir menyebut hasilnya (berhasil, dipastikan
  pengguna, tertahan, berhenti).
- R.4 (mode otomatis): tujuan yang diketik di chat langsung memulai panduan. Aplikasinya
  ditebak dari tujuan (tutor/app_match.py). Izin cukup sekali bila `consent_store` mengingat,
  lalu dialog hanya muncul untuk memilih aplikasi saat Kaelo tidak yakin.
"""

from functools import partial

from collections.abc import Callable

from PySide6.QtCore import QObject, QRect, Qt, QTimer
from PySide6.QtWidgets import QApplication

from kaelo.ai.gemini_provider import encode_for_ai
from kaelo.ai.guidance import Status
from kaelo.ai.provider import (
    AIError,
    Answer,
    ErrorKind,
    Feedback,
    GuidanceRequest,
    QuestionRequest,
)
from kaelo.tutor.session import Role
from kaelo.ai.worker import GuidanceWorker
from kaelo.screen.apps import app_display_name, is_private_app, looks_sensitive
from kaelo.screen.capture import CaptureFailure, CaptureService
from kaelo.screen.change_watcher import ChangeWatcher, SampleRequest
from kaelo.screen.coordinates import bbox_to_physical, physical_to_logical
from kaelo.screen.watcher import Presence, TargetWatcher
from kaelo.screen.windows import Problem, WindowState, WindowSystem
from kaelo.tutor.app_match import AppMatch, MatchKind, match_target
from kaelo.tutor.consent_store import ConsentStore, MemoryConsent, consent_scope
from kaelo.tutor.controller import GuidanceController, Outcome, State, Summary
from kaelo.tutor.session import Conversation
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.consent_dialog import ConsentDialog
from kaelo.ui.kaelo_bubble import KaeloBubble
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow

CAPTURE_PROBLEMS = {
    CaptureFailure.GONE: (
        "Jendela pilihanmu sudah ditutup. Akhiri panduan, buka lagi aplikasinya, lalu mulai lagi."
    ),
    CaptureFailure.MINIMIZED: "Jendela pilihanmu sedang diperkecil. Buka lagi, lalu coba lagi.",
    CaptureFailure.HIDDEN: "Jendela pilihanmu tidak terlihat, mungkin di desktop lain.",
    CaptureFailure.OFF_SCREEN: "Sebagian jendela di luar layar. Geser supaya terlihat utuh.",
    CaptureFailure.COVERED: (
        "Ada jendela lain di atasnya, jadi gambarnya tidak diambil. Klik jendela pilihanmu "
        "supaya di depan, lalu coba lagi."
    ),
    CaptureFailure.NO_SESSION: "Mulai panduan dulu untuk mengambil contoh layar.",
    CaptureFailure.CANNOT_EXCLUDE: (
        "Windows ini tidak bisa mengecualikan Kaelo dari gambar, jadi gambar tidak diambil."
    ),
    CaptureFailure.NO_PERMISSION: (
        "Mac ini belum mengizinkan Kaelo melihat layar. Buka Pengaturan Sistem > Privasi & "
        "Keamanan > Perekaman Layar (Screen Recording), nyalakan aplikasi tempat Kaelo "
        "dijalankan (biasanya Terminal), lalu tutup dan buka lagi Terminal dan Kaelo."
    ),
    CaptureFailure.FAILED: "Gambar gagal diambil. Coba lagi sebentar lagi.",
}

# Highlight boleh di atas jendela yang tertutup sebagian, tapi tidak tanpa posisi.
NO_HIGHLIGHT = {
    Problem.GONE: CAPTURE_PROBLEMS[CaptureFailure.GONE],
    Problem.MINIMIZED: "Jendela pilihanmu sedang diperkecil. Buka lagi, lalu klik Lanjutkan.",
    Problem.HIDDEN: "Jendela pilihanmu tidak terlihat. Tampilkan dulu, lalu klik Lanjutkan.",
}
HIGHLIGHT_FAILED = "Kotak tidak bisa ditampilkan di posisi ini. Geser jendelanya, lalu Lanjutkan."
# Jeda setelah jendela dibawa ke depan, supaya Windows selesai menggambarnya sebelum diambil.
ACTIVATE_SETTLE_MS = 250
NO_TARGET_NOTICE = "Kaelo tidak yakin letaknya, jadi tidak ada kotak. Ikuti petunjuk di atas."
# CP8
BLOCKED_NOTICE = "Kaelo tertahan di sini. Periksa lagi setelah kamu membereskannya, atau Akhiri."
VERIFY_NOTICE = "Kaelo belum bisa memastikan sendiri. Lihat jendelanya, lalu jawab."
STUCK_NOTICE = (
    "Sepertinya langkah ini belum berhasil. Tanya Kaelo di bawah, atau tekan Tidak ketemu."
)
# Tanya Kaelo
ANSWER_BUSY = "Tunggu sebentar, Kaelo sedang memikirkan langkahmu. Tanyakan lagi sesudahnya."
ANSWER_LIMIT = "Jatah permintaan AI sesi ini sudah habis, jadi pertanyaan ini belum bisa dijawab."
ANSWER_NO_SESSION = "Pertanyaan dijawab saat panduan berjalan. Tulis tujuanmu di jendela utama."
ANSWER_DROPPED = "Pertanyaanmu tidak dijawab karena Kaelo pindah ke langkah berikutnya."
POINTED_LABEL = "Ini: {label}"
# CP9: hanya peringatan (pilihan pemilik), panduan tetap berjalan.
# CP9: pemakaian hanya dihitung di memori, tidak disimpan ke file (pilihan pemilik).
# Perkiraan kasar paket berbayar flash-lite: gambar, teks, dan jawaban satu permintaan.
COST_PER_REQUEST_IDR = 25
USAGE_NONE = "Belum ada permintaan AI sejak Kaelo dibuka."
USAGE_FREE = (
    "{count} permintaan AI sejak Kaelo dibuka. Paket gratis: tanpa biaya, tapi Google "
    "membatasi jumlah per hari dan boleh memakai gambarnya untuk melatih AI."
)
USAGE_PAID = (
    "{count} permintaan AI sejak Kaelo dibuka, perkiraan sekitar Rp{cost}. "
    "Angka pasti ada di Google AI Studio."
)
SESSION_USAGE = " Memakai {count} permintaan AI."
SENSITIVE_NOTICE = (
    "Jendela ini tampaknya layar login, password, atau pembayaran. Gambarnya ikut terkirim "
    "ke Gemini saat Kaelo melihat. Tekan Jeda bila tidak mau."
)

# Tahap berpikir yang benar-benar terjadi (R.2). Kata bergilir di atasnya hanya hiasan.
STAGE_ACTIVATE = "Membawa {app} ke depan"
STAGE_LOOK = "Melihat jendela {app}"
STAGE_WAIT_AI = "Menunggu jawaban Gemini"
STAGE_DEMO = "Menyiapkan langkah contoh"
STAGE_RETRY = "Gemini sedang sibuk, mencoba sekali lagi"
STAGE_CHANGED = "Melihat perubahan di {app}"

# Mode otomatis (R.4): jawaban singkat di chat, supaya pengguna tahu apa yang terjadi.
AUTO_START = "Oke, aku lihat {app} dan tunjukkan langkah pertamanya."
AUTO_PRIVATE = (
    "Demi keamananmu, Kaelo tidak pernah melihat pengelola password atau layar keamanan "
    "Windows. Untuk bagian itu, ikuti panduan resmi aplikasinya."
)
AUTO_NOT_OPEN = "Buka {app} dulu. Begitu jendelanya muncul, aku langsung memandu."
AUTO_STILL_CLOSED = "{app} belum terbuka. Kirim tujuanmu lagi kalau sudah siap."
AUTO_NOTHING_OPEN = "Belum ada aplikasi yang terbuka. Buka aplikasinya, lalu kirim tujuanmu lagi."
CONSENT_PER_SESSION = "Diminta setiap kali panduan dimulai."
CONSENT_MISSING = "Belum diberikan. Kaelo bertanya sekali saat panduan pertama."
CONSENT_GIVEN = "Sudah diberikan. Kaelo tidak bertanya lagi sampai izin dicabut."
APP_WAIT_MS = 1000
APP_WAIT_TICKS = 90  # menunggu aplikasi dibuka paling lama 90 detik

AI_ERRORS = {
    ErrorKind.NO_KEY: "Key Gemini belum diisi. Isi GEMINI_API_KEY di file .env.",
    ErrorKind.BAD_KEY: "Key Gemini ditolak. Periksa GEMINI_API_KEY di file .env.",
    ErrorKind.QUOTA: "Kuota atau batas kecepatan Gemini habis. Tunggu sebentar, lalu coba lagi.",
    ErrorKind.MODEL: "Model Gemini tidak ditemukan. Periksa GEMINI_MODEL di file .env.",
    ErrorKind.NETWORK: "Tidak bisa terhubung ke Gemini. Periksa internet, lalu coba lagi.",
    ErrorKind.TIMEOUT: "Gemini tidak menjawab dalam 30 detik. Coba lagi.",
    # Paling sering 503 "high demand": sudah diulang sekali otomatis sebelum pesan ini.
    ErrorKind.SERVER: "Gemini sedang sibuk melayani banyak orang. Tunggu sebentar, lalu coba lagi.",
    ErrorKind.BLOCKED: "Gemini menolak membaca gambar ini. Coba dengan tampilan lain.",
    ErrorKind.INVALID: "Jawaban Gemini tidak bisa dipakai. Coba lagi.",
}


def error_text(error: AIError, allowed: int) -> str:
    if error.kind is ErrorKind.CAPTURE:
        return error.detail or CAPTURE_PROBLEMS[CaptureFailure.FAILED]
    if error.kind is ErrorKind.LIMIT:
        return (
            f"Batas {allowed} permintaan AI untuk sesi ini sudah tercapai. "
            "Lanjutkan hanya jika kamu setuju biayanya bertambah."
        )
    return AI_ERRORS[error.kind]


def highlight_label(number: int, total: int | None, label: str, demo: bool) -> str:
    # Pendek, supaya di layar 683 px tidak tertutup compact window.
    if demo:
        return f"DEMO {number}/{total}: perkiraan"
    return f"{number}. {label}"


def summary_text(summary: Summary, demo: bool) -> str:
    if not demo:
        if summary.outcome is Outcome.CONFIRMED:
            return (
                f"Panduan selesai setelah {summary.reached} langkah. "
                "Kamu yang memastikan hasilnya."
            )
        if summary.completed:
            seen = f" Kaelo melihat: {summary.reason}" if summary.reason else ""
            return f"Panduan berhasil setelah {summary.reached} langkah.{seen}"
        if summary.outcome is Outcome.BLOCKED:
            reason = f" {summary.reason}" if summary.reason else ""
            return f"Panduan tertahan di langkah {summary.reached}.{reason}"
        return f"Panduan berhenti di langkah {summary.reached}."
    if summary.completed:
        return (
            f"Demo panduan selesai, {summary.total} dari {summary.total} langkah. "
            "Kaelo belum memeriksa hasilnya karena AI belum tersambung."
        )
    return f"Demo panduan berhenti di langkah {summary.reached} dari {summary.total}."


class WindowCoordinator(QObject):
    """Menerjemahkan permintaan window ke controller, dan state controller ke window."""

    def __init__(
        self,
        main: MainWindow,
        compact: CompactWindow,
        overlay: OverlayWindow,
        controller: GuidanceController,
        *,
        windows: WindowSystem,
        capture: CaptureService,
        leave: Callable[[], None],
        consent_store: ConsentStore | None = None,
    ) -> None:
        super().__init__()
        self._main = main
        self._compact = compact
        self._overlay = overlay
        self._controller = controller
        self._windows = windows
        self._capture_service = capture
        self._leave = leave
        self._compact_prepared = False  # sudah ditempatkan untuk sesi ini
        self._logging_off = False
        self._left = False
        provider = controller.provider
        self._demo = provider.is_demo
        self.worker = GuidanceWorker(provider, self)
        self.watcher = TargetWatcher(windows, parent=self)
        self.changes = ChangeWatcher(windows, capture.grabber, parent=self)
        self._auto_advance = not self._demo
        self.bubble = KaeloBubble()
        self._collapsed = False
        self._capture_token = 0  # gambar yang ditunda; token lama berarti sudah basi
        # Tanpa store: izin per sesi seperti sebelum R.4 (test dan alat uji).
        self._consent = consent_store or MemoryConsent()
        ai_label = "" if self._demo else provider.label
        ai_paid = bool(getattr(provider, "paid", False))
        self._scope = consent_scope(ai_label, ai_paid)
        self._pending_match: AppMatch | None = None
        self._goal_conversation: Conversation | None = None
        self._waiting_goal = ""
        self._waiting_app = ""
        self._wait_ticks = 0
        self._wait_timer = QTimer(self)
        self._wait_timer.setInterval(APP_WAIT_MS)
        self._wait_timer.timeout.connect(self._check_waited_app)
        self.consent = ConsentDialog(
            main,
            self._find_targets,
            ai_label=ai_label,
            ai_paid=ai_paid,
            remember=self._consent.remembers,
        )
        compact.set_mode(ai=not self._demo, can_go_back=provider.supports_back)

        main.guide_requested.connect(self._guide)
        main.goal_submitted.connect(self._on_goal)
        main.consent_revoke_requested.connect(self._revoke_consent)
        main.auto_advance_toggled.connect(self.set_auto_advance)
        self.changes.changed.connect(self._on_screen_changed)
        main.end_guidance_requested.connect(controller.stop)
        main.close_requested.connect(self.shutdown)
        compact.pause_requested.connect(controller.pause)
        compact.resume_requested.connect(controller.resume)
        compact.expand_requested.connect(self._expand)
        compact.end_requested.connect(self._end_from_compact)
        compact.capture_requested.connect(self._capture)
        compact.next_requested.connect(self._next_or_confirm)
        compact.not_found_requested.connect(controller.not_found)
        compact.question_asked.connect(self._ask_question)
        compact.back_requested.connect(controller.previous_step)
        compact.restart_requested.connect(self._restart_or_recheck)
        compact.retry_requested.connect(controller.retry)
        self.consent.accepted.connect(self._on_consent_given)
        self.consent.rejected.connect(self._on_consent_refused)
        overlay.highlight_changed.connect(self._on_highlight_changed)
        controller.state_changed.connect(self._on_state_changed)
        controller.analysis_requested.connect(self._analyze)
        self.worker.finished.connect(controller.receive)
        self.worker.failed.connect(controller.fail)
        self.worker.retrying.connect(self._on_retrying)
        self.worker.answered.connect(self._on_answer)
        self.worker.answer_failed.connect(self._on_answer_failed)
        controller.step_changed.connect(self._on_pointed)
        self._question_conversation = None
        self._last_pointed = None
        self._sensitive_warned = False
        self._requests_before = 0  # permintaan dari sesi yang sudah berakhir
        self.watcher.changed.connect(self._on_watch)
        self.bubble.clicked.connect(self._return_to_guide)
        self._refresh_consent_status()

    def shutdown(self) -> None:
        """Bersihkan sesi lalu keluar. Aman dipanggil lebih dari sekali."""
        if self._left:
            return
        self._left = True
        self._wait_timer.stop()
        self.changes.disarm()
        self.worker.cancel()
        self.watcher.stop()
        self._controller.stop()
        self._overlay.clear_highlight()
        # hide, bukan close: close pada compact berarti kembali ke main.
        for window in (self.consent, self.bubble, self._compact, self._main):
            window.hide()
        self._leave()

    def prepare_for_logoff(self, *_: object) -> None:
        """Windows akan logoff dan menutup semua window. Jangan munculkan main lagi."""
        self._logging_off = True
        self._overlay.clear_highlight()

    def on_application_state(self, state: Qt.ApplicationState) -> None:
        if state is Qt.ApplicationState.ApplicationActive:
            self._logging_off = False  # pengguna kembali, berarti logoff dibatalkan

    # Permintaan dari window

    def _guide(self) -> None:
        if not self._controller.is_active:
            goal = self._main.session.latest_request()
            match = match_target(goal, self._find_targets())
            usable = match.kind in (MatchKind.FOUND, MatchKind.CHOOSE)
            self._pending_match = match if usable else None
            self._goal_conversation = None
            self._controller.request_guidance(goal)
        elif not self._controller.resume():
            self._show_compact()  # selesai, menunggu AI, atau error: kembali ke compact

    # Mode otomatis (R.4)

    def _find_targets(self) -> list:
        """Jendela yang boleh dipandu. Aplikasi privat tidak pernah ditawarkan (D-016)."""
        return [t for t in self._windows.find_targets() if not is_private_app(t.process_name)]

    def _on_goal(self, conversation: Conversation) -> None:
        """Pesan di chat adalah tujuan. Kaelo mencari aplikasinya dan langsung memandu."""
        self._stop_waiting()
        goal = self._main.session.latest_request()
        if self._controller.is_active:
            self._controller.stop()  # tujuan baru menggantikan panduan yang terjeda
        self._goal_conversation = conversation
        self._start_from_goal(goal)

    def _start_from_goal(self, goal: str) -> None:
        match = match_target(goal, self._windows.find_targets())
        if match.kind is MatchKind.PRIVATE:
            self._reply(AUTO_PRIVATE)
        elif match.kind is MatchKind.NOTHING_OPEN:
            self._reply(AUTO_NOTHING_OPEN)
        elif match.kind is MatchKind.NOT_OPEN:
            self._reply(AUTO_NOT_OPEN.format(app=match.app_name))
            self._wait_for_app(goal, match.app_name)
        else:
            self._pending_match = match
            self._controller.request_guidance(goal)

    def _reply(self, text: str) -> None:
        conversation = self._goal_conversation
        if conversation is not None:
            self._main.session.add_reply(conversation, text)

    def _wait_for_app(self, goal: str, app: str) -> None:
        self._waiting_goal, self._waiting_app, self._wait_ticks = goal, app, 0
        self._wait_timer.start()

    def _stop_waiting(self) -> None:
        self._wait_timer.stop()
        self._waiting_goal = self._waiting_app = ""

    def _check_waited_app(self) -> None:
        self._wait_ticks += 1
        if self._left or self._controller.is_active:
            self._stop_waiting()
            return
        match = match_target(self._waiting_goal, self._windows.find_targets())
        if match.kind in (MatchKind.FOUND, MatchKind.CHOOSE):
            goal = self._waiting_goal
            self._stop_waiting()
            self._pending_match = match
            self._controller.request_guidance(goal)
        elif self._wait_ticks >= APP_WAIT_TICKS:
            app = self._waiting_app
            self._stop_waiting()
            self._reply(AUTO_STILL_CLOSED.format(app=app))

    def _ask_or_start(self) -> None:
        """CONSENT_REQUIRED: langsung mulai bila izin tersimpan dan aplikasinya jelas."""
        match, self._pending_match = self._pending_match, None
        controller = self._controller
        granted = self._consent.granted(self._scope)
        if granted and match is not None and match.kind is MatchKind.FOUND:
            # Setelah handler state selesai, supaya transisi tidak bersarang.
            QTimer.singleShot(0, partial(self._start_automatically, match))
            return
        preselect = match.target if match is not None else None
        self.consent.ask(controller.goal, preselect=preselect, needs_consent=not granted)

    def _start_automatically(self, match: AppMatch) -> None:
        if self._left or self._controller.state is not State.CONSENT_REQUIRED:
            return
        self._reply(AUTO_START.format(app=match.app_name))
        if not self._controller.grant_consent(match.target):
            self._controller.decline_consent()

    def _revoke_consent(self) -> None:
        self._consent.revoke()
        self._refresh_consent_status()

    def _refresh_consent_status(self) -> None:
        if not self._consent.remembers:
            self._main.set_consent_status(CONSENT_PER_SESSION, False)
        elif self._consent.granted(self._scope):
            self._main.set_consent_status(CONSENT_GIVEN, True)
        else:
            self._main.set_consent_status(CONSENT_MISSING, False)

    def _on_consent_given(self) -> None:
        target = self.consent.selected_target()
        if self.consent.needs_consent and target is not None:
            self._consent.grant(self._scope)
            self._refresh_consent_status()
        if target is not None and self._goal_conversation is not None:
            self._reply(AUTO_START.format(app=app_display_name(target.process_name)))
        if not self._controller.grant_consent(target):
            self._controller.decline_consent()

    def _on_consent_refused(self) -> None:
        if self._controller.decline_consent():
            self._main.reveal()

    def _expand(self) -> None:
        # K5: main menutupi jendela pilihan, jadi highlight harus hilang dulu.
        self._controller.pause()
        self._show_main()

    def _end_from_compact(self) -> None:
        if self._left:
            return
        if self._logging_off:
            self.shutdown()
        elif not self._controller.stop():
            self._show_main()

    def _restart_or_recheck(self) -> None:
        if self._demo:
            self._controller.restart()
        elif self._controller.needs_confirmation:
            self._controller.not_done()  # tombol Belum
        else:
            self._controller.recheck()

    def _next_or_confirm(self) -> None:
        if self._controller.needs_confirmation:
            self._controller.confirm_done()  # tombol Ya, berhasil
        else:
            self._controller.next_step()

    # Tanya Kaelo

    def _ask_question(self, question: str) -> None:
        controller = self._controller
        self._question_conversation = self._main.session.current
        target = controller.target
        if target is None or not controller.is_active:
            self._answer(ANSWER_NO_SESSION)
            return
        if self.worker.is_busy or controller.state is State.ANALYZING:
            self._answer(ANSWER_BUSY)
            return
        result = self._capture_service.capture(target, self._kaelo_windows())
        if isinstance(result, CaptureFailure):
            self._answer(CAPTURE_PROBLEMS[result])
            return
        if not controller.use_request():
            self._answer(ANSWER_LIMIT)
            return
        self._compact.set_usage(controller.requests_used, controller.requests_allowed)
        self._refresh_usage()
        image, size = encode_for_ai(result.image)
        step = controller.step
        request = QuestionRequest(
            question=question,
            goal=controller.goal,
            app_name=target.process_name,
            instruction=step.instruction if step else "",
            recent=self._recent_exchanges(question),
            image=image,
            image_size=size,
        )
        if self.worker.ask(request):
            self._compact.set_answering(True)
        else:
            self._answer(ANSWER_BUSY)

    def _recent_exchanges(self, question: str) -> tuple[tuple[str, str], ...]:
        """Dua tanya-jawab terakhir di percakapan ini, supaya pertanyaan lanjutan dimengerti."""
        conversation = self._question_conversation
        if conversation is None:
            return ()
        pairs: list[tuple[str, str]] = []
        messages = conversation.messages
        for first, second in zip(messages, messages[1:]):
            if first.role is Role.USER and second.role is Role.KAELO and first.text != question:
                pairs.append((first.text, second.text))
        return tuple(pairs[-2:])

    def _answer(self, text: str) -> None:
        conversation = self._question_conversation
        if conversation is not None:
            self._main.session.add_reply(conversation, text)

    def _on_answer(self, answer: Answer) -> None:
        self._compact.set_answering(False)
        self._answer(answer.text)
        if answer.target is not None:
            self._last_pointed = answer.target
            self._controller.point_to(answer.target)

    def _on_answer_failed(self, error: AIError) -> None:
        self._compact.set_answering(False)
        self._answer(error_text(error, self._controller.requests_allowed))

    def _on_pointed(self) -> None:
        """Jawaban menunjuk elemen lain: lingkaran pindah, pengawas perubahan mulai lagi."""
        if self._controller.state is State.WAITING_FOR_USER:
            self._show_highlight()
            self.changes.disarm()
            self._refresh_change_watch()

    def _kaelo_windows(self) -> list[int]:
        # Jendela Kaelo yang terlihat, termasuk highlight. Yang tersembunyi tidak terekam.
        return [
            int(widget.winId())
            for widget in QApplication.topLevelWidgets()
            if widget.isVisible() and widget.testAttribute(Qt.WidgetAttribute.WA_WState_Created)
        ]

    def _capture(self) -> None:
        if not self._controller.is_active:
            return
        result = self._capture_service.capture(self._controller.target, self._kaelo_windows())
        if isinstance(result, CaptureFailure):
            self._compact.show_capture_problem(CAPTURE_PROBLEMS[result])
        else:
            self._compact.show_snapshot(result)

    def _analyze(self) -> None:
        """Bawa jendela target ke depan, ambil gambar bila perlu, lalu minta langkahnya."""
        controller = self._controller
        target = controller.target
        if target is None or self._left:
            return
        app = app_display_name(target.process_name)
        if not controller.provider.needs_image:
            stage = STAGE_DEMO
        elif controller.pending[0] is Feedback.CHANGED:
            stage = STAGE_CHANGED  # aplikasinya sudah di depan: pengguna baru saja memakainya
        else:
            stage = STAGE_ACTIVATE
        self._compact.set_thinking_stage(stage.format(app=app))
        self._windows.activate(target)
        self.watcher.watch(target)
        if controller.provider.needs_image:
            # Windows butuh sesaat untuk menggambar jendela yang baru dibawa ke depan.
            self._capture_token += 1
            QTimer.singleShot(ACTIVATE_SETTLE_MS, partial(self._capture_and_send, self._capture_token))
        else:
            self._send(b"", (0, 0))

    def _capture_and_send(self, token: int) -> None:
        controller = self._controller
        target = controller.target
        # Bisa saja sesi sudah diakhiri atau permintaannya sudah berganti selama menunggu.
        if (
            self._left
            or target is None
            or controller.state is not State.ANALYZING
            or token != self._capture_token
        ):
            return
        self._compact.set_thinking_stage(STAGE_LOOK.format(app=app_display_name(target.process_name)))
        result = self._capture_service.capture(target, self._kaelo_windows())
        if isinstance(result, CaptureFailure):
            controller.fail(AIError(ErrorKind.CAPTURE, CAPTURE_PROBLEMS[result]))
            return
        self._send(*encode_for_ai(result.image))

    def _send(self, image: bytes, size: tuple[int, int]) -> None:
        controller = self._controller
        target = controller.target
        if target is None:
            return
        feedback, number = controller.pending
        step = controller.step
        request = GuidanceRequest(
            goal=controller.goal,
            app_name=target.process_name,
            step_number=number,
            feedback=feedback,
            previous_instructions=controller.history,
            last_expected=step.guidance.expected_observation if step else "",
            image=image,
            image_size=size,
        )
        if not controller.provider.is_demo:
            self._compact.set_thinking_stage(STAGE_WAIT_AI)
        if self.worker.is_busy and self.worker.asking:
            # Langkah lebih penting daripada jawaban yang masih ditunggu.
            self.worker.cancel()
            self._compact.set_answering(False)
            self._answer(ANSWER_DROPPED)
        if not self.worker.request(request):
            controller.fail(AIError(ErrorKind.SERVER))

    # Lanjut sendiri setelah klik (CP7)

    def set_auto_advance(self, enabled: bool) -> None:
        self._auto_advance = enabled and not self._demo
        self._refresh_change_watch()

    def _refresh_change_watch(self) -> None:
        controller = self._controller
        watch = (
            self._auto_advance
            and not self._left
            and controller.state is State.WAITING_FOR_USER
            and controller.auto_available
            and controller.step is not None
            and not controller.needs_confirmation
            and not controller.is_blocked
        )
        if watch and not self.changes.armed:
            self.changes.arm(self._sample_request)
        elif not watch and self.changes.armed:
            self.changes.disarm()
        target = controller.target
        app = app_display_name(target.process_name) if target is not None else ""
        self._compact.set_auto_watch(app if watch else "")

    def _sample_request(self) -> SampleRequest | None:
        """Apa yang boleh dipotret sekarang. None: pengguna di aplikasi lain.

        Saat pengguna di jendela Kaelo pun tetap boleh, selama jendela target terlihat utuh:
        begitu langkah tampil, compact sering yang aktif, dan gambar awal harus diambil
        sebelum pengguna mengklik aplikasinya.
        """
        controller = self._controller
        if controller.target is None or self.watcher.presence not in (
            Presence.TARGET,
            Presence.KAELO,
        ):
            return None
        state = self.watcher.state
        if state.problem is not None or state.rect.isEmpty():
            return None
        rect = state.rect
        # Lingkaran tidak ditutup: ia diam selama menunggu, dan perubahan hasil klik sering
        # muncul tepat di sekitarnya ("Tersimpan" di bawah tombol Simpan). Compact dan bola
        # Kaelo ditutup karena bisa bergerak.
        masks = []
        for widget in (self._compact, self.bubble):
            if widget.isVisible():
                area = self._windows.window_rect(int(widget.winId())).intersected(rect)
                if not area.isEmpty():
                    masks.append(area.translated(-rect.topLeft()))
        focus = None
        step = controller.step
        if step is not None and step.guidance.target is not None:
            local = QRect(0, 0, rect.width(), rect.height())
            focus = bbox_to_physical(step.guidance.target.bbox, local)
        return SampleRequest(QRect(rect), tuple(masks), focus, controller.target.handle)

    def _on_screen_changed(self) -> None:
        if self._left or self._controller.state is not State.WAITING_FOR_USER:
            return
        self._controller.auto_next()

    def _on_retrying(self) -> None:
        if self._controller.state is State.ANALYZING:
            self._compact.set_thinking_stage(STAGE_RETRY)

    def _on_highlight_changed(self, active: bool) -> None:
        if active:
            # Keduanya topmost. Compact dinaikkan supaya tombolnya tidak pernah tertutup.
            self._compact.raise_()
        elif self._controller.state is State.WAITING_FOR_USER:
            # Hilang sendiri, misalnya karena resolusi atau monitor berubah.
            self._controller.pause()

    # State ke tampilan

    # Mengikuti jendela target

    def _return_to_guide(self) -> None:
        """Klik bola Kaelo: kembali ke jendela yang dipandu, compact tampil lagi."""
        target = self._controller.target
        if target is not None:
            self._windows.activate(target)
        self._expand_compact()
        self.watcher.check()

    def _on_watch(self) -> None:
        controller = self._controller
        if self._left or not controller.is_active or self._main.isVisible():
            return
        presence, state = self.watcher.presence, self.watcher.state
        if presence is Presence.UNKNOWN:
            return
        if state.problem is Problem.GONE:
            # Jendela ditutup: kembalikan compact supaya alasannya terbaca.
            self._expand_compact()
            if controller.pause():
                self._compact.show_notice(NO_HIGHLIGHT[Problem.GONE])
            return
        if presence is Presence.ELSEWHERE:
            self._overlay.set_suppressed(True)
            self._collapse_compact()
            return
        self._expand_compact()
        self._warn_if_sensitive()
        # Di Kaelo sendiri, highlight hanya tampil jika jendela target tidak tertutup.
        covered = presence is Presence.KAELO and state.problem is Problem.COVERED
        self._overlay.set_suppressed(covered)
        if controller.state is State.WAITING_FOR_USER and self._overlay.has_highlight:
            self._place_highlight(state)

    def _warn_if_sensitive(self) -> None:
        """Sekali setiap kali jendela target berubah menjadi layar yang tampak sensitif."""
        sensitive = not self._demo and looks_sensitive(self.watcher.title)
        if sensitive and not self._sensitive_warned:
            self._compact.show_notice(SENSITIVE_NOTICE)
        self._sensitive_warned = sensitive

    def _collapse_compact(self) -> None:
        if self._collapsed or not self._compact.isVisible():
            return
        self._collapsed = True
        frame = self._compact.frameGeometry()
        self._compact.hide()
        self.bubble.show_near(frame, self._compact.screen().availableGeometry())

    def _expand_compact(self) -> None:
        if not self._collapsed:
            return
        self._collapsed = False
        self.bubble.hide()
        self._compact.show_passive()

    def _on_state_changed(self, state: State) -> None:
        if state is not State.WAITING_FOR_USER:
            self._overlay.clear_highlight()
        if state is State.STOPPED:
            self.worker.cancel()  # jawaban yang terlambat tidak boleh tampil
            self._capture_token += 1  # gambar yang masih ditunda tidak jadi diambil
            self.watcher.stop()
            self._overlay.set_suppressed(False)
            self._collapsed = False
            self.bubble.hide()
        if self._left:
            return
        controller = self._controller
        self._main.set_guidance_active(controller.is_active)
        target = controller.target
        self._compact.set_watching(app_display_name(target.process_name) if target else "")
        self._compact.set_paused(state is State.PAUSED)
        self._compact.set_analyzing(state is State.ANALYZING)
        self.bubble.set_thinking(state is State.ANALYZING)
        # Saat berhenti, gambar dibuang dari memori bersama tombolnya.
        self._compact.set_capture_available(controller.target is not None)
        if not self._demo:
            self._compact.set_usage(controller.requests_used, controller.requests_allowed)

        if state is State.CONSENT_REQUIRED:
            self._ask_or_start()
        elif state in (State.ANALYZING, State.WAITING_FOR_USER):
            self._show_compact()
            if state is State.WAITING_FOR_USER:
                self._show_step()
        elif state is State.COMPLETED:
            self._show_compact()
            completion = controller.completion
            evidence = completion.verification if completion and not self._demo else ""
            self._compact.show_completed(
                verified=not self._demo,
                evidence=evidence,
                confirmed=controller.confirmed_by_user,
            )
        elif state is State.ERROR:
            self._show_compact()
            error = controller.error
            if error is not None:
                limit = error.kind is ErrorKind.LIMIT
                self._compact.show_error(error_text(error, controller.requests_allowed), limit)
        elif state is State.STOPPED:
            self._compact.set_answering(False)
            self._compact_prepared = False
            summary = controller.summary
            used = 0 if self._demo else controller.requests_used
            self._requests_before += used
            if summary is not None:
                usage = SESSION_USAGE.format(count=used) if used else ""
                self._main.session.add_note(summary_text(summary, self._demo) + usage)
            self._show_main()
        self._refresh_change_watch()
        self._refresh_usage()

    def usage_text(self) -> str:
        if self._demo:
            return "Mode demo: tidak ada permintaan AI dan tidak ada biaya."
        count = self._requests_before
        if self._controller.is_active:
            count += self._controller.requests_used
        if count == 0:
            return USAGE_NONE
        if getattr(self._controller.provider, "paid", False):
            return USAGE_PAID.format(count=count, cost=count * COST_PER_REQUEST_IDR)
        return USAGE_FREE.format(count=count)

    def _refresh_usage(self) -> None:
        self._main.settings.set_value("Pemakaian AI", self.usage_text())

    def _show_step(self) -> None:
        step = self._controller.step
        if step is None:
            return
        self._compact.set_step(step.number, step.total, step.instruction, step.detail)
        self._compact.set_verify(self._controller.needs_confirmation)
        self._show_highlight()
        if self._controller.needs_confirmation:
            self._compact.show_notice(VERIFY_NOTICE)
        elif self._controller.stuck:
            self._compact.show_notice(STUCK_NOTICE)

    def _show_compact(self) -> None:
        if self._collapsed:
            return  # pengguna sedang di aplikasi lain: bola Kaelo yang tampil
        if not self._compact_prepared:
            self._compact_prepared = True
            self._compact.show_at_right_edge(self._main.screen())
        elif not self._compact.isVisible():
            self._compact.show_again()  # posisi hasil drag dipertahankan
        self._main.hide()

    def _show_highlight(self) -> None:
        step, target = self._controller.step, self._controller.target
        if step is None or target is None:
            self._overlay.clear_highlight()
            return
        box = step.guidance.target
        if step.guidance.status is Status.BLOCKED:
            self._overlay.clear_highlight()
            self._compact.show_notice(BLOCKED_NOTICE)
            return
        if box is None or step.guidance.status is Status.UNCERTAIN:
            self._overlay.clear_highlight()
            if not self._controller.needs_confirmation:
                self._compact.show_notice(NO_TARGET_NOTICE)
            return
        state = self._windows.inspect(target)
        if state.problem in NO_HIGHLIGHT or state.rect.isEmpty():
            self._controller.pause()
            self._compact.show_notice(NO_HIGHLIGHT.get(state.problem, HIGHLIGHT_FAILED))
            return
        self._place_highlight(state)

    def _place_highlight(self, state: WindowState) -> None:
        """Kotak langkah di posisi jendela sekarang. Dipanggil lagi setiap jendela bergeser."""
        step = self._controller.step
        if step is None or step.guidance.target is None or state.rect.isEmpty():
            return
        box = step.guidance.target
        physical = bbox_to_physical(box.bbox, state.rect)
        rect = physical_to_logical(physical, state.screen_origin, state.scale)
        label = highlight_label(step.number, step.total, box.label, self._demo)
        if box.label and step.guidance.target is not None and self._pointed(box):
            label = POINTED_LABEL.format(label=box.label)
        if not self._overlay.show_highlight(rect, label):
            self._controller.pause()
            self._compact.show_notice(HIGHLIGHT_FAILED)

    def _pointed(self, box: object) -> bool:
        """Lingkaran sekarang hasil Tanya Kaelo, bukan kotak langkah asli."""
        return self._last_pointed is box

    def _show_main(self) -> None:
        self._main.reveal()
        self._compact.hide()
