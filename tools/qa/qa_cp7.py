"""Uji CP7 ujung ke ujung: Kaelo asli, Gemini asli, aplikasi tiruan, klik asli. MEMAKAI KUOTA.

    $env:PYTHONPATH = "src"
    python tools/qa/qa_cp7.py --yes debug/cp7

- Membuka aplikasi tiruan (qa_fake_app.py) dan memberi Kaelo tujuan beberapa langkah:
  "Aktifkan tampilkan lirik di pengaturan lalu simpan".
- Setiap langkah, alat ini mengklik tengah lingkaran Kaelo dengan SendInput, lalu menunggu
  Kaelo lanjut SENDIRI (tanpa Sudah kuklik). Bila 8 detik tidak lanjut, langkah itu dicatat
  gagal dan Sudah kuklik ditekan supaya uji tetap berjalan.
- PRD CP7 lulus bila minimal 3 perpindahan terjadi sendiri, dan tidak ada permintaan AI saat
  diam (diukur 6 detik tanpa input setelah langkah terakhir).
- Izin memakai folder sementara. Merebut fokus dan kursor sekitar 1 menit. Sekitar 5 sampai
  8 permintaan Gemini.
- `--scripted`: tanpa Gemini dan tanpa kuota. Langkahnya tiruan dengan kotak yang tepat
  (play, centang, Simpan, Menu), jadi yang diuji hanya deteksi klik dan alurnya.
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
from qa_change import FAKE_APP, mouse  # noqa: E402

GOAL = "Aktifkan tampilkan lirik di pengaturan lalu simpan"
WAIT_AUTO_S = 8
MAX_STEPS = 7


class ScriptedSteps:
    """Pengganti Gemini untuk --scripted: kotak tepat di kontrol aplikasi tiruan."""

    is_demo = False
    needs_image = True
    supports_back = False
    label = "Langkah tiruan"

    STEPS = (
        ("play_box", "Klik tombol play di bawah."),
        ("lyrics_box", "Centang Tampilkan lirik."),
        ("save_box", "Klik Simpan."),
        ("menu_box", "Klik Menu di kanan atas."),
    )

    def __init__(self, layout: dict) -> None:
        self.layout = layout
        self.index = 0

    def analyze(self, request):  # noqa: ANN001, ANN201
        from kaelo.ai.guidance import GuidanceResult, Status, Target
        from kaelo.ai.provider import Feedback

        if request.feedback in (Feedback.CHANGED, Feedback.CLICKED) and request.step_number > 1:
            self.index += 1
        if self.index >= len(self.STEPS):
            return GuidanceResult(status=Status.COMPLETE, step_id="done", step_title="Selesai",
                                  instruction="Selesai.", expected_observation="-",
                                  verification="Semua langkah tiruan sudah diklik.")
        key, text = self.STEPS[self.index]
        x, y, w, h = self.layout[key]
        box = tuple(round(v * 1000) for v in (x, y, x + w, y + h))
        return GuidanceResult(
            status=Status.GUIDE, step_id=f"s{self.index}", step_title="Langkah",
            instruction=text, expected_observation="-",
            target=Target(method="vision_bbox", label=key, bbox=box, confidence=1.0),
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--yes", action="store_true", help="setuju memakai kuota Gemini")
    parser.add_argument("--scripted", action="store_true", help="langkah tiruan, tanpa Gemini")
    args = parser.parse_args()
    if not args.yes and not args.scripted:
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
    from kaelo.ui.theme import install_theme

    settings = load_settings()
    if not settings.uses_ai:
        print("Gemini tidak aktif di .env.")
        return 2
    extra = ["--settings"] if args.scripted else []
    fake = subprocess.Popen(
        [sys.executable, str(FAKE_APP), "80", "80", "1100", "700", *extra],
        stdout=subprocess.PIPE, text=True,
    )
    log: list[dict] = []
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
        windows = coordinator._windows
        target = next(t for t in windows.find_targets() if t.title == "Pemutar uji")
        QTest.qWait(500)
        dumped: list[int] = [0]

        def dump(first, second, request, recent) -> None:  # noqa: ANN001
            index = dumped[0]
            dumped[0] += 1
            folder = args.out / "frames"
            folder.mkdir(exist_ok=True)
            first.save(str(folder / f"{index:03d}-a.png"))
            second.save(str(folder / f"{index:03d}-b.png"))
            focus = request.focus
            meta = {"recent": recent, "generation": coordinator.changes._generation,
                    "focus": [focus.x(), focus.y(), focus.width(), focus.height()] if focus else None,
                    "masks": [[m.x(), m.y(), m.width(), m.height()] for m in request.masks]}
            (folder / f"{index:03d}.json").write_text(json.dumps(meta))

        coordinator.changes.dump = dump
        if args.scripted:
            scripted = ScriptedSteps(layout)
            controller.provider = scripted
            coordinator.worker.provider = scripted

        # Langsung ke aplikasi tiruan, seperti pengguna memilihnya di dialog.
        main_window.session.send(GOAL)
        coordinator._pending_match = AppMatch(MatchKind.FOUND, target, "Pemutar uji")
        controller.request_guidance(GOAL)

        def wait_state(states: tuple, seconds: float) -> bool:
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                QTest.qWait(100)
                if controller.state in states:
                    return True
            return False

        auto = 0
        steps = 0
        while steps < MAX_STEPS:
            if not wait_state((State.WAITING_FOR_USER, State.COMPLETED, State.ERROR), 40):
                log.append({"error": f"macet di {controller.state}"})
                break
            if controller.state is not State.WAITING_FOR_USER:
                break
            steps += 1
            step = controller.step
            entry = {"step": steps, "instruction": step.instruction if step else ""}
            layout = overlay._layout
            if layout is None:
                entry["note"] = "tanpa lingkaran, tekan Periksa lagi"
                log.append(entry)
                compact.restart_button.click()
                continue
            ratio = overlay.screen().devicePixelRatio()
            center = layout.target.center()
            QTest.qWait(1500)  # gambar awal langkah diambil dulu
            requests_before = controller.requests_used
            mouse(round(center.x() * ratio), round(center.y() * ratio), True)
            started = time.monotonic()
            moved = wait_state((State.ANALYZING,), WAIT_AUTO_S)
            changes = coordinator.changes
            entry["auto"] = moved and controller.requests_used > requests_before
            entry["watch"] = {"samples": changes.samples, "last": changes.last_verdict,
                              "cells": len(changes.last_cells), "armed": changes.armed,
                              "trace": list(changes.trace)}
            box = layout.target
            entry["target"] = [box.x(), box.y(), box.width(), box.height()]
            entry["seconds_to_detect"] = round(time.monotonic() - started, 1) if moved else None
            if entry["auto"]:
                auto += 1
            else:
                compact.next_button.click()  # cadangan
            log.append(entry)
            print(entry, flush=True)

        # Diam: tidak boleh ada permintaan AI tanpa input.
        before_idle = controller.requests_used
        QTest.qWait(6000)
        idle_requests = controller.requests_used - before_idle
        report = {
            "state": str(controller.state),
            "auto_transitions": auto,
            "requests_used": controller.requests_used,
            "requests_while_idle": idle_requests,
            "steps": log,
            "chat": [m.text for m in main_window.session.current.messages],
        }
        leave()
        from shiboken6 import delete

        for item in owned:
            delete(item)
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(fake.pid)], capture_output=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    ok = auto >= (4 if args.scripted else 3) and idle_requests == 0
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
