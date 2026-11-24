"""Uji jendela asli CP3: deteksi jendela target dan capture tanpa jendela Kaelo.

Pemakaian dari folder project, saat PC tidak dipakai (jendela uji muncul sekitar 20 detik):

    $env:PYTHONPATH = "src"; python tools/qa/qa_capture.py debug/capture
    $env:PYTHONPATH = "src"; python tools/qa/qa_capture.py debug/capture --obs

Tanpa --obs, target adalah jendela berwarna polos di proses lain, jadi isi gambar bisa
diperiksa per piksel. Dengan --obs, target adalah OBS yang sedang terbuka. Isi gambar OBS
tidak disimpan: hanya ukuran dan jumlah piksel berwarna Kaelo yang dihitung.
"""

import ctypes
import json
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QRect, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

OUT = Path(sys.argv[1])
USE_OBS = "--obs" in sys.argv
TARGET_SCRIPT = Path(__file__).with_name("qa_target.py")
TARGET_TITLE = "QA capture target"
COVER_TITLE = "QA capture cover"
TARGET_COLOR = QColor("#00C800")

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.MoveWindow.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                              ctypes.c_int, wintypes.BOOL)
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
user32.GetWindowDisplayAffinity.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
SW_MINIMIZE, SW_RESTORE = 6, 9

results: list[dict] = []


def check(name: str, ok: object, detail: object = "") -> None:
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)


def spawn(x: int, y: int, w: int, h: int, title: str, color: str) -> subprocess.Popen:
    process = subprocess.Popen(
        [sys.executable, str(TARGET_SCRIPT), str(x), str(y), str(w), str(h), title, color],
        stdout=subprocess.PIPE, text=True,
    )
    process.stdout.readline()
    return process


def stop_tree(process: subprocess.Popen) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)


