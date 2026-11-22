"""Penghubung controller, main window, compact window, dan overlay.

Aturan lifecycle (docs/CP2-R.md):

- Tepat satu dari main dan compact terlihat. Tujuan ditampilkan dulu, baru asal di-hide.
- Highlight hanya ada saat WAITING_FOR_USER, yang selalu berarti compact.
- X pada compact berarti Akhiri panduan. X pada main berarti keluar.
- Qt tidak keluar sendiri. Hanya `shutdown` yang mengakhiri aplikasi.
- Gambar OBS hanya diambil atas permintaan pengguna selama sesi berizin, dan dibuang
  saat sesi berakhir.
"""

from collections.abc import Callable

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QApplication

from kaelo.screen.capture import CaptureFailure, CaptureService
from kaelo.screen.windows import TargetWindow
from kaelo.tutor.controller import GuidanceController, State
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.consent_dialog import ConsentDialog
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_demo import demo_rect
from kaelo.ui.overlay_window import OverlayWindow

# Pendek, supaya di layar 683 px tidak tertutup compact window.
HIGHLIGHT_LABEL = "DEMO: bukan tombol asli"

CAPTURE_PROBLEMS = {
    CaptureFailure.GONE: "Jendela OBS sudah ditutup. Akhiri panduan, buka OBS, lalu mulai lagi.",
    CaptureFailure.MINIMIZED: "OBS sedang diperkecil. Buka lagi jendelanya, lalu coba lagi.",
    CaptureFailure.HIDDEN: "Jendela OBS tidak terlihat, mungkin di desktop lain. Tampilkan dulu.",
    CaptureFailure.OFF_SCREEN: "Sebagian OBS di luar layar. Geser OBS supaya terlihat utuh.",
    CaptureFailure.COVERED: (
        "Ada jendela lain di atas OBS, jadi gambarnya tidak diambil. Klik OBS supaya di depan, "
        "lalu coba lagi."
    ),
    CaptureFailure.NO_SESSION: "Mulai panduan dulu untuk mengambil contoh layar.",
    CaptureFailure.CANNOT_EXCLUDE: (
        "Windows ini tidak bisa mengecualikan Kaelo dari gambar, jadi gambar tidak diambil."
    ),
    CaptureFailure.FAILED: "Gambar gagal diambil. Coba lagi sebentar lagi.",
}


class WindowCoordinator(QObject):
    """Menerjemahkan permintaan window ke controller, dan state controller ke window."""

    def __init__(
        self,
        main: MainWindow,
        compact: CompactWindow,
        overlay: OverlayWindow,
        controller: GuidanceController,
        *,
        find_targets: Callable[[], list[TargetWindow]],
        capture: CaptureService,
        leave: Callable[[], None],
    ) -> None:
        super().__init__()
        self._main = main
        self._compact = compact
        self._overlay = overlay
        self._controller = controller
        self._capture_service = capture
        self._leave = leave
        self._compact_prepared = False  # sudah ditempatkan untuk sesi ini
        self._logging_off = False
        self._left = False
        self.consent = ConsentDialog(main, find_targets)

        main.guide_requested.connect(self._guide)
        main.end_guidance_requested.connect(controller.stop)
        main.close_requested.connect(self.shutdown)
        compact.pause_requested.connect(controller.pause)
        compact.resume_requested.connect(controller.resume)
        compact.expand_requested.connect(self._expand)
        compact.end_requested.connect(self._end_from_compact)
        compact.capture_requested.connect(self._capture)
        self.consent.accepted.connect(self._on_consent_given)
        self.consent.rejected.connect(self._on_consent_refused)
        overlay.highlight_changed.connect(self._on_highlight_changed)
        controller.state_changed.connect(self._on_state_changed)

    def shutdown(self) -> None:
        """Bersihkan sesi lalu keluar. Aman dipanggil lebih dari sekali."""
        if self._left:
            return
        self._left = True
        self._controller.stop()
        self._overlay.clear_highlight()
        # hide, bukan close: close pada compact berarti kembali ke main.
        for window in (self.consent, self._compact, self._main):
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
        if self._controller.is_active:
            self._controller.resume()
        else:
            self._controller.request_guidance()

    def _on_consent_given(self) -> None:
        if not self._controller.grant_consent(self.consent.selected_target()):
            self._controller.decline_consent()

    def _on_consent_refused(self) -> None:
        if self._controller.decline_consent():
            self._main.reveal()

    def _expand(self) -> None:
        # K5: main menutupi OBS, jadi highlight harus hilang dulu.
        self._controller.pause()
        self._show_main()

    def _end_from_compact(self) -> None:
        if self._left:
            return
        if self._logging_off:
            self.shutdown()
        elif not self._controller.stop():
            self._show_main()

    def _capture(self) -> None:
        if not self._controller.is_active:
            return
        # Jendela Kaelo yang terlihat, termasuk highlight. Yang tersembunyi tidak terekam.
        handles = [
            int(widget.winId())
            for widget in QApplication.topLevelWidgets()
            if widget.isVisible() and widget.testAttribute(Qt.WidgetAttribute.WA_WState_Created)
        ]
        result = self._capture_service.capture(self._controller.target, handles)
        if isinstance(result, CaptureFailure):
            self._compact.show_capture_problem(CAPTURE_PROBLEMS[result])
        else:
            self._compact.show_snapshot(result)

    def _on_highlight_changed(self, active: bool) -> None:
        if active:
            # Keduanya topmost. Compact dinaikkan supaya tombolnya tidak pernah tertutup.
            self._compact.raise_()
        elif self._controller.state is State.WAITING_FOR_USER:
            # Hilang sendiri, misalnya karena resolusi atau monitor berubah.
            self._controller.pause()

    # State ke tampilan

    def _on_state_changed(self, state: State) -> None:
        if state is not State.WAITING_FOR_USER:
            self._overlay.clear_highlight()
        if self._left:
            return
        self._main.set_guidance_active(self._controller.is_active)
        self._compact.set_paused(state is State.PAUSED)
        # Saat berhenti, gambar dibuang dari memori bersama tombolnya.
        self._compact.set_capture_available(self._controller.target is not None)

        if state is State.CONSENT_REQUIRED:
            self.consent.ask()
        elif state is State.WAITING_FOR_USER:
            self._show_compact()
            self._show_highlight()
        elif state is State.STOPPED:
            self._compact_prepared = False
            self._show_main()

    def _show_compact(self) -> None:
        if not self._compact_prepared:
            self._compact_prepared = True
            self._compact.show_at_right_edge(self._main.screen())
            # Setelah tampil, supaya langkahnya dibacakan screen reader. Belum ada frame
            # yang dilukis di antara keduanya, jadi keadaan kosong tidak terlihat.
            step = self._controller.step
            if step is not None:
                self._compact.set_step(step.number, step.total, step.instruction, step.detail)
        elif not self._compact.isVisible():
            self._compact.show_again()  # posisi hasil drag dipertahankan
        self._main.hide()

    def _show_highlight(self) -> None:
        area = self._compact.screen().availableGeometry()
        if not self._overlay.show_highlight(demo_rect(area), HIGHLIGHT_LABEL):
            self._controller.pause()

    def _show_main(self) -> None:
        self._main.reveal()
        self._compact.hide()
