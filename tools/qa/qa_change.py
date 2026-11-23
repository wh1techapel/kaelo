"""Uji detektor perubahan CP7 di jendela asli. Tanpa AI, tanpa biaya, gambar hanya di memori.

    $env:PYTHONPATH = "src"
    python tools/qa/qa_change.py

Tanpa argumen, alat ini membuka aplikasi tiruan bergaya pemutar musik gelap
(qa_fake_app.py) di proses lain: daftar dengan hover tipis, video yang terus berganti warna,
jam, menu gelap, dan tombol play kecil. Sampel diambil seperti Kaelo, sekali per detik.

| Tahap | Harus |
|---|---|
| Diam, animasi dan jam berjalan | tidak terdeteksi |
| Hover di daftar tanpa klik | dicatat (hover tipis seharusnya tidak terdeteksi) |
| Klik Menu, menu gelap terbuka | terdeteksi |
| Klik play dengan area fokus | terdeteksi |
| Klik play tanpa area fokus | dicatat (ikon kecil memang butuh area fokus) |

Merebut fokus dan menggerakkan kursor sekitar 40 detik.
"""

import ctypes
import json
import random
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.WinDLL("user32", use_last_error=True)
FAKE_APP = Path(__file__).with_name("qa_fake_app.py")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "debug/change")


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def mouse(x: int, y: int, click: bool) -> None:
    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    vw, vh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    ax, ay = round((x - vx) * 65535 / (vw - 1)), round((y - vy) * 65535 / (vh - 1))
    flags_list = [0x1 | 0x8000 | 0x4000] + ([0x2, 0x4] if click else [])
    events = []
    for flags in flags_list:
        item = INPUT(type=0)
        absolute = flags & 0x8000
        item.u.mi = MOUSEINPUT(ax if absolute else 0, ay if absolute else 0, 0, flags, 0, 0)
        events.append(item)
    array = (INPUT * len(events))(*events)
    user32.SendInput(len(events), array, ctypes.sizeof(INPUT))


def main() -> int:
    from PySide6.QtCore import QRect
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])  # noqa: F841  (Per-Monitor DPI aware sebelum Win32)
    from kaelo.screen.capture import MssGrabber
    from kaelo.screen.change_watcher import ChangeWatcher, SampleRequest
    from kaelo.screen.windows import Win32Windows

    OUT.mkdir(parents=True, exist_ok=True)
    fake = subprocess.Popen(
        [sys.executable, str(FAKE_APP), "120", "120", "1100", "700", "--settings"],
        stdout=subprocess.PIPE, text=True,
    )
    try:
        assert fake.stdout is not None
        while fake.stdout.readline().strip() != "ready":
            pass
        layout = json.loads(fake.stdout.readline())
        windows = Win32Windows()
        # Python venv adalah launcher, jadi PID jendelanya berbeda. Cari lewat judul.
        target = next(t for t in windows.find_targets() if t.title == "Pemutar uji")
        windows.activate(target)
        QTest.qWait(800)
        rect = windows.inspect(target).rect

        def at(fraction: list[float]) -> tuple[int, int]:
            return (rect.x() + round(rect.width() * fraction[0]),
                    rect.y() + round(rect.height() * fraction[1]))

        def focus_of(key: str) -> QRect:
            box = layout[key]
            return QRect(round(rect.width() * box[0]), round(rect.height() * box[1]),
                         round(rect.width() * box[2]), round(rect.height() * box[3]))

        play_focus = focus_of("play_box")
        watcher = ChangeWatcher(windows, MssGrabber(), threaded=False)
        events: list[str] = []
        watcher.changed.connect(lambda: events.append("changed"))
        results: dict[str, dict] = {}
        skipped: list[str] = []

        def run(name: str, action=None, focus: QRect | None = None, samples: int = 7) -> bool:  # noqa: ANN001
            events.clear()
            windows.activate(target)
            QTest.qWait(300)

            def source() -> SampleRequest | None:
                # Seperti Kaelo: hanya saat jendela uji di depan dan tidak tertutup jendela lain.
                state = windows.inspect(target)
                if windows.foreground_process_id() != target.process_id or state.problem:
                    skipped.append(name)
                    return None
                return SampleRequest(rect, (), focus)

            watcher.arm(source)
            watcher._timer.stop()  # hanya sampel manual di bawah, supaya urutannya pasti
            verdicts = []
            for index in range(samples):
                if action is not None and index == 2:
                    action()
                # Jeda diacak seperti ChangeWatcher, supaya animasi tidak selalu sefase.
                if not index:
                    QTest.qWait(450)
                elif watcher.last_verdict == "settling":
                    QTest.qWait(random.randint(350, 750))  # konfirmasi, seperti ChangeWatcher
                else:
                    QTest.qWait(random.randint(750, 1250))
                idle = windows.idle_ms()
                watcher._tick()
                verdicts.append(f"{watcher.last_verdict}:{len(watcher.last_cells)}c:{idle // 1000}s")
                previous = watcher._detector.previous
                if previous is not None:
                    slug = name.split()[0] + name.split()[-1]
                    previous.image.save(str(OUT / f"{slug}-{index}.png"))
                    if previous.focus is not None:
                        previous.focus.save(str(OUT / f"{slug}-{index}-fokus.png"))
                if events:
                    break
            results[name] = {"verdicts": verdicts, "changed": bool(events),
                             "skipped": skipped.count(name)}
            print(f"{name:<26} {'TERDETEKSI' if events else '-':<11} {verdicts}"
                  f" lewati={skipped.count(name)}")
            return bool(events)

        def hover() -> None:
            x, y = at(layout["row"])
            for step in range(4):
                mouse(x, y + step * 45, False)
                QTest.qWait(120)

        def close_menu() -> None:
            mouse(*at(layout["empty"]), True)
            QTest.qWait(500)

        quiet = not run("diam (animasi berjalan)")
        hovered = run("hover tanpa klik", hover)
        mouse(*at(layout["empty"]), False)
        menu = run("klik menu", lambda: mouse(*at(layout["menu"]), True))
        close_menu()
        play = run("klik play, area fokus", lambda: mouse(*at(layout["play"]), True), play_focus)
        play_plain = run("klik play, tanpa fokus", lambda: mouse(*at(layout["play"]), True))
        hover_target = run("hover target Simpan", lambda: mouse(*at(layout["save"]), False),
                           focus_of("save_box"))
        mouse(*at(layout["empty"]), False)
        tick_box = run("centang lirik, fokus", lambda: mouse(*at(layout["lyrics"]), True),
                       focus_of("lyrics_box"))
        saved = run("klik Simpan, fokus", lambda: mouse(*at(layout["save"]), True),
                    focus_of("save_box"))
    finally:
        # Launcher venv punya proses anak: tutup seluruh pohonnya.
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(fake.pid)], capture_output=True)
        fake.wait(5)

    ok = quiet and menu and play and tick_box and saved and not hovered and not hover_target
    results["ringkasan"] = {"ok": ok, "play_tanpa_fokus": play_plain}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("PASS" if ok else "FAIL", f"(play tanpa fokus: {play_plain})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
