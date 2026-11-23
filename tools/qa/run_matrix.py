"""Jalankan qa_matrix.py untuk tiap resolusi, skala, dan tema (offscreen, tanpa jendela).

Pemakaian dari folder project: python tools/qa/run_matrix.py debug/matrix
Hasil: PNG tiap keadaan dan ringkasan PASS/FAIL. Folder debug/ tidak masuk Git.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RESOLUTIONS = ((1366, 768), (1920, 1080), (2560, 1440))
SCALES = (1, 1.25, 1.5)
THEMES = ("ember", "hc")
TASKBAR = 48  # px logis, dikurangkan dari tinggi layar
HERE = Path(__file__).resolve().parent


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "debug/matrix")
    out.mkdir(parents=True, exist_ok=True)
    # Path relatif: tanda ':' pada drive Windows memutus parameter platform Qt.
    config = Path("debug/qa-screen.json")
    config.parent.mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONPATH="src", KAELO_PROVIDER="mock")  # tanpa biaya Gemini
    env["QT_QPA_FONTDIR"] = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts")
    env["QT_QPA_PLATFORM"] = f"offscreen:configfile={config.as_posix()}"

    for width, height in RESOLUTIONS:
        for scale in SCALES:
            screen = {
                "name": "qa", "x": 0, "y": 0, "logicalDpi": 96, "dpr": scale,
                "width": round(width / scale), "height": round(height / scale) - TASKBAR,
            }
            config.write_text(json.dumps({"screens": [screen]}), encoding="utf-8")
            for theme in THEMES:
                label = f"{width}x{height}@{scale}"
                # Folder izin sendiri tiap run: izin tidak ke %APPDATA% dan tidak terbawa,
                # supaya setiap konfigurasi melihat dialog izin pertama kali.
                env["KAELO_STATE_DIR"] = tempfile.mkdtemp(prefix="kaelo-matrix-")
                subprocess.run(
                    [sys.executable, str(HERE / "qa_matrix.py"), str(out), theme, label],
                    env=env, check=True,
                )
    config.unlink()

    results = [
        item for path in sorted(out.glob("*.json"))
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]
    passed = sum(item["ok"] for item in results)
    for item in results:
        if not item["ok"]:
            print("FAIL", item["name"], item["detail"])
    print(f"TOTAL {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
