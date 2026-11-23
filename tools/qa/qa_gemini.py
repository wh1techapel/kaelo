"""Uji Gemini sungguhan (CP5.3, R.1). Memakai key di .env dan MENGHABISKAN KUOTA.

Pemakaian dari folder project, hanya dengan izin pemilik:

    $env:PYTHONPATH = "src"
    python tools/qa/qa_gemini.py --yes --process Spotify.exe --goal "Jeda lagunya" `
        --config gemini-3.5-flash-lite:minimal --config gemini-3.5-flash-lite:low --save

- Gambar jendela diambil SEKALI per tujuan, lalu dikirim ke setiap `--config`
  (model:thinking). Jadi perbandingan adil: semua model melihat gambar yang sama.
- Jumlah permintaan = tujuan x config x `--runs`. Dicetak sebelum mulai.
- Key tidak pernah dicetak. Gambar tidak disimpan, kecuali `--save` yang menulis gambar
  asli dan gambar bertanda ke debug/gemini/ (tidak ikut Git) supaya bisa dicek mata.
- `--steps` lama tetap ada: beberapa langkah berturut-turut dengan satu config.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication

OUT = Path("debug/gemini")


def parse_config(text: str, default_model: str) -> tuple[str, str, bool]:
    """model:thinking[:ultra]"""
    model, _, rest = text.partition(":")
    thinking, _, detail = rest.partition(":")
    return model or default_model, thinking, detail == "ultra"


def mark(image, bbox, label: str):
    from kaelo.screen.coordinates import bbox_to_physical

    marked = image.copy()
    rect = bbox_to_physical(bbox, QRect(0, 0, marked.width(), marked.height()))
    painter = QPainter(marked)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#FF6A00"), 4))
    painter.drawRect(rect)
    painter.drawEllipse(QRectF(rect).adjusted(-14, -14, 14, 14))
    font = QFont("Segoe UI", 14)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#FF6A00"))
    painter.drawText(rect.x(), max(20, rect.y() - 22), label[:60])
    painter.end()
    return marked


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="setuju memakai kuota Gemini")
    parser.add_argument("--process", default="obs64.exe")
    parser.add_argument("--goal", action="append", help="boleh berkali-kali")
    parser.add_argument("--config", action="append", help="model:thinking, boleh berkali-kali")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--steps", type=int, default=1)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--tag", default="run")
    parser.add_argument("--clicked", action="store_true",
                        help="langkah ke-2 dst seperti pengguna menekan Sudah kuklik")
    args = parser.parse_args()
    goals = args.goal or ["Bantu aku tambahkan webcam"]

    app = QApplication(sys.argv[:1])  # noqa: F841  (Per-Monitor DPI aware sebelum Win32)

    from kaelo.ai.gemini_provider import GeminiProvider, encode_for_ai
    from kaelo.ai.provider import AIError, Feedback, GuidanceRequest
    from kaelo.config import REQUEST_TIMEOUT_S, load_settings
    from kaelo.screen.capture import CaptureService, DisplayAffinityShield, MssGrabber
    from kaelo.screen.windows import Win32Windows

    settings = load_settings()
    configs = [parse_config(c, settings.gemini_model) for c in args.config or [""]]
    total = len(goals) * len(configs) * max(args.runs, args.steps)
    print(f"Permintaan yang akan dipakai: {total}")
    if not args.yes:
        print("Tambahkan --yes untuk menyetujui pemakaian kuota Gemini.")
        return 2
    if not settings.gemini_api_key:
        print("GEMINI_API_KEY di .env kosong.")
        return 2

    windows = Win32Windows(process_names=(args.process,))
    targets = windows.find_targets()
    if not targets:
        print(f"Tidak ada jendela {args.process} yang terbuka.")
        return 2
    target = targets[0]
    windows.activate(target)
    time.sleep(0.4)
    capture = CaptureService(windows, MssGrabber(), DisplayAffinityShield())
    out = OUT / args.tag
    if args.save:
        out.mkdir(parents=True, exist_ok=True)

    results = []
    for goal_index, goal in enumerate(goals, start=1):
        # Notifikasi atau jendela lain bisa muncul di antara tujuan. Coba sampai 3 kali.
        for _attempt in range(3):
            windows.activate(target)
            time.sleep(0.6)
            snapshot = capture.capture(target, [])
            if hasattr(snapshot, "image"):
                break
            print(f"Capture ditolak ({snapshot}), coba lagi")
        if not hasattr(snapshot, "image"):
            print(f"Capture ditolak: {snapshot}")
            return 1
        image, size = encode_for_ai(snapshot.image)
        if args.save:
            snapshot.image.save(str(out / f"g{goal_index}-asli.png"))
        for model, thinking, ultra in configs:
            gemini = GeminiProvider(
                settings.gemini_api_key, model, REQUEST_TIMEOUT_S,
                thinking_level=thinking, ultra_image=ultra,
            )
            tag = f"{model}:{thinking or '-'}{':ultra' if ultra else ''}"
            history: list[str] = []
            expected = ""
            for run in range(1, max(args.runs, args.steps) + 1):
                number = run if args.steps > 1 else 1
                request = GuidanceRequest(
                    goal=goal,
                    app_name=target.process_name,
                    step_number=number,
                    feedback=Feedback.START if number == 1 else (
                        Feedback.CLICKED if args.clicked else Feedback.RECHECK),
                    previous_instructions=tuple(history),
                    last_expected=expected,
                    image=image,
                    image_size=size,
                )
                started = time.perf_counter()
                try:
                    result = gemini.analyze(request)
                except AIError as error:
                    print(f"[g{goal_index} {tag} #{run}] GAGAL {error.kind}")
                    results.append({"goal": goal, "config": tag, "run": run,
                                    "error": str(error.kind)})
                    continue
                elapsed = (time.perf_counter() - started) * 1000
                if args.steps > 1:
                    history.append(result.instruction)
                    expected = result.expected_observation
                box = result.target.bbox if result.target else None
                label = result.target.label if result.target else "-"
                print(f"[g{goal_index} {tag} #{run}] {result.status} "
                      f"{elapsed:.0f} ms | {result.instruction} | {label} | {box}")
                entry = {"goal": goal, "config": tag, "run": run,
                         "status": str(result.status), "ms": round(elapsed),
                         "instruction": result.instruction, "why": result.why,
                         "label": label, "bbox": box}
                if args.save and result.target is not None:
                    name = f"g{goal_index}-{tag.replace(':', '-')}-{run}.png"
                    mark(snapshot.image, result.target.bbox, label).save(str(out / name))
                    entry["image"] = name
                results.append(entry)
    if args.save:
        (out / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
        print(f"Hasil: {out / 'results.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
