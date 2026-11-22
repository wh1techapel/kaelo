"""Test startup dan exit di proses terpisah, karena main() menjalankan event loop Qt."""

import os
import subprocess
import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parents[1] / "src"


def run_python(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, "PYTHONPATH": str(SOURCE_DIR)},
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
    )


def test_closing_the_window_exits_cleanly() -> None:
    result = run_python(
        """
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main

app = QApplication([])
QTimer.singleShot(200, app.closeAllWindows)
raise SystemExit(main())
"""
    )

    assert result.returncode == 0, result.stderr
    assert "Kaelo dibuka" in result.stderr
    assert "Kaelo ditutup" in result.stderr


def test_ctrl_c_exits_cleanly() -> None:
    result = run_python(
        """
import signal
import threading
from kaelo.main import main

timer = threading.Timer(1.5, signal.raise_signal, [signal.SIGINT])
timer.daemon = True
timer.start()
raise SystemExit(main())
"""
    )

    assert result.returncode == 0, result.stderr
    assert "Kaelo ditutup" in result.stderr
    assert "Traceback" not in result.stderr


def test_startup_failure_is_shown_without_leaking_the_message() -> None:
    result = run_python(
        """
from PySide6.QtWidgets import QMessageBox
from kaelo.main import main
from kaelo.ui import assistant_window

def fail():
    secret = "nilai" + "-rahasia"
    raise RuntimeError(secret)

assistant_window.AssistantWindow = fail
QMessageBox.critical = lambda *args: print("DIALOG", args[2])
raise SystemExit(main())
"""
    )

    assert result.returncode == 1
    assert "DIALOG Kaelo tidak bisa dibuka" in result.stdout
    assert "RuntimeError" in result.stderr
    assert "nilai-rahasia" not in result.stdout + result.stderr


def test_broken_qt_install_gives_a_readable_error() -> None:
    result = run_python(
        """
import sys
sys.modules["PySide6"] = None
from kaelo.main import main
raise SystemExit(main())
"""
    )

    assert result.returncode == 1
    assert "Kaelo tidak bisa dibuka" in result.stderr
    assert "requirements.txt" in result.stderr
