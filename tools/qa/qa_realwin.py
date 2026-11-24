"""Uji jendela asli CP2-R.6. Menjalankan kaelo.main lalu menggerakkan UI lewat SendInput.

Pemakaian dari folder project, saat PC tidak dipakai (jendela merebut fokus dan kursor):

    $env:PYTHONPATH = "src"; python tools/qa/qa_realwin.py debug/realwin 10

Input lewat SendInput melewati hit test dan antrean input Windows yang sama dengan mouse
fisik, tetapi tetap bukan tangan pemilik. Screenshot hanya widget Kaelo (grab), bukan layar.
Alat uji saja: kode aplikasi di src/ tidak boleh menyuntik input.
"""

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

# Alat uji alur jendela memakai mock: tanpa biaya Gemini, apa pun isi .env pemilik.
os.environ["KAELO_PROVIDER"] = "mock"
# Izin sekali (R.4) disimpan di folder sementara. Tanpa ini centang izin di uji ini masuk ke
# %APPDATA% pemilik, dan run berikutnya tidak lagi menampilkan izin.
os.environ["KAELO_STATE_DIR"] = tempfile.mkdtemp(prefix="kaelo-qa-")

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
CYCLES = int(sys.argv[2]) if len(sys.argv) > 2 else 10
TARGET_SCRIPT = Path(__file__).with_name("qa_target.py")

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindow.restype = wintypes.HWND

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x8
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80
WS_EX_LAYERED = 0x80000
WS_EX_APPWINDOW = 0x40000
WS_EX_NOACTIVATE = 0x8000000
GW_OWNER = 4

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOVE, LDOWN, LUP, RDOWN, RUP, WHEEL = 0x1, 0x2, 0x4, 0x8, 0x10, 0x800
ABSOLUTE, VIRTUALDESK = 0x8000, 0x4000
KEYUP, UNICODE = 0x2, 0x4
VK_ESCAPE, VK_RETURN, VK_SPACE = 0x1B, 0x0D, 0x20


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*inputs: INPUT) -> None:
    array = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))


def _mouse(flags: int, x: int = 0, y: int = 0, data: int = 0) -> INPUT:
    item = INPUT(type=INPUT_MOUSE)
    item.u.mi = MOUSEINPUT(x, y, ctypes.c_ulong(data & 0xFFFFFFFF).value, flags, 0, 0)
    return item


def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    item = INPUT(type=INPUT_KEYBOARD)
    item.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return item


def physical(point) -> tuple[int, int]:
    from PySide6.QtGui import QGuiApplication

    screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
    geometry = screen.geometry()
    ratio = screen.devicePixelRatio()
    return (
        round(geometry.x() + (point.x() - geometry.x()) * ratio),
        round(geometry.y() + (point.y() - geometry.y()) * ratio),
    )


def _absolute(x: int, y: int) -> tuple[int, int]:
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    return round((x - vx) * 65535 / (vw - 1)), round((y - vy) * 65535 / (vh - 1))


def move_to(point) -> None:
    ax, ay = _absolute(*physical(point))
    _send(_mouse(MOVE | ABSOLUTE | VIRTUALDESK, ax, ay))


def click(point, right: bool = False) -> None:
    move_to(point)
    down, up = (RDOWN, RUP) if right else (LDOWN, LUP)
    _send(_mouse(down), _mouse(up))


def wheel(point, amount: int = -120) -> None:
    move_to(point)
    _send(_mouse(WHEEL, data=amount))


def key(vk: int) -> None:
    _send(_key(vk), _key(vk, flags=KEYUP))


def type_text(text: str) -> None:
    for char in text:
        _send(_key(scan=ord(char), flags=UNICODE), _key(scan=ord(char), flags=UNICODE | KEYUP))


def stop_tree(process: subprocess.Popen) -> None:
    """Python di venv adalah launcher. terminate() saja meninggalkan proses jendelanya."""
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)


def hwnd(widget) -> int:
    return int(widget.winId())


def ex_style(handle: int) -> int:
    return user32.GetWindowLongW(handle, GWL_EXSTYLE) & 0xFFFFFFFF


def foreground() -> int:
    return user32.GetForegroundWindow() or 0


