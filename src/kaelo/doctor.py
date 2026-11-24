"""Pemeriksaan pemasangan Kaelo, terutama untuk iMac (M2). Dari folder project:

    python -m kaelo.doctor                       # hanya membaca
    python -m kaelo.doctor --request-permission  # Mac: munculkan dialog izin Perekaman Layar
    python -m kaelo.doctor --capture             # Mac: ambil satu gambar jendela, di memori

Yang dibaca: versi sistem, Python, paket, `.env` (key tidak pernah ditampilkan), izin, dan
jumlah jendela (judulnya tidak ditampilkan). Tidak mengirim apa pun, tidak menulis file,
dan tidak membuka aplikasi. Keluar dengan kode 1 bila ada yang GAGAL.
"""

import argparse
import os
import platform
import struct
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from importlib import metadata
from typing import TYPE_CHECKING

from kaelo.config import PROJECT_ROOT, Provider, Settings, load_settings

if TYPE_CHECKING:
    from PySide6.QtGui import QImage

    from kaelo.screen.mac import MacWindows

MIN_MACOS = (13, 0)
MIN_PYTHON = (3, 14)
REQUIREMENTS = PROJECT_ROOT / "requirements.txt"
INSTALL_FIX = "Jalankan: python -m pip install -r requirements.txt"


class Status(StrEnum):
    OK = "OK"
    CHECK = "CEK"  # bisa jalan, tapi sebaiknya dibereskan
    FAIL = "GAGAL"  # Kaelo tidak akan bekerja dengan benar


@dataclass(frozen=True)
class Check:
    status: Status
    summary: str
    fix: str = ""


# Pemeriksaan. Semua menerima nilai biasa supaya bisa diuji tanpa Mac.


def check_system(system: str, version: str, machine: str) -> Check:
    if system == "Darwin":
        if _version_tuple(version) < MIN_MACOS:
            return Check(
                Status.FAIL,
                f"macOS {version or 'tidak diketahui'} terlalu lama",
                "Kaelo butuh macOS 13 Ventura atau lebih baru.",
            )
        return Check(Status.OK, f"macOS {version} ({machine})")
    if system == "Windows":
        return Check(Status.OK, f"Windows {version} ({machine})")
    return Check(Status.FAIL, f"Sistem {system} belum didukung", "Pakai Windows 11 atau macOS 13+.")


def check_python(version: Sequence[int], bits: int) -> Check:
    text = ".".join(str(part) for part in version[:3])
    if tuple(version[:2]) < MIN_PYTHON or bits != 64:
        return Check(
            Status.FAIL,
            f"Python {text} {bits}-bit",
            "Pasang Python 3.14 64-bit dari python.org, lalu buat ulang .venv.",
        )
    return Check(Status.OK, f"Python {text} {bits}-bit")


def check_venv(in_venv: bool, system: str) -> Check:
    if in_venv:
        return Check(Status.OK, "Berjalan di virtual environment")
    activate = ".venv\\Scripts\\Activate.ps1" if system == "Windows" else "source .venv/bin/activate"
    return Check(Status.CHECK, "Tidak berjalan di .venv", f"Aktifkan dulu: {activate}")


def parse_requirements(text: str, sys_platform: str) -> list[tuple[str, str]]:
    """Pin `nama==versi` yang berlaku di platform ini. Hanya penanda `sys_platform` yang
    dipakai requirements Kaelo, jadi cukup itu yang dibaca."""
    pins = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        requirement, _, marker = line.partition(";")
        if marker and not _platform_matches(marker, sys_platform):
            continue
        name, _, version = requirement.partition("==")
        pins.append((name.strip(), version.strip()))
    return pins


def check_packages(pins: Sequence[tuple[str, str]], installed: Callable[[str], str | None]) -> Check:
    missing = [name for name, _ in pins if installed(name) is None]
    different = [
        f"{name} {installed(name)} (seharusnya {version})"
        for name, version in pins
        if version and installed(name) not in (None, version)
    ]
    if missing:
        return Check(Status.FAIL, "Paket belum terpasang: " + ", ".join(missing), INSTALL_FIX)
    if different:
        return Check(Status.CHECK, "Versi paket berbeda: " + ", ".join(different), INSTALL_FIX)
    return Check(Status.OK, f"{len(pins)} paket sesuai requirements.txt")


