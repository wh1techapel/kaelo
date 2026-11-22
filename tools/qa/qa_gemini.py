"""Uji Gemini sungguhan (CP5.3). Memakai key di .env dan MENGHABISKAN KUOTA BERBAYAR.

Pemakaian dari folder project, hanya dengan izin pemilik:

    $env:PYTHONPATH = "src"; python tools/qa/qa_gemini.py --yes --process obs64.exe --goal "Tambah webcam"

- Mengambil gambar satu jendela (proses pilihan) dan mengirim satu permintaan per `--steps`.
- Key tidak pernah dicetak. Gambar tidak disimpan, kecuali `--save` yang menulis gambar
  bertanda kotak ke debug/ (tidak ikut Git) supaya ketepatan kotak bisa dicek mata.
"""

import argparse
import sys
import time
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="setuju memakai kuota Gemini")
    parser.add_argument("--process", default="obs64.exe")
    parser.add_argument("--goal", default="Bantu aku tambahkan webcam")
    parser.add_argument("--steps", type=int, default=1)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if not args.yes:
        print("Tambahkan --yes untuk menyetujui pemakaian kuota Gemini.")
        return 2

    app = QApplication(sys.argv[:1])  # noqa: F841  (Per-Monitor DPI aware sebelum Win32)

    from kaelo.ai.gemini_provider import GeminiProvider, encode_for_ai
    from kaelo.ai.provider import AIError, Feedback, GuidanceRequest
    from kaelo.config import REQUEST_TIMEOUT_S, load_settings
    from kaelo.screen.capture import CaptureService, DisplayAffinityShield, MssGrabber
    from kaelo.screen.coordinates import bbox_to_physical
    from kaelo.screen.windows import Win32Windows

    settings = load_settings()
    if not settings.gemini_api_key:
        print("GEMINI_API_KEY di .env kosong.")
        return 2
    print(f"Model: {settings.gemini_model}")
    windows = Win32Windows(process_names=(args.process,))
    targets = windows.find_targets()
    if not targets:
        print(f"Tidak ada jendela {args.process} yang terbuka.")
        return 2
    target = targets[0]
    capture = CaptureService(windows, MssGrabber(), DisplayAffinityShield())
    gemini = GeminiProvider(settings.gemini_api_key, settings.gemini_model, REQUEST_TIMEOUT_S)

    history: list[str] = []
    for number in range(1, args.steps + 1):
        snapshot = capture.capture(target, [])
        if not hasattr(snapshot, "image"):
            print(f"Capture ditolak: {snapshot}")
            return 1
        image, size = encode_for_ai(snapshot.image)
        request = GuidanceRequest(
            goal=args.goal,
            app_name=target.process_name,
            step_number=number,
            feedback=Feedback.START if number == 1 else Feedback.RECHECK,
            previous_instructions=tuple(history),
            image=image,
            image_size=size,
        )
        started = time.perf_counter()
        try:
            result = gemini.analyze(request)
        except AIError as error:
            print(f"Langkah {number}: GAGAL {error.kind}")
            return 1
        elapsed = (time.perf_counter() - started) * 1000
        history.append(result.instruction)
        box = result.target.bbox if result.target else None
        print(f"Langkah {number}: {result.status} dalam {elapsed:.0f} ms, gambar {size[0]}x{size[1]}, "
              f"{len(image) // 1024} KB")
        print(f"  Instruksi : {result.instruction}")
        print(f"  Alasan    : {result.why}")
        print(f"  Kotak     : {box} ({result.target.label if result.target else '-'})")
        if args.save and result.target is not None:
            marked = snapshot.image.copy()
            rect = bbox_to_physical(result.target.bbox, QRect(0, 0, marked.width(), marked.height()))
            painter = QPainter(marked)
            painter.setPen(QPen(QColor("#FF6A00"), 6, Qt.PenStyle.SolidLine))
            painter.drawRect(rect)
            painter.end()
            out = Path("debug/gemini")
            out.mkdir(parents=True, exist_ok=True)
            marked.save(str(out / f"langkah-{number}.png"))
            print(f"  Disimpan  : {out / f'langkah-{number}.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
