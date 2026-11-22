"""Uji jendela asli CP6: highlight mengikuti jendela target dan hilang di aplikasi lain.

Pemakaian dari folder project, saat PC tidak dipakai (jendela uji merebut fokus ~20 detik):

    $env:PYTHONPATH = "src"; python tools/qa/qa_tracking.py debug/tracking

Target dan "aplikasi lain" adalah jendela Qt di proses lain. Panduan memakai mock, jadi
tidak ada gambar yang dikirim ke mana pun. Klik memakai SendInput, seperti di qa_realwin.py.
"""

import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

os.environ["KAELO_PROVIDER"] = "mock"

from PySide6.QtCore import QPoint, QRect  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "debug/tracking")
TARGET_SCRIPT = Path(__file__).with_name("qa_target.py")
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.MoveWindow.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                              ctypes.c_int, wintypes.BOOL)
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
results: list[dict] = []


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def click_physical(x: int, y: int) -> None:
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    ax, ay = round((x - vx) * 65535 / (vw - 1)), round((y - vy) * 65535 / (vh - 1))
    events = []
    for flags in (0x1 | 0x8000 | 0x4000, 0x2, 0x4):
        item = INPUT(type=0)
        item.u.mi = MOUSEINPUT(ax if flags & 0x8000 else 0, ay if flags & 0x8000 else 0, 0,
                               flags, 0, 0)
        events.append(item)
    array = (INPUT * 3)(*events)
    user32.SendInput(3, array, ctypes.sizeof(INPUT))


def click_logical(point: QPoint, ratio: float) -> None:
    click_physical(round(point.x() * ratio), round(point.y() * ratio))


def check(name: str, ok: object, detail: object = "") -> None:
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)


