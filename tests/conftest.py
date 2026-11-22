"""Setup bersama untuk test UI tanpa menampilkan jendela."""

import os
from collections.abc import Iterator
from pathlib import Path

# Harus diset sebelum QApplication dibuat.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
# Test tidak boleh memakai Gemini sungguhan dari .env pemilik: tanpa biaya, tanpa jaringan.
# Environment menimpa .env (config.load_settings), dan subprocess ikut mewarisinya.
os.environ["KAELO_PROVIDER"] = "mock"
os.environ["GEMINI_API_KEY"] = ""
# Platform offscreen tidak memuat font Windows sendiri. Tanpa ini ukuran teks salah.
os.environ.setdefault(
    "QT_QPA_FONTDIR", str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts")
)

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    yield app
