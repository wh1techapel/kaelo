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
"""

from functools import partial

from collections.abc import Callable

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication

from kaelo.ai.gemini_provider import encode_for_ai
from kaelo.ai.guidance import Status
from kaelo.ai.provider import AIError, ErrorKind, GuidanceRequest
from kaelo.ai.worker import GuidanceWorker
from kaelo.screen.capture import CaptureFailure, CaptureService
from kaelo.screen.coordinates import bbox_to_physical, physical_to_logical
from kaelo.screen.watcher import Presence, TargetWatcher
from kaelo.screen.windows import Problem, WindowState, WindowSystem
from kaelo.tutor.controller import GuidanceController, State, Summary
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

AI_ERRORS = {
    ErrorKind.NO_KEY: "Key Gemini belum diisi. Isi GEMINI_API_KEY di file .env.",
    ErrorKind.BAD_KEY: "Key Gemini ditolak. Periksa GEMINI_API_KEY di file .env.",
    ErrorKind.QUOTA: "Kuota atau batas kecepatan Gemini habis. Tunggu sebentar, lalu coba lagi.",
    ErrorKind.MODEL: "Model Gemini tidak ditemukan. Periksa GEMINI_MODEL di file .env.",
    ErrorKind.NETWORK: "Tidak bisa terhubung ke Gemini. Periksa internet, lalu coba lagi.",
    ErrorKind.TIMEOUT: "Gemini tidak menjawab dalam 30 detik. Coba lagi.",
    ErrorKind.SERVER: "Server Gemini sedang bermasalah. Coba lagi sebentar lagi.",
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
        if summary.completed:
            return f"Panduan selesai setelah {summary.reached} langkah."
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
        self.bubble = KaeloBubble()
        self._collapsed = False
        self._capture_token = 0  # gambar yang ditunda; token lama berarti sudah basi
        self.consent = ConsentDialog(
            main,
            windows.find_targets,
            ai_label="" if self._demo else provider.label,
            ai_paid=bool(getattr(provider, "paid", False)),
        )
        compact.set_mode(ai=not self._demo, can_go_back=provider.supports_back)

        main.guide_requested.connect(self._guide)
        main.end_guidance_requested.connect(controller.stop)
        main.close_requested.connect(self.shutdown)
        compact.pause_requested.connect(controller.pause)
        compact.resume_requested.connect(controller.resume)
        compact.expand_requested.connect(self._expand)
        compact.end_requested.connect(self._end_from_compact)
        compact.capture_requested.connect(self._capture)
        compact.next_requested.connect(controller.next_step)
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
        self.watcher.changed.connect(self._on_watch)
        self.bubble.clicked.connect(self._return_to_guide)

    def shutdown(self) -> None:
        """Bersihkan sesi lalu keluar. Aman dipanggil lebih dari sekali."""
        if self._left:
            return
        self._left = True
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
            self._controller.request_guidance(self._main.session.latest_request())
        elif not self._controller.resume():
            self._show_compact()  # selesai, menunggu AI, atau error: kembali ke compact

    def _on_consent_given(self) -> None:
        if not self._controller.grant_consent(self.consent.selected_target()):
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
        else:
            self._controller.recheck()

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
        if not self.worker.request(request):
            controller.fail(AIError(ErrorKind.SERVER))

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
        # Di Kaelo sendiri, highlight hanya tampil jika jendela target tidak tertutup.
        covered = presence is Presence.KAELO and state.problem is Problem.COVERED
        self._overlay.set_suppressed(covered)
        if controller.state is State.WAITING_FOR_USER and self._overlay.has_highlight:
            self._place_highlight(state)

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
        self._compact.set_paused(state is State.PAUSED)
        self._compact.set_analyzing(state is State.ANALYZING)
        # Saat berhenti, gambar dibuang dari memori bersama tombolnya.
        self._compact.set_capture_available(controller.target is not None)
        if not self._demo:
            self._compact.set_usage(controller.requests_used, controller.requests_allowed)

        if state is State.CONSENT_REQUIRED:
            self.consent.ask(controller.goal)
        elif state in (State.ANALYZING, State.WAITING_FOR_USER):
            self._show_compact()
            if state is State.WAITING_FOR_USER:
                self._show_step()
        elif state is State.COMPLETED:
            self._show_compact()
            completion = controller.completion
            evidence = completion.verification if completion and not self._demo else ""
            self._compact.show_completed(verified=not self._demo, evidence=evidence)
        elif state is State.ERROR:
            self._show_compact()
            error = controller.error
            if error is not None:
                limit = error.kind is ErrorKind.LIMIT
                self._compact.show_error(error_text(error, controller.requests_allowed), limit)
        elif state is State.STOPPED:
            self._compact_prepared = False
            summary = controller.summary
            if summary is not None:
                self._main.session.add_note(summary_text(summary, self._demo))
            self._show_main()

    def _show_step(self) -> None:
        step = self._controller.step
        if step is None:
            return
        self._compact.set_step(step.number, step.total, step.instruction, step.detail)
        self._show_highlight()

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
        if box is None or step.guidance.status in (Status.BLOCKED, Status.UNCERTAIN):
            self._overlay.clear_highlight()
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
        if not self._overlay.show_highlight(rect, label):
            self._controller.pause()
            self._compact.show_notice(HIGHLIGHT_FAILED)

    def _show_main(self) -> None:
        self._main.reveal()
        self._compact.hide()
