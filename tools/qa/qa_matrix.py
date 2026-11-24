"""Matriks resolusi dan skala CP2-R.6 (offscreen). Satu proses per konfigurasi layar.

Dipanggil oleh run_matrix.py, yang mengatur layar lewat QT_QPA_PLATFORM.
argv: out_dir theme(ember|hc) label
"""

import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

OUT = Path(sys.argv[1])
THEME = sys.argv[2]
LABEL = sys.argv[3]
results = []


def check(name, ok, detail=""):
    results.append({"name": f"{LABEL} {THEME}: {name}", "ok": bool(ok), "detail": str(detail)})


def settle(app, n=8):
    for _ in range(n):
        app.processEvents()


def fully_visible(widget):
    if not widget.isVisible():
        return False
    window = widget.window()
    rect = QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())
    return window.rect().contains(rect) and widget.visibleRegion().boundingRect().size() == widget.size()


def fake_obs_and_capture():
    """Matriks offscreen tidak punya OBS. Gambar sintetis menggantikan capture asli."""
    from datetime import datetime

    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QImage

    from kaelo.screen.capture import CaptureService, Snapshot
    from kaelo.screen.win32 import Win32Windows
    from kaelo.screen.windows import TargetWindow, WindowState

    Win32Windows.find_targets = lambda self: [
        TargetWindow(1, 1, "OBS 32.1.2 - Profil: Untitled - Adegan: Untitled")
    ]

    def inspect(self, target):
        # Jendela palsu seluas kiri dua pertiga layar, dalam piksel fisik.
        screen = QApplication.primaryScreen()
        ratio, area = screen.devicePixelRatio(), screen.availableGeometry()
        rect = QRect(0, 0, round(area.width() * ratio * 2 / 3), round(area.height() * ratio))
        return WindowState(None, rect, QPoint(0, 0), ratio)

    Win32Windows.inspect = inspect
    # Pelacak CP6 menganggap pengguna selalu di Kaelo, supaya compact tidak mengecil.
    Win32Windows.foreground_process_id = lambda self: os.getpid()
    Win32Windows.activate = lambda self, target: True

    def capture(self, target, handles):
        image = QImage(1600, 900, QImage.Format.Format_RGB32)
        image.fill(QColor("#2B2E38"))
        return Snapshot(image, QRect(0, 0, 1600, 900), QPoint(0, 0), 1.5, datetime.now())

    CaptureService.capture = capture


def main():
    import kaelo.main as entry
    from kaelo.ui.theme import apply_theme, install_theme

    app = QApplication([])
    fake_obs_and_capture()
    entry._set_taskbar_identity()
    install_theme(app)
    if THEME == "hc":
        apply_theme(app, None)
    owned, leave = entry._open_kaelo(app)
    coordinator, _bubble, overlay, compact, main_window, controller, session = owned
    settle(app)
    area = app.primaryScreen().availableGeometry()

    check("main di dalam layar", area.contains(main_window.frameGeometry()), main_window.frameGeometry())
    chips = main_window.quick_actions.findChildren(QPushButton)
    hidden = [c.text() for c in chips if c.isVisible() and not fully_visible(c)]
    check("home: chip utuh", not hidden, hidden)
    check("home: tombol kirim utuh", fully_visible(main_window.composer.send_button))
    main_window.grab().save(str(OUT / f"{LABEL}-{THEME}-home.png"))

    main_window.composer.edit.setPlainText("Bantu aku tambah webcam di OBS")
    QTest.keyClick(main_window.composer.edit, Qt.Key.Key_Return)
    settle(app)
    check("percakapan: tombol panduan utuh", fully_visible(main_window.guide_button))

    main_window.guide_requested.emit()
    settle(app)
    dialog = coordinator.consent
    check("izin: dialog di dalam layar", area.contains(dialog.frameGeometry()), dialog.frameGeometry())
    check("izin: Batal dan Mulai utuh",
          fully_visible(dialog.cancel_button) and fully_visible(dialog.start_button))
    check("izin: fokus di centang atau isi yang bisa digulir",
          dialog.agree.hasFocus() or dialog.body.hasFocus())
    dialog.grab().save(str(OUT / f"{LABEL}-{THEME}-consent.png"))
    dialog.agree.setChecked(True)
    dialog.start_button.click()
    settle(app)

    frame = compact.frameGeometry()
    check("compact di dalam layar", area.contains(frame), frame)
    buttons = (compact.pause_button, compact.end_button, compact.expand_button,
               compact.composer.send_button)
    check("compact: semua tombol utuh", all(fully_visible(b) for b in buttons),
          [b.text() for b in buttons if not fully_visible(b)])
    check("compact: highlight tampil", overlay.isVisible())
    lit = overlay.geometry()
    check("compact: highlight dan label tidak tertutup compact", not lit.intersects(frame), (lit, frame))
    check("compact: highlight di dalam layar", app.primaryScreen().geometry().contains(lit), lit)
    compact.grab().save(str(OUT / f"{LABEL}-{THEME}-compact.png"))

    panel = compact.snapshot
    compact.conversation.ensureWidgetVisible(panel.capture_button)
    settle(app)
    check("compact: tombol Ambil contoh layar terjangkau", fully_visible(panel.capture_button))
    panel.capture_button.click()
    settle(app)
    check("capture: preview dan keterangan tampil", panel.preview.isVisible()
          and panel.preview.height() > 0 and panel.details.isVisible())
    check("capture: preview tidak lebih lebar dari compact",
          panel.preview.width() <= compact.width())
    compact.conversation.ensureWidgetVisible(panel.preview)
    settle(app)
    compact.grab().save(str(OUT / f"{LABEL}-{THEME}-capture.png"))

    compact.expand_button.click()
    settle(app)
    check("perbesar: main di dalam layar", main_window.isVisible()
          and area.contains(main_window.frameGeometry()))
    check("perbesar: Kembali dan Akhiri utuh", fully_visible(main_window.guide_button)
          and fully_visible(main_window.end_guidance_button))
    main_window.grab().save(str(OUT / f"{LABEL}-{THEME}-paused.png"))

    coordinator.shutdown()
    settle(app)
    from shiboken6 import delete

    for item in owned:
        delete(item)
    (OUT / f"{LABEL}-{THEME}.json").write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")


main()
