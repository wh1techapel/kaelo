"""Test startup dan exit di proses terpisah, karena main() menjalankan event loop Qt."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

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
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main

app = QApplication([])

def press_ctrl_c_soon():
    # Seperti Ctrl+C dari terminal, setelah Kaelo terbuka. Mac di CI lebih lambat membuka.
    timer = threading.Timer(0.5, signal.raise_signal, [signal.SIGINT])
    timer.daemon = True
    timer.start()

QTimer.singleShot(0, press_ctrl_c_soon)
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
from kaelo.ui import main_window

def fail(*args):
    secret = "nilai" + "-rahasia"
    raise RuntimeError(secret)

main_window.MainWindow = fail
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


def test_debug_overlay_is_cleared_when_the_panel_closes() -> None:
    result = run_python(
        """
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.overlay_window import OverlayWindow

sys.argv.append("--debug-overlay")
app = QApplication([])

def use_and_close():
    widgets = app.topLevelWidgets()
    panel = next(w for w in widgets if isinstance(w, CompactWindow))
    overlay = next(w for w in widgets if isinstance(w, OverlayWindow))
    panel.demo_button.click()
    print("shown", overlay.isVisible(), panel.pause_button.isEnabled())
    panel.close()
    print("after close", overlay.isVisible())

QTimer.singleShot(300, use_and_close)
raise SystemExit(main())
"""
    )

    assert result.returncode == 0, result.stderr
    assert "shown True True" in result.stdout
    assert "after close False" in result.stdout


@pytest.mark.parametrize("way", ["end", "ctrl_c"])
def test_compact_window_exits_cleanly(way: str) -> None:
    # closeEvent milik compact window tidak boleh menahan app.quit().
    result = run_python(
        f"""
import signal
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main
from kaelo.ui.compact_window import CompactWindow

sys.argv.append("--debug-overlay")
app = QApplication([])

def start_and_leave():
    panel = next(w for w in app.topLevelWidgets() if isinstance(w, CompactWindow))
    panel.demo_button.click()
    panel.composer.prefill("Yang mana?")
    panel.composer.send_button.click()
    print("asked", len(panel.session.history()), flush=True)
    if {way!r} == "end":
        panel.end_button.click()
    else:
        signal.raise_signal(signal.SIGINT)

QTimer.singleShot(300, start_and_leave)
raise SystemExit(main())
"""
    )

    assert "asked 1" in result.stdout, result.stderr
    assert "Kaelo ditutup" in result.stderr
    assert result.returncode == 0, result.stderr


def test_normal_start_opens_only_the_main_window() -> None:
    result = run_python(
        """
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main

app = QApplication([])

def inspect_and_close():
    print("visible", [type(w).__name__ for w in app.topLevelWidgets() if w.isVisible()])
    app.closeAllWindows()

QTimer.singleShot(300, inspect_and_close)
raise SystemExit(main())
"""
    )

    assert result.returncode == 0, result.stderr
    assert "visible ['MainWindow']" in result.stdout


@pytest.mark.parametrize(("flag", "count"), [("", 4), ("--debug-overlay", 2)])
def test_windows_are_destroyed_before_main_returns(flag: str, count: int) -> None:
    # Regresi crash 0xC0000005: window yang hidup melewati main() dihancurkan saat
    # interpreter mati, ketika Qt sudah dibongkar. Crash-nya acak, pemeriksaan ini tidak.
    result = run_python(
        f"""
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid
from kaelo.main import main
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.consent_dialog import ConsentDialog
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow

if {flag!r}:
    sys.argv.append({flag!r})
app = QApplication([])
windows = []

def remember_and_close():
    kinds = (MainWindow, CompactWindow, OverlayWindow, ConsentDialog)
    windows.extend(w for w in app.topLevelWidgets() if isinstance(w, kinds))
    app.closeAllWindows()

QTimer.singleShot(200, remember_and_close)
code = main()
print("windows", len(windows), "still alive", sum(isValid(w) for w in windows), flush=True)
raise SystemExit(code)
"""
    )

    assert f"windows {count} still alive 0" in result.stdout, result.stderr
    assert result.returncode == 0, result.stderr


@pytest.mark.windows
def test_taskbar_identity_is_kaelo_not_python() -> None:
    # Regresi B4 dari screenshot CP2: taskbar menampilkan ikon Python.
    result = run_python(
        """
import ctypes
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main

app = QApplication([])

