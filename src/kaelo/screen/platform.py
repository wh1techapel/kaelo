"""Memilih lapisan layar sesuai sistem operasi: Windows (Win32 dan MSS) atau macOS (Quartz).

Modul sistem operasi di-import di dalam fungsi, karena `win32.py` memanggil DLL Windows
saat di-import dan `mac.py` butuh pyobjc yang hanya terpasang di Mac.
"""

import sys
from dataclasses import dataclass

from kaelo.screen.capture import CaptureShield, Grabber
from kaelo.screen.windows import WindowSystem


class UnsupportedPlatform(RuntimeError):
    """Kaelo hanya mendukung Windows dan macOS."""


@dataclass(frozen=True)
class ScreenPlatform:
    windows: WindowSystem
    grabber: Grabber
    shield: CaptureShield


def create_screen_platform(platform: str = sys.platform) -> ScreenPlatform:
    if platform == "win32":
        from kaelo.screen.capture import MssGrabber
        from kaelo.screen.win32 import DisplayAffinityShield, Win32Windows

        return ScreenPlatform(Win32Windows(), MssGrabber(), DisplayAffinityShield())
    if platform == "darwin":
        from kaelo.screen.mac import MacWindowGrabber, MacWindows, NoShield

        return ScreenPlatform(MacWindows(), MacWindowGrabber(), NoShield())
    raise UnsupportedPlatform(f"Sistem operasi {platform} belum didukung")
