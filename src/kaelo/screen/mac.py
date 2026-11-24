"""Jendela target dan capture di macOS 13 Ventura atau lebih baru (D-021).

Satuan: point layar global (titik nol di kiri atas layar utama, y ke bawah), sama dengan
koordinat logis Qt di Mac. `WindowState.scale` selalu 1 dan gambar diambil pada resolusi
nominal (1 piksel per point), jadi overlay, gambar, dan kotak dari AI memakai satuan yang
sama. Gambar 1x sudah cukup: Gemini menerima paling besar 1600 px per sisi.

Gambar diambil per jendela (`CGWindowListCreateImage` dengan satu ID jendela), jadi jendela
Kaelo dan overlay tidak pernah ikut. Di macOS 15.4+ jendela tidak bisa lagi disembunyikan
dari capture, jadi cara ini juga yang tetap aman nanti.

Judul jendela aplikasi lain dan isi gambarnya hanya bisa dibaca setelah izin Screen
Recording. Tanpa izin, daftar memakai nama aplikasi sebagai judul dan capture ditolak,
bukan mengirim gambar kosong.

pyobjc hanya di-import oleh `QuartzSystem` dan `MacWindowGrabber`. Sisanya logika biasa
yang diuji di Windows dengan data tiruan (tests/test_mac_screen.py).
"""

import os
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol

from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QGuiApplication, QImage

from kaelo.screen.capture import ScreenPermissionDenied
from kaelo.screen.windows import Problem, TargetWindow, WindowState, covers, fit_to_monitor

# Kunci kamus dari CGWindowListCopyWindowInfo. Nilai konstanta Quartz sama dengan namanya.
NUMBER = "kCGWindowNumber"
OWNER_PID = "kCGWindowOwnerPID"
OWNER_NAME = "kCGWindowOwnerName"
NAME = "kCGWindowName"
BOUNDS = "kCGWindowBounds"
LAYER = "kCGWindowLayer"
ALPHA = "kCGWindowAlpha"
ONSCREEN = "kCGWindowIsOnscreen"

NORMAL_LAYER = 0
DOCK_LAYER = 20  # kCGDockWindowLevel. Lapisan di bawahnya bisa menutupi jendela target
MIN_SIDE = 40  # lebih kecil dari ini bukan jendela kerja (helper, indikator, panel kosong)
# Proses sistem yang punya jendela di lapisan normal tapi bukan aplikasi.
SYSTEM_OWNERS = frozenset(
    {"Window Server", "Dock", "Control Center", "Notification Center", "SystemUIServer"}
)

Info = Mapping[str, Any]


class MacSystem(Protocol):
    """Semua yang dibaca dari macOS. Test memakai pengganti tanpa pyobjc."""

    def windows_front_to_back(self) -> Sequence[Info]: ...

    def window_info(self, window: int) -> Info | None: ...

    def windows_above(self, window: int) -> Sequence[Info]: ...

    def app_identity(self, process_id: int) -> str: ...

    def frontmost_process_id(self) -> int: ...

    def idle_seconds(self) -> float: ...

    def activate(self, process_id: int) -> bool: ...

    def screens(self) -> Sequence[QRect]: ...


