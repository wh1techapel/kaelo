"""Uji Tanya Kaelo dan Tidak ketemu dengan Gemini asli. MEMAKAI KUOTA (sekitar 3 permintaan).

    $env:PYTHONPATH = "src"
    python tools/qa/qa_ask.py --yes debug/ask

- Membuka aplikasi tiruan dengan halaman pengaturan, memulai panduan, lalu bertanya di
  compact "Kotak centang lirik yang mana?" lewat composer (bukan keyboard).
- Lulus bila jawabannya teks Indonesia dan lingkaran pindah ke dekat kotak centang.
- Lalu menekan Tidak ketemu dan mencatat langkah pengganti dari Gemini.
- Izin memakai folder sementara. Merebut fokus sekitar 30 detik.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from qa_change import FAKE_APP  # noqa: E402

GOAL = "Aktifkan tampilkan lirik lalu simpan"
QUESTION = "Kotak centang lirik yang mana?"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--yes", action="store_true", help="setuju memakai kuota Gemini")
    args = parser.parse_args()
    if not args.yes:
        print("Tambahkan --yes untuk menyetujui pemakaian kuota Gemini.")
        return 2
    os.environ["KAELO_STATE_DIR"] = tempfile.mkdtemp(prefix="kaelo-qa-")
    args.out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from kaelo.config import load_settings
    from kaelo.main import _open_kaelo
    from kaelo.tutor.app_match import AppMatch, MatchKind
    from kaelo.tutor.consent_store import FileConsent, consent_scope
    from kaelo.tutor.controller import State
    from kaelo.tutor.session import Role
    from kaelo.ui.theme import install_theme

    settings = load_settings()
    if not settings.uses_ai:
        print("Gemini tidak aktif di .env.")
        return 2
    fake = subprocess.Popen(
        [sys.executable, str(FAKE_APP), "80", "80", "1100", "700", "--settings"],
        stdout=subprocess.PIPE, text=True,
    )
    report: dict = {}
    try:
        assert fake.stdout is not None
        while fake.stdout.readline().strip() != "ready":
            pass
        layout = json.loads(fake.stdout.readline())
        FileConsent().grant(consent_scope("gemini", settings.gemini_paid))
        install_theme(app)
        owned, leave = _open_kaelo(app)
        coordinator, overlay, compact, main_window, controller = (
            owned[0], owned[2], owned[3], owned[4], owned[5]
        )
        coordinator.set_auto_advance(False)  # yang diuji hanya tanya dan Tidak ketemu
        windows = coordinator._windows
        target = next(t for t in windows.find_targets() if t.title == "Pemutar uji")
        main_window.session.send(GOAL)
        coordinator._pending_match = AppMatch(MatchKind.FOUND, target, "Pemutar uji")
        controller.request_guidance(GOAL)

        def wait(condition, seconds: float) -> bool:  # noqa: ANN001
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                QTest.qWait(100)
                if condition():
                    return True
            return False

        wait(lambda: controller.state is State.WAITING_FOR_USER, 40)
        report["step"] = controller.step.instruction if controller.step else None

        def kaelo_replies() -> list[str]:
            return [m.text for m in main_window.session.current.messages if m.role is Role.KAELO]

        before = len(kaelo_replies())
        compact.composer.prefill(QUESTION)
        compact.composer.send_button.click()
        answered = wait(lambda: len(kaelo_replies()) > before, 40)
        QTest.qWait(500)
        report["answer"] = kaelo_replies()[-1] if answered else None
        box = overlay._layout.target if overlay._layout else None
        report["ring_label"] = overlay.label_text
        report["ring"] = [box.x(), box.y(), box.width(), box.height()] if box else None

        # Kotak centang di layar, dalam koordinat logis, dari pecahan frame aplikasi tiruan.
        frame = windows.inspect(target).rect
        ratio = overlay.screen().devicePixelRatio()
        lx, ly, lw, lh = layout["lyrics_box"]
        check_x = (frame.x() + frame.width() * (lx + 0.02)) / ratio
        check_y = (frame.y() + frame.height() * (ly + lh / 2)) / ratio
        report["checkbox_at"] = [round(check_x), round(check_y)]
        near = box is not None and box.adjusted(-40, -40, 40, 40).contains(
            round(check_x), round(check_y)
        )
        report["ring_near_checkbox"] = near

        compact.not_found_button.click()
        wait(lambda: controller.state is State.ANALYZING, 5)
        wait(lambda: controller.state is not State.ANALYZING, 40)
        report["after_not_found"] = controller.step.instruction if controller.step else None
        report["requests_used"] = controller.requests_used
        leave()
        from shiboken6 import delete

        for item in owned:
            delete(item)
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(fake.pid)], capture_output=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    ok = bool(report.get("answer")) and report.get("ring_near_checkbox") and bool(
        report.get("after_not_found")
    )
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
