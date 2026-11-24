"""Setup bersama untuk test UI tanpa menampilkan jendela.

Penanda (pytest.ini): `windows` untuk test yang memanggil API Windows, `mac` untuk test yang
memanggil pyobjc. Keduanya otomatis dilewati di sistem lain. Sisanya jalan di keduanya.
"""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

# Harus diset sebelum QApplication dibuat.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
# Test tidak boleh memakai Gemini sungguhan dari .env pemilik: tanpa biaya, tanpa jaringan.
# Environment menimpa .env (config.load_settings), dan subprocess ikut mewarisinya.
os.environ["KAELO_PROVIDER"] = "mock"
os.environ["GEMINI_API_KEY"] = ""
# Izin sekali (R.4) disimpan di folder sementara, bukan di %APPDATA% pemilik.
import tempfile  # noqa: E402

os.environ["KAELO_STATE_DIR"] = tempfile.mkdtemp(prefix="kaelo-test-")
# Platform offscreen di Windows tidak memuat font Windows sendiri. Tanpa ini ukuran teks
# salah. Di macOS offscreen memakai font sistem, jadi tidak perlu.
if sys.platform == "win32":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts")
    )

import pytest
from PySide6.QtWidgets import QApplication


PLATFORM_MARKERS = {"windows": "win32", "mac": "darwin"}


def pytest_runtest_setup(item: pytest.Item) -> None:
    for marker, platform in PLATFORM_MARKERS.items():
        if item.get_closest_marker(marker) and sys.platform != platform:
            pytest.skip(f"butuh {marker}")


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    yield app