def wait(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def spawn(x: int, y: int, w: int, h: int, title: str, color: str) -> subprocess.Popen:
    process = subprocess.Popen(
        [sys.executable, str(TARGET_SCRIPT), str(x), str(y), str(w), str(h), title, color],
        stdout=subprocess.PIPE, text=True,
    )
    process.stdout.readline()
    return process


def stop_tree(process: subprocess.Popen) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])

    from kaelo.screen.capture import CaptureService, DisplayAffinityShield, MssGrabber
    from kaelo.screen.windows import Win32Windows
    from kaelo.tutor.controller import GuidanceController, State
    from kaelo.tutor.demo_replies import DemoResponder
    from kaelo.tutor.session import ConversationSession
    from kaelo.ui.compact_window import CompactWindow
    from kaelo.ui.main_window import MainWindow
    from kaelo.ui.overlay_window import OverlayWindow
    from kaelo.ui.theme import install_theme
    from kaelo.ui.window_coordinator import WindowCoordinator

    install_theme(app)
    ratio = app.primaryScreen().devicePixelRatio()
    spawned = [
        spawn(80, 80, 900, 600, "QA tracking target", "#2B3A55"),
        spawn(1000, 150, 300, 300, "QA tracking other", "#553A2B"),  # tidak tertutup target
    ]
    wait(app, 1.2)
    windows = Win32Windows(process_names=("python.exe",))
    found = {t.title: t for t in windows.find_targets()}
    target, other = found.get("QA tracking target"), found.get("QA tracking other")
    check("dua jendela uji terdeteksi", target and other, sorted(found))
    if not (target and other):
        for process in spawned:
            stop_tree(process)
        return 1

    session = ConversationSession()
    responder = DemoResponder(session)
    controller = GuidanceController()
    main_window = MainWindow(session, responder)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    coordinator = WindowCoordinator(
        main_window, compact, overlay, controller,
        windows=windows,
        capture=CaptureService(windows, MssGrabber(), DisplayAffinityShield()),
        leave=lambda: None,
    )
    main_window.show_centered()
    wait(app, 0.8)
    # Seperti pengguna: klik Kaelo dulu. Windows hanya mengizinkan Kaelo memindah fokus
    # tepat setelah pengguna memakai Kaelo.
    click_logical(main_window.geometry().center(), ratio)
    wait(app, 0.4)
    controller.request_guidance("Uji pelacakan")
    coordinator.consent.hide()
    controller.grant_consent(target)
    wait(app, 1.0)

    fg = user32.GetForegroundWindow()
    check("mulai: Kaelo membawa target ke depan", fg == target.handle, (fg, target.handle))
    check("mulai: highlight tampil", overlay.isVisible() and controller.state is State.WAITING_FOR_USER)
    target_logical = QRect(*(round(v / ratio) for v in (
        windows.inspect(target).rect.x(), windows.inspect(target).rect.y(),
        windows.inspect(target).rect.width(), windows.inspect(target).rect.height())))
    check("mulai: kotak di dalam jendela target",
          target_logical.contains(overlay._layout.target), (overlay._layout.target, target_logical))
    check("mulai: compact tampil", compact.isVisible())

    # Pindah ke aplikasi lain dengan klik asli di jendela "other".
    other_rect = windows.inspect(other).rect
    click_physical(other_rect.center().x(), other_rect.center().y())
    wait(app, 0.8)
    check("pindah aplikasi: highlight hilang", not overlay.isVisible())
    check("pindah aplikasi: compact mengecil jadi bola",
          not compact.isVisible() and coordinator.bubble.isVisible())
    check("pindah aplikasi: panduan tetap berjalan", controller.state is State.WAITING_FOR_USER)
    coordinator.bubble.grab().save(str(OUT / "bubble.png"))

    # Klik bola Kaelo.
    bubble_center = coordinator.bubble.geometry().center()
    click_logical(bubble_center, ratio)
    wait(app, 0.8)
    fg = user32.GetForegroundWindow()
    check("klik bola: target di depan lagi", fg == target.handle, (fg, target.handle))
    check("klik bola: compact dan highlight kembali",
          compact.isVisible() and overlay.isVisible() and not coordinator.bubble.isVisible())

    # Geser jendela target.
    before = QRect(overlay._layout.target)
    # MoveWindow memakai batas jendela penuh, termasuk border transparan, bukan batas DWM.
    outer = wintypes.RECT()
    user32.GetWindowRect(target.handle, ctypes.byref(outer))
    user32.MoveWindow(target.handle, outer.left + 150, outer.top + 90,
                      outer.right - outer.left, outer.bottom - outer.top, True)
    wait(app, 0.6)
    after = overlay._layout.target
    moved = (after.x() - before.x(), after.y() - before.y())
    expected = (round(150 / ratio), round(90 / ratio))
    check("geser: highlight ikut", abs(moved[0] - expected[0]) <= 2 and abs(moved[1] - expected[1]) <= 2,
          (moved, expected))

    # Minimize lalu restore.
    user32.ShowWindow(target.handle, 6)
    wait(app, 0.8)
    check("minimize: highlight hilang, bola tampil",
          not overlay.isVisible() and coordinator.bubble.isVisible())
    user32.ShowWindow(target.handle, 9)
    wait(app, 0.8)
    check("restore: kembali seperti semula",
          overlay.isVisible() and compact.isVisible() and not coordinator.bubble.isVisible())

    # Tutup aplikasi target.
    stop_tree(spawned[0])
    wait(app, 1.2)
    check("target ditutup: panduan terjeda dengan alasan",
          controller.state is State.PAUSED and compact.isVisible()
          and "ditutup" in compact.status_label.text(), compact.status_label.text())
    check("target ditutup: tidak ada highlight", not overlay.isVisible())

    coordinator.shutdown()
    for process in spawned:
        stop_tree(process)
    passed = sum(r["ok"] for r in results)
    (OUT / "results.json").write_text(json.dumps(
        {"passed": passed, "total": len(results), "results": results}, indent=2, ensure_ascii=False),
        encoding="utf-8")
    print(f"TOTAL {passed}/{len(results)}", flush=True)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