def taskbar_windows(pid: int) -> list[int]:
    """Window yang tampil di taskbar dan Alt+Tab: terlihat, tanpa owner, bukan tool window."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        owner_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner_pid))
        if owner_pid.value != pid or not user32.IsWindowVisible(handle):
            return True
        style = ex_style(handle)
        owned = bool(user32.GetWindow(handle, GW_OWNER))
        if style & WS_EX_APPWINDOW or (not owned and not style & WS_EX_TOOLWINDOW):
            found.append(handle)
        return True

    user32.EnumWindows(visit, 0)
    return found


class Driver:
    def __init__(self, app, objects) -> None:
        import os

        self.app = app
        self.coordinator, self.overlay, self.compact, self.main, self.controller, self.session = (
            objects
        )
        self.pid = os.getpid()
        self.results: list[dict] = []
        self.target = None
        self.target_events: list[str] = []

    # Pencatatan

    def check(self, name: str, ok: bool, detail: object = "") -> None:
        self.results.append({"name": name, "ok": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)

    def shot(self, widget, name: str) -> None:
        widget.grab().save(str(OUT / f"{name}.png"))

    def invariants(self, where: str) -> None:
        main_on, compact_on = self.main.isVisible(), self.compact.isVisible()
        self.check(f"{where}: tepat satu window utama", main_on != compact_on, (main_on, compact_on))
        bar = taskbar_windows(self.pid)
        self.check(f"{where}: satu jendela di taskbar/Alt+Tab", len(bar) == 1, len(bar))
        waiting = self.controller.state.value == "waiting_for_user"
        lit = self.overlay.isVisible()
        self.check(f"{where}: highlight sesuai state", lit == waiting, (self.controller.state, lit))

    def expect_foreground(self, where: str, widget) -> None:
        self.check(f"{where}: fokus di {widget.windowTitle()!r}", foreground() == hwnd(widget),
                   (foreground(), hwnd(widget)))

    # Langkah

    def center(self, widget):
        return widget.mapToGlobal(widget.rect().center())

    def title_bar_point(self, window, from_right: int | None = None):
        frame = window.frameGeometry()
        top = window.geometry().y() - frame.y()
        from PySide6.QtCore import QPoint

        x = frame.x() + frame.width() - from_right if from_right else frame.x() + 80
        return QPoint(x, frame.y() + top // 2)

    def drag(self, start, offset) -> None:
        from PySide6.QtCore import QPoint

        move_to(start)
        _send(_mouse(LDOWN))
        for step in range(1, 11):
            move_to(start + QPoint(offset.x() * step // 10, offset.y() * step // 10))
            time.sleep(0.02)
        _send(_mouse(LUP))

    def start_target(self, rect) -> None:
        margin = 60
        args = [rect.x() - margin, rect.y() - margin, rect.width() + 2 * margin,
                rect.height() + 2 * margin]
        self.target = subprocess.Popen(
            [sys.executable, str(TARGET_SCRIPT), *map(str, args)],
            stdout=subprocess.PIPE, text=True,
        )

        def read() -> None:
            for line in self.target.stdout:
                self.target_events.append(line.strip())

        threading.Thread(target=read, daemon=True).start()

    def steps(self):
        from PySide6.QtCore import QPoint

        from kaelo.ai.mock_provider import OBS_WEBCAM
        from kaelo.screen.coordinates import bbox_to_physical, physical_to_logical

        yield 2500
        self.check("start: main tampil", self.main.isVisible())
        self.check("start: main di depan saat dibuka", foreground() == hwnd(self.main),
                   "dibuka dari proses latar, Windows boleh menolak")
        self.invariants("start")
        self.shot(self.main, "01-home")

        click(self.center(self.main.composer.edit))
        yield 300
        type_text("Bantu aku tambah webcam di OBS")
        key(VK_RETURN)
        yield 3500
        count = len(self.session.current.messages) if self.session.current else 0
        self.check("pesan: terkirim lewat keyboard asli, ada balasan", count >= 2, count)
        self.expect_foreground("pesan", self.main)
        self.shot(self.main, "02-conversation")
        messages_before = count

        # Izin: Batal
        click(self.center(self.main.guide_button))
        yield 800
        dialog = self.coordinator.consent
        self.check("izin: dialog tampil", dialog.isVisible())
        self.expect_foreground("izin", dialog)
        self.check("izin: centang kosong", not dialog.agree.isChecked())
        self.check("izin: dialog di dalam layar",
                   dialog.screen().availableGeometry().contains(dialog.frameGeometry()))
        self.invariants("izin")
        self.shot(dialog, "03-consent")
        click(self.center(dialog.cancel_button))
        yield 600
        self.check("batal: dialog tertutup, main tetap", not dialog.isVisible() and self.main.isVisible())
        self.check("batal: tidak ada sesi", not self.controller.is_active, self.controller.state)
        self.expect_foreground("batal", self.main)
        self.invariants("batal")

        # Izin: Mulai tanpa centang, lalu centang
        click(self.center(self.main.guide_button))
        yield 800
        click(self.center(dialog.start_button))
        yield 400
        self.check("tanpa centang: error tampil, dialog tetap",
                   dialog.isVisible() and dialog.error.isVisible())
        self.shot(dialog, "04-consent-error")
        click(dialog.agree.mapToGlobal(QPoint(9, dialog.agree.height() // 2)))
        yield 300
        self.check("centang: tercentang lewat klik", dialog.agree.isChecked())
        click(self.center(dialog.start_button))
        yield 1200
        self.check("mulai: compact tampil, main hilang",
                   self.compact.isVisible() and not self.main.isVisible())
        self.expect_foreground("mulai", self.compact)
        self.check("mulai: compact topmost", ex_style(hwnd(self.compact)) & WS_EX_TOPMOST)
        style = ex_style(hwnd(self.overlay))
        wanted = WS_EX_TOPMOST | WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        self.check("mulai: overlay transparent, layered, topmost, no-activate",
                   style & wanted == wanted, hex(style))
        self.check("mulai: compact di dalam layar",
                   self.compact.screen().availableGeometry().contains(self.compact.frameGeometry()))
        self.invariants("mulai")
        self.shot(self.compact, "05-compact")

        # Klik tembus ke proses lain
        ratio = self.compact.screen().devicePixelRatio()
        rect = physical_to_logical(
            bbox_to_physical(OBS_WEBCAM[0].target.bbox, fake_window_rect()), QPoint(0, 0), ratio
        )
        self.start_target(rect)
        yield 2500
        self.check("target: proses target siap", "ready" in self.target_events, self.target_events)
        self.check("target: compact tetap terlihat di atas target", self.compact.isVisible()
                   and ex_style(hwnd(self.compact)) & WS_EX_TOPMOST)
        self.check("target: highlight tetap ada", self.overlay.isVisible())
        self.target_events.clear()
        inside = rect.center()
        edge = QPoint(rect.x() + 1, rect.center().y())  # di garis highlight
        click(inside)
        yield 300
        click(edge)
        yield 300
        click(inside, right=True)
        yield 300
        wheel(inside)
        yield 600
        events = list(self.target_events)
        self.check("tembus: klik kiri di dalam kotak", events.count("press LeftButton") >= 2, events)
        self.check("tembus: klik kanan", "press RightButton" in events, events)
        self.check("tembus: scroll", any(e.startswith("wheel") for e in events), events)
        self.check("tembus: highlight tetap setelah klik", self.overlay.isVisible())
        self.check("tembus: fokus pindah ke target, bukan Kaelo",
                   foreground() not in (hwnd(self.compact), hwnd(self.overlay)))

        # Compact tetap bisa diklik saat aplikasi lain aktif
        click(self.center(self.compact.pause_button))
        yield 600
        self.check("jeda dari luar fokus: state PAUSED", self.controller.state.value == "paused",
                   self.controller.state)
        self.invariants("jeda")
        click(self.center(self.compact.pause_button))
        yield 600
        self.check("lanjutkan: highlight kembali", self.overlay.isVisible())
        key(VK_ESCAPE)
        yield 600
        self.check("Esc: menjeda", self.controller.state.value == "paused", self.controller.state)
        self.invariants("Esc")
        click(self.center(self.compact.pause_button))
        yield 600
        stop_tree(self.target)
        yield 800

        # Drag lewat title bar
        before = self.compact.frameGeometry().topLeft()
        self.drag(self.title_bar_point(self.compact), QPoint(-250, 60))
        yield 800
        moved = self.compact.frameGeometry().topLeft() - before
        self.check("drag: compact pindah sesuai tarikan",
                   abs(moved.x() + 250) <= 3 and abs(moved.y() - 60) <= 3, moved)
        dragged = self.compact.frameGeometry().topLeft()

        # Perbesar
        click(self.center(self.compact.expand_button))
        yield 1200
        self.check("perbesar: main tampil, compact hilang",
                   self.main.isVisible() and not self.compact.isVisible())
        self.expect_foreground("perbesar", self.main)
        self.check("perbesar: Panduan terjeda", self.main.demo_label.text() == "Panduan terjeda",
                   self.main.demo_label.text())
        self.check("perbesar: percakapan utuh",
                   len(self.session.current.messages) == messages_before,
                   len(self.session.current.messages))
        self.invariants("perbesar")
        self.shot(self.main, "06-main-paused")

        # Kembali ke panduan
        click(self.center(self.main.guide_button))
        yield 1200
        self.check("kembali: tanpa dialog izin", not dialog.isVisible())
        self.check("kembali: compact di posisi drag", self.compact.frameGeometry().topLeft() == dragged,
                   (self.compact.frameGeometry().topLeft(), dragged))
        self.expect_foreground("kembali", self.compact)
        self.invariants("kembali")

        # X pada compact
        click(self.title_bar_point(self.compact, from_right=20))
        yield 1200
        self.check("X compact: main kembali, aplikasi jalan",
                   self.main.isVisible() and not self.compact.isVisible())
        self.check("X compact: sesi berakhir", not self.controller.is_active, self.controller.state)
        self.expect_foreground("X compact", self.main)
        self.invariants("X compact")

        # Izin lewat keyboard saja. Sejak D-017 izin diingat, jadi dicabut dulu lewat
        # Pengaturan supaya dialog izin muncul lagi.
        self.main.settings.revoke_button.click()
        click(self.center(self.main.guide_button))
        yield 800
        self.check("keyboard: izin dicabut, ditanya lagi", dialog.needs_consent)
        self.check("keyboard: centang kosong lagi", not dialog.agree.isChecked())
        self.check("keyboard: fokus awal di centang", dialog.agree.hasFocus())
        key(VK_SPACE)
        yield 200
        key(VK_RETURN)
        yield 1200
        self.check("keyboard: Spasi lalu Enter memulai panduan", self.compact.isVisible())
        self.invariants("keyboard")
        click(self.center(self.compact.end_button))
        yield 1000
        self.check("Akhiri: kembali ke main", self.main.isVisible() and not self.compact.isVisible())
        self.invariants("Akhiri")

        # Siklus berulang dengan klik asli
        for cycle in range(CYCLES):
            click(self.center(self.main.guide_button))
            yield 700
            click(dialog.agree.mapToGlobal(QPoint(9, dialog.agree.height() // 2)))
            yield 150
            click(self.center(dialog.start_button))
            yield 900
            ok = self.compact.isVisible() and self.overlay.isVisible()
            click(self.center(self.compact.expand_button))
            yield 900
            ok = ok and self.main.isVisible() and not self.overlay.isVisible()
            click(self.center(self.main.guide_button))
            yield 900
            ok = ok and self.compact.isVisible() and self.overlay.isVisible()
            ok = ok and foreground() == hwnd(self.compact)
            click(self.title_bar_point(self.compact, from_right=20))
            yield 900
            ok = ok and self.main.isVisible() and not self.overlay.isVisible()
            ok = ok and foreground() == hwnd(self.main) and len(taskbar_windows(self.pid)) == 1
            self.check(f"siklus {cycle + 1}: mulai, perbesar, kembali, X", ok)

        # Langkah demo dengan klik asli (CP4)
        click(self.center(self.main.guide_button))
        yield 700
        click(dialog.agree.mapToGlobal(QPoint(9, dialog.agree.height() // 2)))
        yield 150
        click(self.center(dialog.start_button))
        yield 1000
        first = self.overlay.geometry()
        for _ in range(2):
            click(self.center(self.compact.next_button))
            yield 500
        step = self.controller.step
        self.check("lanjut: pindah ke langkah 3", step is not None and step.number == 3)
        self.check("lanjut: highlight ikut pindah", self.overlay.isVisible()
                   and self.overlay.geometry() != first)
        self.check("lanjut: fokus tetap di compact", foreground() == hwnd(self.compact))
        click(self.center(self.compact.back_button))
        yield 500
        self.check("kembali: langkah 2", self.controller.step.number == 2)
        click(self.center(self.compact.restart_button))
        yield 500
        self.check("ulangi: langkah 1 tanpa izin ulang",
                   self.controller.step.number == 1 and not dialog.isVisible())
        for _ in range(6):
            click(self.center(self.compact.next_button))
            yield 450
        self.check("selesai: ringkasan di compact, highlight hilang",
                   self.controller.state.value == "completed" and not self.overlay.isVisible()
                   and self.compact.step_title.text() == "Demo selesai")
        self.shot(self.compact, "07-completed")
        click(self.center(self.compact.next_button))
        yield 1000
        last = self.session.current.messages[-1].text if self.session.current else ""
        self.check("selesai: kembali ke main dengan ringkasan",
                   self.main.isVisible() and "6 dari 6" in last, last)
        self.invariants("selesai")

        # X pada main menutup aplikasi
        click(self.title_bar_point(self.main, from_right=20))
        yield 3000
        self.check("X main: aplikasi seharusnya sudah keluar", False, "masih berjalan")
        self.app.exit(3)


def fake_window_rect():
    """Jendela target palsu di kiri layar, piksel fisik. Compact ada di kanan."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QGuiApplication

    screen = QGuiApplication.primaryScreen()
    ratio, area = screen.devicePixelRatio(), screen.availableGeometry()
    return QRect(0, 0, round(area.width() * ratio * 0.6), round(area.height() * ratio))