class MacWindows:
    """WindowSystem untuk macOS. `handle` adalah CGWindowID dan `process_name` adalah bundle ID
    dalam huruf kecil (misalnya `com.apple.safari`), karena nama aplikasi berubah mengikuti
    bahasa sistem. Aplikasi tanpa bundle ID memakai nama file programnya.

    `app_ids` membatasi daftar ke aplikasi tertentu, dipakai alat uji.
    """

    def __init__(
        self,
        system: MacSystem | None = None,
        app_ids: Iterable[str] | None = None,
        own_process: int | None = None,
    ) -> None:
        self._system = system if system is not None else QuartzSystem()
        self._apps = None if app_ids is None else {a.lower() for a in app_ids}
        self._own_process = os.getpid() if own_process is None else own_process

    def find_targets(self) -> list[TargetWindow]:
        """Urut dari jendela paling atas, jadi aplikasi yang terakhir dipakai muncul pertama."""
        found: list[TargetWindow] = []
        for info in self._system.windows_front_to_back():
            if not _is_app_window(info):
                continue
            process_id = _number(info, OWNER_PID)
            if process_id == self._own_process or info.get(OWNER_NAME) in SYSTEM_OWNERS:
                continue
            identity = self._system.app_identity(process_id)
            if not identity or (self._apps is not None and identity not in self._apps):
                continue
            # Tanpa izin Screen Recording judulnya kosong. Nama aplikasi cukup untuk memilih.
            title = str(info.get(NAME) or info.get(OWNER_NAME) or "")
            if title:
                found.append(TargetWindow(_number(info, NUMBER), process_id, title, identity))
        return found

    def inspect(self, target: TargetWindow) -> WindowState:
        info = self._system.window_info(target.handle)
        # ID jendela bisa dipakai ulang macOS setelah aplikasinya ditutup.
        if (
            info is None
            or _number(info, OWNER_PID) != target.process_id
            or self._system.app_identity(target.process_id) != target.process_name
        ):
            return WindowState(Problem.GONE)
        if not info.get(ONSCREEN, False):
            # Diperkecil, aplikasinya disembunyikan (Cmd+H), atau di Space lain. Tanpa izin
            # Accessibility macOS tidak membedakannya, jadi satu pesan umum.
            return WindowState(Problem.HIDDEN)

        rect = _bounds(info)
        screen = _screen_of(rect, self._system.screens())
        if rect.isEmpty() or screen is None:
            return WindowState(Problem.OFF_SCREEN, rect)
        fitted = fit_to_monitor(rect, screen)
        if fitted is None:
            return WindowState(Problem.OFF_SCREEN, rect, screen.topLeft(), 1.0)

        covering = self._count_covering(target, fitted)
        problem = Problem.COVERED if covering else None
        return WindowState(problem, fitted, screen.topLeft(), 1.0, covering)

    def foreground_process_id(self) -> int:
        """Proses aplikasi yang sedang dipakai pengguna. 0 jika tidak diketahui."""
        return self._system.frontmost_process_id()

    def idle_ms(self) -> int:
        """Milidetik sejak input terakhir di sesi ini (CP7). Hanya waktunya, tanpa isi atau posisi."""
        try:
            seconds = self._system.idle_seconds()
        except Exception:
            return 0  # tidak diketahui: anggap baru saja ada input, deteksi tetap berjalan
        return max(0, int(seconds * 1000))

    def window_title(self, target: TargetWindow) -> str:
        """Judul sekarang, hanya untuk pemeriksaan lokal (CP9). Kosong tanpa izin Screen Recording."""
        info = self._system.window_info(target.handle)
        return str(info.get(NAME) or "") if info is not None else ""

    def window_rect(self, handle: int) -> QRect:
        """Posisi jendela dalam point. Jendela Kaelo sendiri tidak perlu ditutup saat mendeteksi
        perubahan, karena gambar diambil per jendela. Handle Qt (NSView) memberi rect kosong."""
        info = self._system.window_info(handle)
        return _bounds(info) if info is not None else QRect()

    def activate(self, target: TargetWindow) -> bool:
        """Bawa aplikasi target ke depan, seperti mengklik ikonnya di Dock (D-021).

        Yang dibawa aplikasinya, bukan satu jendela: memilih jendela tertentu butuh izin
        Accessibility. Jendela yang diperkecil tetap diperkecil, Kaelo memintamu membukanya.
        """
        if self.inspect(target).problem is Problem.GONE:
            return False
        return self._system.activate(target.process_id)

    def _count_covering(self, target: TargetWindow, rect: QRect) -> int:
        """Jendela aplikasi lain yang berada di atas target dan memotong wilayahnya."""
        count = 0
        for info in self._system.windows_above(target.handle):
            if _number(info, NUMBER) == target.handle:
                continue
            owner = _number(info, OWNER_PID)
            # Menu dan dialog aplikasi itu sendiri bagian dari yang dipandu. Jendela Kaelo
            # tidak ikut terekam karena gambar diambil per jendela.
            if owner in (target.process_id, self._own_process):
                continue
            layer = _number(info, LAYER)
            if not NORMAL_LAYER <= layer < DOCK_LAYER or _alpha(info) <= 0:
                continue
            if covers(_bounds(info), rect):
                count += 1
        return count


