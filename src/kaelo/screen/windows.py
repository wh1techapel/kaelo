"""Daftar dan keadaan jendela target (CP3, umum sejak CP4).

Pengguna boleh memilih jendela aplikasi apa pun (D-014). Judul jendela hanya dibaca untuk
ditampilkan di dialog izin, tidak pernah di-log atau dikirim. Jendela Kaelo tidak ikut.

Semua koordinat di sini adalah piksel fisik layar. Qt membuat proses Kaelo
Per-Monitor DPI Aware V2, jadi Win32 dan MSS memakai satuan yang sama.
"""

import ctypes
import os
from collections.abc import Iterable
from ctypes import wintypes
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from PySide6.QtCore import QPoint, QRect

BASE_DPI = 96
# Jendela shell yang selalu ada tapi bukan aplikasi: desktop dan host latar UWP.
SHELL_CLASSES = frozenset({"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"})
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


# Win32

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi")
_shcore = ctypes.WinDLL("shcore")

_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

_user32.EnumWindows.argtypes = (_ENUM_PROC, wintypes.LPARAM)
_user32.GetWindow.argtypes = (wintypes.HWND, wintypes.UINT)
_user32.GetWindow.restype = wintypes.HWND
_user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
_user32.GetWindowLongW.restype = ctypes.c_long
_user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
_user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
_user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_user32.IsWindow.argtypes = (wintypes.HWND,)
_user32.IsWindowVisible.argtypes = (wintypes.HWND,)
_user32.IsIconic.argtypes = (wintypes.HWND,)
_user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
_user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
_user32.MonitorFromRect.argtypes = (ctypes.POINTER(wintypes.RECT), wintypes.DWORD)
_user32.MonitorFromRect.restype = wintypes.HMONITOR
_user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
_kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = (
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
_kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
_dwmapi.DwmGetWindowAttribute.argtypes = (
    wintypes.HWND,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
)
_shcore.GetDpiForMonitor.argtypes = (
    wintypes.HMONITOR,
    ctypes.c_int,
    ctypes.POINTER(wintypes.UINT),
    ctypes.POINTER(wintypes.UINT),
)

_GW_OWNER = 4
_GW_HWNDPREV = 3
_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x80
_WS_EX_TRANSPARENT = 0x20
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_DWMWA_CLOAKED = 14
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_MONITOR_DEFAULTTONULL = 0
_SW_RESTORE = 9
_MDT_EFFECTIVE_DPI = 0


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


_user32.GetLastInputInfo.argtypes = (ctypes.POINTER(_LastInputInfo),)
_kernel32.GetTickCount.restype = wintypes.DWORD


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _to_qrect(rect: wintypes.RECT) -> QRect:
    return QRect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


class Win32Windows:
    """WindowSystem asli. `own_process` adalah Kaelo, yang tidak ikut daftar dan tidak menutupi.

    `process_names` membatasi daftar ke proses tertentu, dipakai alat uji. None berarti
    semua aplikasi.
    """

    def __init__(
        self,
        process_names: Iterable[str] | None = None,
        own_process: int | None = None,
    ) -> None:
        self._names = None if process_names is None else {n.lower() for n in process_names}
        self._own_process = os.getpid() if own_process is None else own_process

    def find_targets(self) -> list[TargetWindow]:
        """Urut dari jendela paling atas, jadi aplikasi yang terakhir dipakai muncul pertama."""
        found: list[TargetWindow] = []

        @_ENUM_PROC
        def visit(handle: int, _: int) -> bool:
            if not handle or not self._is_app_window(handle):
                return True
            process_id = _process_id(handle)
            if process_id == self._own_process or _class_name(handle) in SHELL_CLASSES:
                return True
            name = _process_name(process_id)
            if not name or (self._names is not None and name not in self._names):
                return True
            title = _window_text(handle)
            if title:
                found.append(TargetWindow(int(handle), process_id, title, name))
            return True

        _user32.EnumWindows(visit, 0)
        return found

    def inspect(self, target: TargetWindow) -> WindowState:
        handle = target.handle
        # Handle bisa dipakai ulang Windows untuk jendela lain setelah aplikasinya ditutup.
        if (
            not _user32.IsWindow(handle)
            or _process_id(handle) != target.process_id
            or _process_name(target.process_id) != target.process_name
        ):
            return WindowState(Problem.GONE)
        if _user32.IsIconic(handle):
            return WindowState(Problem.MINIMIZED)
        if not _user32.IsWindowVisible(handle) or _is_cloaked(handle):
            return WindowState(Problem.HIDDEN)

        rect = _frame_rect(handle)
        monitor = _monitor_of(rect)
        if rect.isEmpty() or monitor is None:
            return WindowState(Problem.OFF_SCREEN, rect)
        bounds, scale = monitor
        fitted = fit_to_monitor(rect, bounds)
        if fitted is None:
            return WindowState(Problem.OFF_SCREEN, rect, bounds.topLeft(), scale)
        rect = fitted

        covering = self._count_covering(handle, target.process_id, rect)
        problem = Problem.COVERED if covering else None
        return WindowState(problem, rect, bounds.topLeft(), scale, covering)

    def foreground_process_id(self) -> int:
        """Proses pemilik jendela yang sedang dipakai pengguna. 0 jika tidak ada."""
        handle = _user32.GetForegroundWindow()
        return _process_id(handle) if handle else 0

    def idle_ms(self) -> int:
        """Milidetik sejak input terakhir pengguna di sesi Windows ini (CP7).

        Hanya waktunya. Tidak ada isi, tombol, atau posisi, dan tidak memakai hook. Dipakai
        untuk membedakan tampilan yang berubah karena pengguna dari animasi saat diam.
        """
        info = _LastInputInfo(ctypes.sizeof(_LastInputInfo), 0)
        if not _user32.GetLastInputInfo(ctypes.byref(info)):
            return 0  # tidak diketahui: anggap baru saja ada input, deteksi tetap berjalan
        return (_kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF  # tahan wrap 49 hari

    def window_title(self, target: TargetWindow) -> str:
        """Judul jendela sekarang, hanya untuk pemeriksaan lokal (CP9). Tidak dikirim, tidak di-log."""
        return _window_text(target.handle)

    def window_rect(self, handle: int) -> QRect:
        """Posisi jendela dalam piksel fisik. Dipakai untuk menutup jendela Kaelo sendiri."""
        return _frame_rect(handle)

    def activate(self, target: TargetWindow) -> bool:
        """Bawa jendela target ke depan, seperti pengguna mengkliknya di taskbar.

        Windows hanya mengizinkan ini saat Kaelo sedang dipakai, yaitu tepat setelah
        pengguna menekan tombol Kaelo. Kaelo tidak mengklik apa pun di jendela itu.
        """
        if self.inspect(target).problem is Problem.GONE:
            return False
        if _user32.IsIconic(target.handle):
            _user32.ShowWindow(target.handle, _SW_RESTORE)
        return bool(_user32.SetForegroundWindow(target.handle))

    def _is_app_window(self, handle: int) -> bool:
        """Jendela utama yang muncul di taskbar, bukan menu, tooltip, atau dialog anak."""
        if not _user32.IsWindowVisible(handle) or _is_cloaked(handle):
            return False
        if _user32.GetWindow(handle, _GW_OWNER):
            return False
        return not _ex_style(handle) & _WS_EX_TOOLWINDOW

    def _count_covering(self, handle: int, process_id: int, rect: QRect) -> int:
        """Jendela proses lain yang berada di atas target dan memotong wilayahnya."""
        count = 0
        above = _user32.GetWindow(handle, _GW_HWNDPREV)
        while above:
            if self._covers(above, process_id, rect):
                count += 1
            above = _user32.GetWindow(above, _GW_HWNDPREV)
        return count

    def _covers(self, handle: int, target_process: int, rect: QRect) -> bool:
        if not _user32.IsWindowVisible(handle) or _is_cloaked(handle):
            return False
        owner = _process_id(handle)
        # Menu dan dialog OBS sendiri adalah bagian dari yang dipandu. Kaelo dikecualikan
        # dari capture lewat display affinity.
        if owner in (target_process, self._own_process):
            return False
        # Jendela tembus klik milik aplikasi lain (misalnya overlay game) dilewati.
        # Batas ini dicatat di docs/TESTING.md.
        if _ex_style(handle) & _WS_EX_TRANSPARENT:
            return False
        return covers(_frame_rect(handle), rect)


def _ex_style(handle: int) -> int:
    return _user32.GetWindowLongW(handle, _GWL_EXSTYLE) & 0xFFFFFFFF


def _process_id(handle: int) -> int:
    process_id = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
    return process_id.value


def _process_name(process_id: int) -> str:
    process = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not _kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            return ""
        return os.path.basename(buffer.value).lower()
    finally:
        _kernel32.CloseHandle(process)


def _class_name(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(handle, buffer, 256)
    return buffer.value


def _window_text(handle: int) -> str:
    length = _user32.GetWindowTextLengthW(handle)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    _user32.GetWindowTextW(handle, buffer, length + 1)
    return buffer.value


def _is_cloaked(handle: int) -> bool:
    cloaked = wintypes.DWORD()
    result = _dwmapi.DwmGetWindowAttribute(
        handle, _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
    )
    return result == 0 and bool(cloaked.value)


def _frame_rect(handle: int) -> QRect:
    """Batas yang terlihat, tanpa border resize transparan Windows 10/11."""
    rect = wintypes.RECT()
    result = _dwmapi.DwmGetWindowAttribute(
        handle, _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
    )
    if result != 0:
        _user32.GetWindowRect(handle, ctypes.byref(rect))
    return _to_qrect(rect)


def _monitor_of(rect: QRect) -> tuple[QRect, float] | None:
    """Monitor yang memuat bagian terbesar `rect`, beserta skalanya."""
    win_rect = wintypes.RECT(rect.x(), rect.y(), rect.x() + rect.width(), rect.y() + rect.height())
    monitor = _user32.MonitorFromRect(ctypes.byref(win_rect), _MONITOR_DEFAULTTONULL)
    if not monitor:
        return None
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(info)
    if not _user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    dpi_x, dpi_y = wintypes.UINT(), wintypes.UINT()
    if _shcore.GetDpiForMonitor(monitor, _MDT_EFFECTIVE_DPI, ctypes.byref(dpi_x), ctypes.byref(dpi_y)):
        dpi_x.value = BASE_DPI
    return _to_qrect(info.rcMonitor), dpi_x.value / BASE_DPI