def run() -> int:
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtGui import QGuiApplication

    import kaelo.main as entry
    from kaelo.screen.win32 import Win32Windows
    from kaelo.screen.windows import TargetWindow, WindowState

    # Uji alur jendela tidak bergantung pada OBS. Capture asli diuji di qa_capture.py.
    Win32Windows.find_targets = lambda self: [TargetWindow(1, 1, "OBS uji")]
    # Target palsu tidak punya jendela, jadi pelacak CP6 dianggap selalu di Kaelo. Perilaku
    # pindah aplikasi diuji dengan jendela sungguhan di qa_tracking.py.
    Win32Windows.foreground_process_id = lambda self: os.getpid()
    Win32Windows.inspect = lambda self, target: WindowState(
        None, fake_window_rect(), QPoint(0, 0), QGuiApplication.primaryScreen().devicePixelRatio()
    )

    original = entry._open_kaelo
    holder: dict = {}

    def wrapped(app):
        owned, leave = original(app)
        coordinator, _bubble, overlay, compact, main, controller, session = owned
        driver = Driver(app, (coordinator, overlay, compact, main, controller, session))
        holder["driver"] = driver
        steps = driver.steps()

        def advance() -> None:
            try:
                delay = next(steps)
            except StopIteration:
                return
            except Exception as error:  # laporkan, jangan menggantung
                driver.check("harness error", False, repr(error))
                app.exit(4)
                return
            QTimer.singleShot(delay, advance)

        QTimer.singleShot(0, advance)
        return owned, leave

    entry._open_kaelo = wrapped
    started = time.monotonic()
    code = entry.main()
    driver = holder["driver"]
    driver.check("keluar: exit code 0", code == 0, code)
    if driver.target:
        stop_tree(driver.target)
    passed = sum(r["ok"] for r in driver.results)
    summary = {"passed": passed, "total": len(driver.results), "seconds": round(time.monotonic() - started),
               "results": driver.results}
    (OUT / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TOTAL {passed}/{len(driver.results)}", flush=True)
    return 0 if passed == len(driver.results) else 1


if __name__ == "__main__":
    raise SystemExit(run())