class NoShield:
    """macOS tidak perlu menyembunyikan Kaelo: gambar hanya berisi jendela target."""

    def exclude(self, handles: Sequence[int]) -> bool:
        return True

    def restore(self, handles: Sequence[int]) -> None:
        return None


class MacWindowGrabber:
    """Satu jendela ke QImage pada resolusi nominal, hanya di memori.

    Aman dipanggil dari thread latar (pengawas perubahan CP7): CoreGraphics thread-safe.
    """

    def __init__(self) -> None:
        self._asked = False

    def grab(self, rect: QRect, window: int = 0) -> QImage:
        # Tanpa izin, macOS memberi gambar tanpa isi jendela. Lebih baik gagal daripada
        # mengirim gambar kosong ke AI (M2).
        if not screen_permission_granted():
            if not self._asked:
                # Sekali per Kaelo dibuka: macOS menampilkan dialognya sendiri dan memasukkan
                # aplikasi tempat Kaelo dijalankan ke daftar Perekaman Layar.
                self._asked = True
                request_screen_permission()
            raise ScreenPermissionDenied("izin Screen Recording belum diberikan")
        import Quartz

        bounds = Quartz.CGRectMake(rect.x(), rect.y(), rect.width(), rect.height())
        if window:
            listing, relative = Quartz.kCGWindowListOptionIncludingWindow, window
        else:
            listing, relative = Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID
        options = Quartz.kCGWindowImageBoundsIgnoreFraming | Quartz.kCGWindowImageNominalResolution
        image = Quartz.CGWindowListCreateImage(bounds, listing, relative, options)
        if image is None:
            raise OSError("CGWindowListCreateImage gagal")
        return _to_qimage(image, rect.size())


def screen_permission_granted() -> bool:
    """Izin Screen Recording, tanpa memunculkan dialog. Hasilnya baru berubah setelah
    aplikasi tempat Kaelo dijalankan ditutup dan dibuka lagi."""
    import Quartz

    return bool(Quartz.CGPreflightScreenCaptureAccess())


def request_screen_permission() -> None:
    """Minta izin lewat dialog macOS. Dialog hanya muncul sekali, sesudahnya diam."""
    import Quartz

    Quartz.CGRequestScreenCaptureAccess()


def permission_host(environ: Mapping[str, str]) -> str:
    """Aplikasi yang harus dinyalakan di Perekaman Layar. Kaelo dijalankan dari terminal,
    dan macOS memberikan izin ke aplikasi terminal itu, bukan ke Python."""
    from kaelo.screen.apps import app_display_name

    bundle = environ.get("__CFBundleIdentifier", "")
    if bundle:
        return app_display_name(bundle)
    terminals = {"Apple_Terminal": "Terminal", "iTerm.app": "iTerm", "vscode": "VS Code"}
    return terminals.get(environ.get("TERM_PROGRAM", ""), "Terminal")


