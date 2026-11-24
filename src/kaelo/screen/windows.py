"""Daftar dan keadaan jendela target (CP3, umum sejak CP4), tanpa API sistem operasi.

Pengguna boleh memilih jendela aplikasi apa pun (D-014). Judul jendela hanya dibaca untuk
ditampilkan di dialog izin, tidak pernah di-log atau dikirim. Jendela Kaelo tidak ikut.

Implementasinya per sistem operasi: `win32.py` dan `mac.py`, dipilih oleh `platform.py`.
Koordinat di Windows adalah piksel fisik layar. Di macOS memakai point (D-021), dengan
skala 1, karena gambar jendela juga diambil dalam point.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from PySide6.QtCore import QPoint, QRect

# Taskbar auto-hide tetap menyisakan garis 2 px di tepi layar, yang memotong OBS yang
# di-maximize. Potongan setipis ini tidak berisi konten yang bisa dibaca.
EDGE_TOLERANCE = 4


@dataclass(frozen=True)
class TargetWindow:
    """Jendela yang dipilih pengguna. Judul hanya untuk ditampilkan, tidak di-log."""

    handle: int
    process_id: int
    title: str
    process_name: str = ""


class Problem(StrEnum):
    GONE = "gone"
    MINIMIZED = "minimized"
    HIDDEN = "hidden"  # di virtual desktop lain atau disembunyikan
    OFF_SCREEN = "off_screen"
    COVERED = "covered"


@dataclass(frozen=True)
class WindowState:
    """Keadaan target saat diperiksa. `rect` kosong jika jendela tidak bisa dipakai."""

    problem: Problem | None
    rect: QRect = QRect()
    screen_origin: QPoint = QPoint()
    scale: float = 1.0
    covering: int = 0  # jumlah jendela aplikasi lain di atas target

    @property
    def usable(self) -> bool:
        return self.problem is None


def fit_to_monitor(rect: QRect, bounds: QRect) -> QRect | None:
    """Rect di dalam monitor. Lebih setipis tepi (Spotify maximize: 2561 di layar 2560)
    dipotong. Lebih jauh dari itu berarti memang di luar layar: None."""
    if bounds.contains(rect):
        return rect
    grown = bounds.adjusted(-EDGE_TOLERANCE, -EDGE_TOLERANCE, EDGE_TOLERANCE, EDGE_TOLERANCE)
    if not grown.contains(rect):
        return None
    return rect.intersected(bounds)


def covers(other: QRect, target: QRect) -> bool:
    """True jika `other` menutupi bagian target yang lebih tebal dari garis tepi."""
    overlap = other.intersected(target)
    return min(overlap.width(), overlap.height()) > EDGE_TOLERANCE


class WindowSystem(Protocol):
    def find_targets(self) -> list[TargetWindow]: ...

    def inspect(self, target: TargetWindow) -> WindowState: ...

    def foreground_process_id(self) -> int: ...

    def activate(self, target: TargetWindow) -> bool: ...

    def idle_ms(self) -> int: ...

    def window_title(self, target: TargetWindow) -> str: ...

    def window_rect(self, handle: int) -> QRect: ...
