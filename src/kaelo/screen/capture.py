"""Gambar jendela target, hanya di memori (CP3, PRD §5 dan §11).

Jendela Kaelo dikecualikan dari capture hanya selama gambar diambil, lewat
`SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`. Di luar itu Kaelo tetap terlihat di
rekaman layar pengguna. Gambar tidak pernah ditulis ke disk oleh modul ini.
"""

import ctypes
import logging
import time
from collections.abc import Sequence
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

import mss
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QImage

from kaelo.screen.windows import Problem, TargetWindow, WindowSystem

logger = logging.getLogger("kaelo")


class CaptureFailure(StrEnum):
    """Alasan gambar tidak diambil. Nilai Problem dipakai ulang supaya satu daftar pesan."""

    GONE = Problem.GONE
    MINIMIZED = Problem.MINIMIZED
    HIDDEN = Problem.HIDDEN
    OFF_SCREEN = Problem.OFF_SCREEN
    COVERED = Problem.COVERED
    NO_SESSION = "no_session"
    CANNOT_EXCLUDE = "cannot_exclude"  # Windows lama: Kaelo bisa ikut terekam
    FAILED = "failed"


@dataclass(frozen=True)
class Snapshot:
    """Metadata transform PRD §7.3. Koordinat dalam piksel fisik layar."""

    image: QImage
    rect: QRect  # original_rect: posisi jendela target saat diambil
    screen_origin: QPoint
    scale: float  # dpi_scale monitor target
    taken_at: datetime


class Grabber(Protocol):
    def grab(self, rect: QRect) -> QImage: ...


class CaptureShield(Protocol):
    """Menyembunyikan jendela Kaelo dari capture tanpa menyembunyikannya dari mata."""

    def exclude(self, handles: Sequence[int]) -> bool: ...

    def restore(self, handles: Sequence[int]) -> None: ...


class CaptureService:
    def __init__(self, windows: WindowSystem, grabber: Grabber, shield: CaptureShield) -> None:
        self._windows = windows
        self._grabber = grabber
        self._shield = shield

    @property
    def grabber(self) -> Grabber:
        """Dipakai juga oleh pengawas perubahan (CP7), supaya test tidak pernah memotret layar."""
        return self._grabber

    def capture(
        self, target: TargetWindow | None, kaelo_windows: Sequence[int]
    ) -> Snapshot | CaptureFailure:
        if target is None:
            return CaptureFailure.NO_SESSION
        state = self._windows.inspect(target)
        if state.problem is not None:
            logger.info("Capture ditolak: %s", state.problem)
            return CaptureFailure(state.problem)

        started = time.perf_counter()
        try:
            if not self._shield.exclude(kaelo_windows):
                logger.warning("Capture ditolak: jendela Kaelo tidak bisa dikecualikan")
                return CaptureFailure.CANNOT_EXCLUDE
            image = self._grabber.grab(state.rect)
        except Exception as error:  # MSS memakai GDI, yang bisa gagal saat layar terkunci
            logger.warning("Capture gagal: %s", type(error).__name__)
            return CaptureFailure.FAILED
        finally:
            self._shield.restore(kaelo_windows)

        if image.isNull() or image.size() != state.rect.size():
            logger.warning("Capture gagal: ukuran gambar tidak sesuai")
            return CaptureFailure.FAILED
        # Hanya ukuran dan durasi. Isi gambar dan judul jendela tidak masuk log (NFR-02).
        logger.info(
            "Capture %dx%d dalam %.0f ms",
            image.width(),
            image.height(),
            (time.perf_counter() - started) * 1000,
        )
        return Snapshot(image, state.rect, state.screen_origin, state.scale, datetime.now())


class MssGrabber:
    """Wilayah layar fisik ke QImage. Satu instance MSS per capture, karena MSS terikat thread."""

    def grab(self, rect: QRect) -> QImage:
        region = {
            "left": rect.x(),
            "top": rect.y(),
            "width": rect.width(),
            "height": rect.height(),
        }
        with mss.MSS() as screen:
            shot = screen.grab(region)
            # MSS memberi BGRA, yang sama dengan Format_RGB32 di little-endian.
            image = QImage(shot.bgra, shot.width, shot.height, QImage.Format.Format_RGB32)
            return image.copy()  # lepas dari buffer MSS sebelum dibebaskan


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.SetWindowDisplayAffinity.argtypes = (wintypes.HWND, wintypes.DWORD)
_WDA_NONE = 0x0
_WDA_EXCLUDEFROMCAPTURE = 0x11


class DisplayAffinityShield:
    """Butuh Windows 10 2004 atau lebih baru. Gagal berarti capture tidak boleh lanjut."""

    def exclude(self, handles: Sequence[int]) -> bool:
        return all(
            _user32.SetWindowDisplayAffinity(handle, _WDA_EXCLUDEFROMCAPTURE) for handle in handles
        )

    def restore(self, handles: Sequence[int]) -> None:
        for handle in handles:
            _user32.SetWindowDisplayAffinity(handle, _WDA_NONE)