def check_qt(version: str | None) -> Check:
    if version is None:
        return Check(Status.FAIL, "PySide6 tidak bisa dimuat", INSTALL_FIX)
    return Check(Status.OK, f"Qt {version}")


def check_ai(settings: Settings) -> Check:
    """Key tidak pernah ditampilkan, termasuk sebagian."""
    if settings.uses_ai:
        plan = "berbayar" if settings.gemini_paid else "gratis"
        return Check(Status.OK, f"Gemini siap ({settings.gemini_model}, paket {plan})")
    if settings.problem:
        return Check(
            Status.CHECK,
            f"Gemini belum bisa dipakai: {settings.problem}",
            "Isi .env seperti di README. Tanpa Gemini, Kaelo jalan dalam mode demo.",
        )
    if settings.provider is Provider.MOCK:
        return Check(Status.OK, "Mode demo, tanpa Gemini")
    return Check(Status.OK, f"Provider {settings.provider}")


def check_permission(granted: bool, host: str) -> Check:
    if granted:
        return Check(Status.OK, f"Izin Perekaman Layar sudah ada untuk {host}")
    return Check(
        Status.FAIL,
        "Izin Perekaman Layar (Screen Recording) belum ada",
        f"Buka Pengaturan Sistem > Privasi & Keamanan > Perekaman Layar, nyalakan {host}, "
        f"lalu tutup dan buka lagi {host}. Kalau {host} belum ada di daftar, jalankan: "
        "python -m kaelo.doctor --request-permission",
    )


def check_windows(read: Callable[[], Sequence[object]]) -> Check:
    """Hanya jumlah jendela. Judulnya bisa berisi data pribadi, jadi tidak ditampilkan."""
    try:
        count = len(read())
    except Exception as error:
        return Check(Status.FAIL, f"Daftar jendela tidak terbaca ({type(error).__name__})")
    if count == 0:
        return Check(
            Status.CHECK,
            "Belum ada jendela aplikasi lain yang terlihat",
            "Buka satu aplikasi, misalnya Safari, lalu jalankan pemeriksaan ini lagi.",
        )
    return Check(Status.OK, f"{count} jendela aplikasi terbaca")


def check_idle(read: Callable[[], float]) -> Check:
    try:
        seconds = read()
    except Exception as error:
        return Check(
            Status.CHECK,
            f"Waktu input terakhir tidak terbaca ({type(error).__name__})",
            "Kaelo tidak bisa lanjut sendiri setelah klik. Pakai tombol Sudah kuklik.",
        )
    return Check(Status.OK, f"Waktu input terakhir terbaca ({seconds:.0f} detik lalu)")


def report(checks: Sequence[Check]) -> str:
    width = max(len(status.value) for status in Status)
    lines = ["Pemeriksaan Kaelo", ""]
    for check in checks:
        lines.append(f"  {check.status.value:<{width}}  {check.summary}")
        if check.fix and check.status is not Status.OK:
            lines.append(f"  {'':<{width}}  {check.fix}")
    failed = sum(check.status is Status.FAIL for check in checks)
    unsure = sum(check.status is Status.CHECK for check in checks)
    lines.append("")
    if failed or unsure:
        lines.append(f"Hasil: {failed} gagal, {unsure} perlu dicek.")
    else:
        lines.append("Hasil: semua siap.")
    return "\n".join(lines)


def exit_code(checks: Sequence[Check]) -> int:
    return 1 if any(check.status is Status.FAIL for check in checks) else 0


# Menjalankan pemeriksaan di komputer ini


def run_checks(capture: bool = False, request_permission: bool = False) -> list[Check]:
    system = platform.system()
    version = platform.mac_ver()[0] if system == "Darwin" else platform.release()
    checks = [
        check_system(system, version, platform.machine()),
        check_python(sys.version_info, struct.calcsize("P") * 8),
        check_venv(sys.prefix != sys.base_prefix, system),
    ]
    if REQUIREMENTS.is_file():
        pins = parse_requirements(REQUIREMENTS.read_text(encoding="utf-8"), sys.platform)
        checks.append(check_packages(pins, _installed_version))
    checks.append(check_qt(_qt_version()))
    checks.append(check_ai(load_settings()))
    if system == "Darwin":
        checks.extend(_mac_checks(capture, request_permission, os.environ))
    return checks


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kaelo.doctor", description=__doc__)
    parser.add_argument(
        "--request-permission",
        action="store_true",
        help="Mac: munculkan dialog izin Perekaman Layar",
    )
    parser.add_argument(
        "--capture",
        action="store_true",
        help="Mac: ambil satu gambar jendela di memori untuk membuktikan capture bekerja",
    )
    args = parser.parse_args(argv)
    checks = run_checks(capture=args.capture, request_permission=args.request_permission)
    print(report(checks))
    return exit_code(checks)


