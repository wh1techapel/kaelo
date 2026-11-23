"""Uji alur otomatis sungguhan (R.4): Kaelo asli, Gemini asli, aplikasi asli. MEMAKAI KUOTA.

    $env:PYTHONPATH = "src"
    python tools/qa/qa_auto.py --yes --goal "Gimana cara pause lagu di Spotify?" debug/auto

- Aplikasinya harus sudah terbuka. Kaelo dibangun persis seperti `python -m kaelo.main`.
- Izin disimpan di folder sementara (KAELO_STATE_DIR), bukan di %APPDATA% pemilik, dan
  sudah diberikan sebelum mulai, jadi yang diuji adalah alur tanpa dialog.
- Tujuan diketik lewat API composer, bukan keyboard. Merebut fokus sekitar 15 detik.
- `--save` menyimpan tangkapan seluruh monitor ke folder keluaran (tidak ikut Git):
  saat berpikir dan saat lingkaran tampil. Isinya layar pemilik, jangan dibagikan.
- Hanya satu langkah: memakai 1 permintaan, 2 bila server sibuk.
"""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--yes", action="store_true", help="setuju memakai kuota Gemini")
    parser.add_argument("--goal", default="Gimana cara pause lagu di Spotify?")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if not args.yes:
        print("Tambahkan --yes untuk menyetujui pemakaian kuota Gemini.")
        return 2
    os.environ["KAELO_STATE_DIR"] = tempfile.mkdtemp(prefix="kaelo-qa-")

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from kaelo.config import load_settings
    from kaelo.main import _open_kaelo
    from kaelo.tutor.consent_store import FileConsent, consent_scope
    from kaelo.tutor.controller import State
    from kaelo.ui.theme import install_theme

    settings = load_settings()
    if not settings.uses_ai:
        print("Gemini tidak aktif di .env.")
        return 2
    FileConsent().grant(consent_scope("gemini", settings.gemini_paid))
    install_theme(app)
    owned, leave = _open_kaelo(app)
    main_window, coordinator = owned[4], owned[0]
    controller, compact, overlay = owned[5], owned[3], owned[2]
    args.out.mkdir(parents=True, exist_ok=True)

    def grab(name: str) -> None:
        if not args.save:
            return
        import mss
        import mss.tools

        with mss.MSS() as shooter:
            shot = shooter.grab(shooter.monitors[1])
            mss.tools.to_png(shot.rgb, shot.size, output=str(args.out / f"{name}.png"))

    QTest.qWait(600)
    main_window.composer.prefill(args.goal)
    main_window.composer.send_button.click()
    started = time.monotonic()
    stages: list[str] = []
    verbs: set[str] = set()
    grabbed_thinking = False
    while time.monotonic() - started < 45:
        QTest.qWait(50)
        stage = compact.thinking.stage
        if stage and (not stages or stages[-1] != stage):
            stages.append(stage)
        if compact.thinking.is_running:
            verbs.add(compact.thinking.verb)
            if not grabbed_thinking and time.monotonic() - started > 1.5:
                grab("1-berpikir")
                grabbed_thinking = True
        if controller.state in (State.WAITING_FOR_USER, State.ERROR, State.COMPLETED):
            break
    QTest.qWait(700)
    grab("2-langkah")
    messages = [m.text for m in main_window.session.current.messages]
    step = controller.step
    report = {
        "state": str(controller.state),
        "seconds": round(time.monotonic() - started, 1),
        "target": controller.target.process_name if controller.target else None,
        "consent_dialog_shown": coordinator.consent.isVisible(),
        "compact_visible": compact.isVisible(),
        "main_visible": main_window.isVisible(),
        "ring_visible": overlay.isVisible(),
        "ring_label": overlay.label_text,
        "stages": stages,
        "verbs_seen": sorted(verbs),
        "chat": messages,
        "instruction": step.instruction if step else None,
        "footer": compact.privacy_status.text(),
        "error": compact.status_label.text() if controller.state is State.ERROR else "",
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    leave()
    from shiboken6 import delete

    for item in owned:
        delete(item)
    ok = (
        report["state"] == "waiting_for_user"
        and not report["consent_dialog_shown"]
        and report["compact_visible"]
        and not report["main_visible"]
        and len(stages) >= 2
    )
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
