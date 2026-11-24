"""Titik masuk Kaelo: `python -m kaelo.main`.

Tambahkan `--debug-overlay` untuk menguji klik tembus dengan compact window saja.
"""

import logging
import signal
import sys
import traceback
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QApplication

logger = logging.getLogger("kaelo")

EXIT_STARTUP_ERROR = 1
SIGNAL_CHECK_INTERVAL_MS = 250
DEBUG_OVERLAY_FLAG = "--debug-overlay"
APP_USER_MODEL_ID = "Kaelo.VisualTutor"
STARTUP_ERROR_TEXT = (
    "Kaelo tidak bisa dibuka. Jalankan `python -m pip install -r requirements.txt` "
    "di folder project, lalu coba lagi."
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        # Import di dalam try supaya instalasi Qt yang rusak tetap memberi pesan jelas.
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from shiboken6 import delete

        _set_taskbar_identity()
        app = QApplication.instance() or QApplication(sys.argv)
        app.setApplicationName("Kaelo")

        from kaelo.ui.theme import install_theme

        install_theme(app)
        # Daftar ini dihancurkan berurutan setelah event loop selesai.
        if DEBUG_OVERLAY_FLAG in sys.argv:
            owned, leave = _open_overlay_debug(app)
        else:
            owned, leave = _open_kaelo(app)

        # Event loop Qt berjalan di C++. Timer memberi Python kesempatan memproses Ctrl+C.
        # singleShot supaya perintah keluar tidak hilang jika loop belum mulai.
        signal.signal(signal.SIGINT, lambda *_: QTimer.singleShot(0, leave))
        signal_timer = QTimer()
        signal_timer.timeout.connect(lambda: None)
        signal_timer.start(SIGNAL_CHECK_INTERVAL_MS)
    except Exception as error:
        _report_startup_error(error)
        return EXIT_STARTUP_ERROR

    logger.info("Kaelo dibuka")
    exit_code = app.exec()
    # Handler tadi memegang coordinator, yang sebentar lagi dihancurkan.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    # Hancurkan window selagi QApplication masih hidup. Kalau diserahkan ke garbage
    # collector, satu closure yang memegang window cukup untuk membuat proses crash
    # saat interpreter mati (0xC0000005).
    for item in owned:
        delete(item)
    logger.info("Kaelo ditutup")
    return exit_code


def _open_kaelo(app: "QApplication") -> tuple[list["QObject"], Callable[[], None]]:
    from PySide6.QtCore import Qt

    from kaelo.ai.mock_provider import MockProvider
    from kaelo.ai.provider import AIError
    from kaelo.config import REQUEST_TIMEOUT_S, load_settings
    from kaelo.screen.capture import CaptureService
    from kaelo.screen.platform import create_screen_platform
    from kaelo.tutor.controller import GuidanceController
    from kaelo.tutor.demo_replies import DemoResponder
    from kaelo.tutor.session import ConversationSession
    from kaelo.ui.compact_window import CompactWindow
    from kaelo.ui.main_window import MainWindow
    from kaelo.ui.overlay_window import OverlayWindow
    from kaelo.ui.window_coordinator import WindowCoordinator
    from kaelo.tutor.consent_store import FileConsent

    session = ConversationSession()
    responder = DemoResponder(session)
    settings = load_settings()
    provider = MockProvider()
    if settings.uses_ai:
        from kaelo.ai.gemini_provider import GeminiProvider

        try:
            provider = GeminiProvider(
                settings.gemini_api_key,
                settings.gemini_model,
                REQUEST_TIMEOUT_S,
                paid=settings.gemini_paid,
                thinking_level=settings.gemini_thinking,
            )
        except AIError:
            logger.warning("Gemini tidak bisa dipakai, memakai mock")
    elif settings.problem:
        logger.warning("Memakai mock: %s", settings.problem)
    logger.info("Provider: %s", provider.label)
    controller = GuidanceController(provider, settings.max_requests)
    main_window = MainWindow(session, responder)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    screen = create_screen_platform()
    windows = screen.windows
    capture = CaptureService(windows, screen.grabber, screen.shield)
    coordinator = WindowCoordinator(
        main_window,
        compact,
        overlay,
        controller,
        windows=windows,
        capture=capture,
        leave=app.exit,
        # R.4: izin sekali, disimpan di %APPDATA%\Kaelo sampai dicabut di Pengaturan.
        consent_store=FileConsent(),
    )

    # Coordinator yang menentukan kapan keluar. Kalau semua window sampai tertutup tanpa
    # lewat coordinator, lastWindowClosed mencegah proses hidup tanpa UI.
    app.setQuitOnLastWindowClosed(False)
    app.lastWindowClosed.connect(coordinator.shutdown)
    app.aboutToQuit.connect(overlay.clear_highlight)
    app.commitDataRequest.connect(
        coordinator.prepare_for_logoff, Qt.ConnectionType.DirectConnection
    )
    app.applicationStateChanged.connect(coordinator.on_application_state)
    if provider.is_demo:
        main_window.set_ai("", settings.problem)
    else:
        main_window.set_ai(provider.label, paid=settings.gemini_paid)
        main_window.set_auto_guide(True)  # chat langsung memandu (R.4)
    main_window.show_centered()
    # Yang mendengarkan dihancurkan sebelum yang didengarkan.
    owned = [coordinator, coordinator.bubble, overlay, compact, main_window, controller, session]
    return owned, coordinator.shutdown


def _open_overlay_debug(app: "QApplication") -> tuple[list["QObject"], Callable[[], None]]:
    from kaelo.tutor.demo_replies import DemoResponder
    from kaelo.tutor.session import ConversationSession
    from kaelo.ui.compact_window import CompactWindow
    from kaelo.ui.overlay_demo import enable_overlay_demo
    from kaelo.ui.overlay_window import OverlayWindow

    session = ConversationSession()
    window = CompactWindow(session, DemoResponder(session))
    overlay = OverlayWindow()
    enable_overlay_demo(window, overlay)
    app.aboutToQuit.connect(overlay.clear_highlight)
    window.show_at_right_edge()
    return [overlay, window, session], app.quit  # window dulu, baru session


def _set_taskbar_identity() -> None:
    # Tanpa ID sendiri, taskbar mengelompokkan Kaelo sebagai Python dan memakai ikonnya.
    # Harus dipanggil sebelum jendela pertama dibuat. macOS tidak punya padanannya.
    if sys.platform != "win32":
        return
    import ctypes

    ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)


def _report_startup_error(error: Exception) -> None:
    # Pesan exception tidak di-log karena nanti bisa memuat nilai rahasia dari config.
    location = "".join(traceback.format_tb(error.__traceback__))
    logger.error("%s Jenis error: %s\n%s", STARTUP_ERROR_TEXT, type(error).__name__, location)
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError:
        return
    if QApplication.instance() is not None:
        QMessageBox.critical(None, "Kaelo", STARTUP_ERROR_TEXT)


if __name__ == "__main__":
    raise SystemExit(main())