def inspect_and_close():
    value = ctypes.c_wchar_p()
    ctypes.WinDLL("shell32").GetCurrentProcessExplicitAppUserModelID(ctypes.byref(value))
    print("app id", value.value, flush=True)
    app.closeAllWindows()

QTimer.singleShot(200, inspect_and_close)
raise SystemExit(main())
"""
    )

    assert "app id Kaelo.VisualTutor" in result.stdout, result.stderr


def test_closing_during_a_pending_reply_exits_cleanly() -> None:
    result = run_python(
        """
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main
from kaelo.ui.main_window import MainWindow

app = QApplication([])

def send_and_close():
    window = next(w for w in app.topLevelWidgets() if isinstance(w, MainWindow))
    window.composer.prefill("Halo")
    window.composer.send_button.click()
    print("sent", len(window.session.history()), flush=True)
    window.close()

QTimer.singleShot(200, send_and_close)
raise SystemExit(main())
"""
    )

    assert "sent 1" in result.stdout, result.stderr
    assert result.returncode == 0, result.stderr


GUIDED_APP = """
import signal
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kaelo.main import main
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.consent_dialog import ConsentDialog
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow
from kaelo.ui.quick_actions import Action

app = QApplication([])

# Test tidak boleh bergantung pada aplikasi yang sedang terbuka di komputer ini. Lapisan
# layar asli tetap dipakai (Win32 atau Mac), hanya daftar dan keadaan jendela yang diganti.
from PySide6.QtCore import QPoint, QRect
import kaelo.screen.platform as screen_platform
from kaelo.screen.windows import TargetWindow, WindowState
real_platform = screen_platform.create_screen_platform

def fake_platform(*args):
    screen = real_platform(*args)
    kind = type(screen.windows)
    kind.find_targets = lambda self: [TargetWindow(1, 1, "OBS uji")]
    kind.inspect = lambda self, target: WindowState(None, QRect(20, 20, 600, 500), QPoint(0, 0), 1.0)
    return screen

screen_platform.create_screen_platform = fake_platform

def find(kind):
    return next(w for w in app.topLevelWidgets() if isinstance(w, kind))

def report(label):
    names = (MainWindow, CompactWindow, ConsentDialog, OverlayWindow)
    print(label, [kind.__name__ for kind in names if find(kind).isVisible()], flush=True)

def start():
    find(MainWindow).quick_actions.button(Action.GUIDE).click()
    find(ConsentDialog).agree.setChecked(True)
    find(ConsentDialog).start_button.click()
"""


def test_guidance_round_trip_in_the_real_app() -> None:
    result = run_python(
        GUIDED_APP
        + """
def round_trip():
    start()
    report("started")
    find(CompactWindow).expand_button.click()
    report("expanded")
    find(MainWindow).guide_button.click()
    report("back")
    find(CompactWindow).close()
    report("ended")
    QTimer.singleShot(300, still_running)

def still_running():
    report("alive")
    find(MainWindow).close()

QTimer.singleShot(200, round_trip)
raise SystemExit(main())
"""
    )

    assert "started ['CompactWindow', 'OverlayWindow']" in result.stdout, result.stderr
    assert "expanded ['MainWindow']" in result.stdout
    assert "back ['CompactWindow', 'OverlayWindow']" in result.stdout
    assert "ended ['MainWindow']" in result.stdout
    # X pada compact tidak boleh menutup aplikasi (temuan audit R.1).
    assert "alive ['MainWindow']" in result.stdout
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "leave",
    ["app.quit()", "app.closeAllWindows()", "signal.raise_signal(signal.SIGINT)"],
    ids=["quit", "close_all", "ctrl_c"],
)
@pytest.mark.parametrize("place", ["main", "consent", "compact", "expanded"])
def test_app_never_stays_alive_without_a_window(place: str, leave: str) -> None:
    prepare = {
        "main": "pass",
        "consent": "find(MainWindow).quick_actions.button(Action.GUIDE).click()",
        "compact": "start()",
        "expanded": "start(); find(CompactWindow).expand_button.click()",
    }[place]
    result = run_python(
        GUIDED_APP
        + f"""
def leave_now():
    {prepare}
    report("before")
    {leave}

QTimer.singleShot(200, leave_now)
raise SystemExit(main())
"""
    )

    assert "before" in result.stdout, result.stderr
    assert "Kaelo ditutup" in result.stderr
    assert "Traceback" not in result.stderr
    assert result.returncode == 0, result.stderr