def wait(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def share(image: QImage, color: QColor, area: QRect | None = None, tolerance: int = 24) -> float:
    area = area or image.rect()
    step = 3  # cukup rapat untuk area besar, tetap cepat
    hits = total = 0
    for y in range(area.top(), area.bottom() + 1, step):
        for x in range(area.left(), area.right() + 1, step):
            pixel = image.pixelColor(x, y)
            total += 1
            if (abs(pixel.red() - color.red()) <= tolerance
                    and abs(pixel.green() - color.green()) <= tolerance
                    and abs(pixel.blue() - color.blue()) <= tolerance):
                hits += 1
    return hits / max(1, total)


def affinity(handle: int) -> int:
    value = wintypes.DWORD()
    user32.GetWindowDisplayAffinity(handle, ctypes.byref(value))
    return value.value


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])

    from kaelo.screen.capture import (
        CaptureFailure,
        CaptureService,
        MssGrabber,
        Snapshot,
    )
    from kaelo.screen.win32 import DisplayAffinityShield, Win32Windows
    from kaelo.screen.windows import Problem
    from kaelo.tutor.demo_replies import DemoResponder
    from kaelo.tutor.session import ConversationSession
    from kaelo.ui.compact_window import CompactWindow
    from kaelo.ui.overlay_window import OverlayWindow
    from kaelo.ui.theme import HIGHLIGHT, install_theme

    install_theme(app)
    ratio = app.primaryScreen().devicePixelRatio()
    names = ("obs64.exe",) if USE_OBS else ("python.exe",)
    windows = Win32Windows(process_names=names)
    service = CaptureService(windows, MssGrabber(), DisplayAffinityShield())
    spawned: list[subprocess.Popen] = []

    if not USE_OBS:
        spawned.append(spawn(150, 120, 900, 560, TARGET_TITLE, TARGET_COLOR.name()))
        wait(app, 1.0)
    found = windows.find_targets()
    if not USE_OBS:
        found = [t for t in found if t.title == TARGET_TITLE]
    check("deteksi: tepat satu jendela target", len(found) == 1, len(found))
    if not found:
        for process in spawned:
            stop_tree(process)
        return 1
    target = found[0]
    state = windows.inspect(target)
    check("deteksi: target bisa dipakai", state.usable, state.problem)
    check("deteksi: skala monitor terbaca", abs(state.scale - ratio) < 0.01, (state.scale, ratio))

    # Jendela Kaelo menutupi sebagian target, seperti saat panduan berjalan.
    session = ConversationSession()
    compact = CompactWindow(session, DemoResponder(session))
    overlay = OverlayWindow()
    rect = state.rect
    logical = QRect(round(rect.x() / ratio), round(rect.y() / ratio),
                    round(rect.width() / ratio), round(rect.height() / ratio))
    compact.show()
    compact.move(logical.x() + logical.width() - 200, logical.y() + 60)
    overlay.show_highlight(QRect(logical.x() + 80, logical.y() + 120, 220, 110), "DEMO: uji capture")
    wait(app, 0.8)
    kaelo = [int(compact.winId()), int(overlay.winId())]
    covered = windows.inspect(target)
    check("Kaelo di atas target tidak dihitung menutupi", covered.usable, covered.problem)

    durations = []
    snapshot = None
    for _ in range(10):
        started = time.perf_counter()
        snapshot = service.capture(target, kaelo)
        durations.append((time.perf_counter() - started) * 1000)
    check("capture: berhasil", isinstance(snapshot, Snapshot), snapshot)
    if isinstance(snapshot, Snapshot):
        image = snapshot.image
        check("capture: ukuran sama dengan jendela", image.size() == state.rect.size(),
              (image.size(), state.rect.size()))
        black = share(image, QColor("#000000"), tolerance=8)
        # Preview OBS dirender D3D. Gambar hitam berarti capture tidak melihat isinya.
        check("capture: tidak hitam", black < 0.9, f"{black:.2f} hitam")
        orange = share(image, QColor(HIGHLIGHT), tolerance=30)
        check("capture: highlight Kaelo tidak ikut", orange < 0.001, f"{orange:.4f}")
        if not USE_OBS:
            client = image.rect().adjusted(8, round(40 * ratio), -8, -8)
            green = share(image, TARGET_COLOR, client)
            check("capture: isi target utuh di bawah compact dan highlight", green > 0.99,
                  f"{green:.4f}")
            image.save(str(OUT / "capture-target.png"))
    check("capture: rata-rata di bawah 100 ms", sum(durations) / len(durations) < 100,
          f"{sum(durations) / len(durations):.0f} ms, maks {max(durations):.0f} ms")
    check("capture: affinity Kaelo kembali normal",
          all(affinity(handle) == 0 for handle in kaelo), [affinity(h) for h in kaelo])
    check("capture: jendela Kaelo tetap terlihat", compact.isVisible() and overlay.isVisible())

    if USE_OBS:
        check("OBS: tidak ada yang ditulis ke disk", not any(OUT.glob("*.png")))
    else:
        handle = target.handle
        user32.MoveWindow(handle, 400, 300, 1000, 640, True)
        wait(app, 0.6)
        moved = windows.inspect(target)
        result = service.capture(target, kaelo)
        check("pindah dan resize: posisi baru terbaca",
              moved.rect.topLeft().x() > rect.x() and moved.usable, moved.rect)
        check("pindah dan resize: gambar mengikuti ukuran baru",
              isinstance(result, Snapshot) and result.image.size() == moved.rect.size())

        user32.ShowWindow(handle, SW_MINIMIZE)
        wait(app, 0.8)
        check("minimize: ditolak", service.capture(target, kaelo) is CaptureFailure.MINIMIZED)
        user32.ShowWindow(handle, SW_RESTORE)
        wait(app, 0.8)
        check("restore: bisa lagi", isinstance(service.capture(target, kaelo), Snapshot))

        cover = spawn(round(500 / ratio) + 100, round(400 / ratio) + 80, 300, 200, COVER_TITLE,
                      "#FF00FF")
        spawned.append(cover)
        wait(app, 1.0)
        state = windows.inspect(target)
        result = service.capture(target, kaelo)
        check("tertutup aplikasi lain: terdeteksi", state.problem is Problem.COVERED, state)
        check("tertutup aplikasi lain: tidak diambil", result is CaptureFailure.COVERED, result)
        stop_tree(cover)
        wait(app, 0.8)
        check("penutup pergi: bisa lagi", isinstance(service.capture(target, kaelo), Snapshot))

        user32.MoveWindow(handle, -600, 200, 900, 560, True)
        wait(app, 0.6)
        check("sebagian di luar layar: ditolak",
              service.capture(target, kaelo) is CaptureFailure.OFF_SCREEN)

        stop_tree(spawned[0])
        wait(app, 1.0)
        check("target ditutup: ditolak", service.capture(target, kaelo) is CaptureFailure.GONE)

    for process in spawned:
        stop_tree(process)
    overlay.clear_highlight()
    compact.hide()
    passed = sum(r["ok"] for r in results)
    (OUT / "results.json").write_text(
        json.dumps({"passed": passed, "total": len(results), "results": results}, indent=2,
                   ensure_ascii=False), encoding="utf-8")
    print(f"TOTAL {passed}/{len(results)}", flush=True)
    QTimer.singleShot(0, app.quit)
    app.exec()
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