class QuartzSystem:
    """MacSystem asli lewat pyobjc (Quartz dan AppKit). Hanya dibuat di Mac."""

    def __init__(self) -> None:
        import AppKit
        import Quartz

        self._appkit = AppKit
        self._quartz = Quartz

    def windows_front_to_back(self) -> Sequence[Info]:
        quartz = self._quartz
        options = quartz.kCGWindowListOptionOnScreenOnly | quartz.kCGWindowListExcludeDesktopElements
        return list(quartz.CGWindowListCopyWindowInfo(options, quartz.kCGNullWindowID) or [])

    def window_info(self, window: int) -> Info | None:
        quartz = self._quartz
        infos = quartz.CGWindowListCopyWindowInfo(quartz.kCGWindowListOptionIncludingWindow, window)
        return infos[0] if infos else None

    def windows_above(self, window: int) -> Sequence[Info]:
        quartz = self._quartz
        options = quartz.kCGWindowListOptionOnScreenAboveWindow
        return list(quartz.CGWindowListCopyWindowInfo(options, window) or [])

    def app_identity(self, process_id: int) -> str:
        app = self._app(process_id)
        if app is None:
            return ""
        bundle = app.bundleIdentifier()
        if bundle:
            return str(bundle).lower()
        executable = app.executableURL()
        return str(executable.lastPathComponent()).lower() if executable is not None else ""

    def frontmost_process_id(self) -> int:
        app = self._appkit.NSWorkspace.sharedWorkspace().frontmostApplication()
        return int(app.processIdentifier()) if app is not None else 0

    def idle_seconds(self) -> float:
        quartz = self._quartz
        return float(
            quartz.CGEventSourceSecondsSinceLastEventType(
                quartz.kCGEventSourceStateCombinedSessionState, quartz.kCGAnyInputEventType
            )
        )

    def activate(self, process_id: int) -> bool:
        appkit = self._appkit
        app = self._app(process_id)
        if app is None:
            return False
        if app.isHidden():
            app.unhide()
        everything = appkit.NSApplicationActivateAllWindows
        # macOS 14+: aktivasi kooperatif. Kaelo menyerahkan fokus, lalu aplikasi target
        # diaktifkan atas nama Kaelo. Hanya berhasil saat Kaelo sedang di depan.
        if app.respondsToSelector_("activateFromApplication:options:"):
            appkit.NSApplication.sharedApplication().yieldActivationToApplication_(app)
            me = appkit.NSRunningApplication.currentApplication()
            return bool(app.activateFromApplication_options_(me, everything))
        ignoring = appkit.NSApplicationActivateIgnoringOtherApps
        return bool(app.activateWithOptions_(everything | ignoring))

    def screens(self) -> Sequence[QRect]:
        # Qt di Mac memakai point dengan titik nol di kiri atas layar utama, sama dengan Quartz.
        return [screen.geometry() for screen in QGuiApplication.screens()]

    def _app(self, process_id: int) -> Any:
        if process_id <= 0:
            return None
        running = self._appkit.NSRunningApplication
        return running.runningApplicationWithProcessIdentifier_(process_id)


def _is_app_window(info: Info) -> bool:
    """Jendela kerja biasa: lapisan normal, terlihat, dan cukup besar."""
    if _number(info, LAYER) != NORMAL_LAYER or _alpha(info) <= 0:
        return False
    rect = _bounds(info)
    return rect.width() >= MIN_SIDE and rect.height() >= MIN_SIDE


def _number(info: Info, key: str) -> int:
    try:
        return int(info.get(key, 0) or 0)
    except (TypeError, ValueError):
        return 0


def _alpha(info: Info) -> float:
    try:
        return float(info.get(ALPHA, 1.0))
    except (TypeError, ValueError):
        return 1.0


def _bounds(info: Info) -> QRect:
    bounds = info.get(BOUNDS) or {}
    try:
        return QRect(
            round(float(bounds["X"])),
            round(float(bounds["Y"])),
            round(float(bounds["Width"])),
            round(float(bounds["Height"])),
        )
    except (KeyError, TypeError, ValueError):
        return QRect()


def _screen_of(rect: QRect, screens: Sequence[QRect]) -> QRect | None:
    """Layar yang memuat bagian terbesar `rect`."""
    best, best_area = None, 0
    for screen in screens:
        overlap = screen.intersected(rect)
        area = overlap.width() * overlap.height() if not overlap.isEmpty() else 0
        if area > best_area:
            best, best_area = screen, area
    return QRect(best) if best is not None else None


def _to_qimage(image: Any, size: QSize) -> QImage:
    """CGImage ke QImage RGB32 berukuran `size`, lewat bitmap dengan format yang pasti."""
    import Quartz

    width, height = size.width(), size.height()
    space = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
    info = Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little
    context = Quartz.CGBitmapContextCreate(None, width, height, 8, width * 4, space, info)
    if context is None:
        raise OSError("bitmap context gagal dibuat")
    Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, width, height), image)
    drawn = Quartz.CGBitmapContextCreateImage(context)
    stride = Quartz.CGImageGetBytesPerRow(drawn)
    data = bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(drawn)))
    # BGRA premultiplied di little-endian sama dengan Format_ARGB32_Premultiplied Qt.
    result = QImage(data, width, height, stride, QImage.Format.Format_ARGB32_Premultiplied)
    return result.convertToFormat(QImage.Format.Format_RGB32)  # salinan, lepas dari `data`
