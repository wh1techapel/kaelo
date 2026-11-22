"""Titik masuk Kaelo: `python -m kaelo.main`."""

import logging
import signal
import sys
import traceback

logger = logging.getLogger("kaelo")

EXIT_STARTUP_ERROR = 1
SIGNAL_CHECK_INTERVAL_MS = 250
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

        app = QApplication.instance() or QApplication(sys.argv)
        app.setApplicationName("Kaelo")

        from kaelo.ui.assistant_window import AssistantWindow
        from kaelo.ui.theme import install_theme

        install_theme(app)
        window = AssistantWindow()
        window.show_at_right_edge()

        # Event loop Qt berjalan di C++. Timer memberi Python kesempatan memproses Ctrl+C.
        signal.signal(signal.SIGINT, lambda *_: app.quit())
        signal_timer = QTimer()
        signal_timer.timeout.connect(lambda: None)
        signal_timer.start(SIGNAL_CHECK_INTERVAL_MS)
    except Exception as error:
        _report_startup_error(error)
        return EXIT_STARTUP_ERROR

    logger.info("Kaelo dibuka")
    exit_code = app.exec()
    logger.info("Kaelo ditutup")
    return exit_code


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