def _mac_checks(capture: bool, request_permission: bool, environ: Mapping[str, str]) -> list[Check]:
    try:
        import AppKit  # noqa: F401
        import Quartz  # noqa: F401
    except ImportError:
        return [Check(Status.FAIL, "pyobjc belum terpasang", INSTALL_FIX)]

    from kaelo.screen.mac import (
        MacWindows,
        QuartzSystem,
        permission_host,
        request_screen_permission,
        screen_permission_granted,
    )

    host = permission_host(environ)
    if request_permission and not screen_permission_granted():
        request_screen_permission()
    granted = screen_permission_granted()
    windows = MacWindows()
    checks = [
        check_permission(granted, host),
        check_windows(windows.find_targets),
        check_idle(QuartzSystem().idle_seconds),
    ]
    if capture:
        checks.append(_capture_check(windows) if granted else _capture_needs_permission())
    return checks


def _capture_check(windows: "MacWindows") -> Check:
    """Satu gambar jendela aplikasi teratas, hanya di memori. Tidak disimpan, tidak dikirim."""
    from PySide6.QtGui import QGuiApplication

    from kaelo.screen.apps import app_display_name, is_private_app
    from kaelo.screen.capture import CaptureService, Snapshot
    from kaelo.screen.mac import MacWindowGrabber, NoShield

    # Daftar layar dibaca lewat Qt. Referensinya disimpan sampai pemeriksaan selesai.
    _app = QGuiApplication.instance() or QGuiApplication([])
    targets = [t for t in windows.find_targets() if not is_private_app(t.process_name)]
    if not targets:
        return Check(Status.CHECK, "Tidak ada jendela untuk dicoba", "Buka Safari, lalu coba lagi.")
    target = targets[0]
    name = app_display_name(target.process_name)
    result = CaptureService(windows, MacWindowGrabber(), NoShield()).capture(target, ())
    if not isinstance(result, Snapshot):
        return Check(Status.FAIL, f"Gambar {name} tidak terambil ({result.value})")
    image = result.image
    size = f"{image.width()}x{image.height()}"
    if _looks_blank(image):
        return Check(
            Status.CHECK,
            f"Gambar {name} {size} terambil tapi tampak kosong",
            "Periksa izin Perekaman Layar, lalu tutup dan buka lagi Terminal.",
        )
    return Check(Status.OK, f"Gambar {name} {size} terambil, lalu langsung dibuang")


def _capture_needs_permission() -> Check:
    return Check(Status.FAIL, "Gambar tidak dicoba karena izin Perekaman Layar belum ada")


def _looks_blank(image: "QImage") -> bool:
    """Tanpa izin, macOS memberi jendela tanpa isi: satu warna rata."""
    step_x, step_y = max(1, image.width() // 12), max(1, image.height() // 12)
    colors = {
        image.pixel(x, y)
        for x in range(0, image.width(), step_x)
        for y in range(0, image.height(), step_y)
    }
    return len(colors) <= 1


def _installed_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _qt_version() -> str | None:
    try:
        from PySide6 import QtCore
    except ImportError:
        return None
    return QtCore.qVersion()


def _platform_matches(marker: str, sys_platform: str) -> bool:
    text = marker.replace(" ", "").replace("'", '"')
    if text.startswith("sys_platform=="):
        return text.removeprefix("sys_platform==").strip('"') == sys_platform
    if text.startswith("sys_platform!="):
        return text.removeprefix("sys_platform!=").strip('"') != sys_platform
    return True  # penanda lain tidak dipakai Kaelo: anggap berlaku


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = []
    for part in text.split("."):
        if not part.isdigit():
            break
        parts.append(int(part))
    return tuple(parts) or (0,)


if __name__ == "__main__":
    raise SystemExit(main())
