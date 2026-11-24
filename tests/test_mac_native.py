"""Panggilan pyobjc yang asli (M3). Hanya jalan di macOS, misalnya di CI GitHub Actions.

Runner CI tidak punya izin Perekaman Layar, jadi capture jendela sungguhan dilewati di sana.
Yang tetap diuji: daftar jendela, aplikasi aktif, waktu input, konversi gambar, title bar,
pemilihan platform, dan diagnosis. pyobjc di-import di dalam test, supaya file ini tetap
bisa dikumpulkan di Windows.
"""

import os

import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

pytestmark = pytest.mark.mac


def test_quartz_system_reads_windows_front_app_and_idle_time() -> None:
    from kaelo.screen.mac import QuartzSystem

    system = QuartzSystem()

    assert isinstance(list(system.windows_front_to_back()), list)
    assert system.frontmost_process_id() >= 0
    assert system.idle_seconds() >= 0


def test_window_list_never_contains_kaelo(qapp: QApplication) -> None:
    from kaelo.screen.mac import MacWindows

    windows = MacWindows()

    targets = windows.find_targets()

    assert all(target.process_id != os.getpid() for target in targets)
    # Di test Qt memakai layar offscreen 800x600, jadi banyak jendela terbaca di luar layar.
    # Yang diuji di sini: pemeriksaan keadaan tidak crash dan satuannya point.
    for target in targets[:3]:
        state = windows.inspect(target)
        assert state.problem is not None or state.scale == 1.0


def test_permission_check_returns_without_a_dialog() -> None:
    from kaelo.screen.mac import screen_permission_granted

    assert isinstance(screen_permission_granted(), bool)


def test_cgimage_becomes_a_qimage_of_the_requested_size(qapp: QApplication) -> None:
    import Quartz

    from kaelo.screen.mac import _to_qimage

    space = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
    info = Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little
    context = Quartz.CGBitmapContextCreate(None, 8, 6, 8, 32, space, info)
    Quartz.CGContextSetRGBFillColor(context, 1.0, 0.0, 0.0, 1.0)
    Quartz.CGContextFillRect(context, Quartz.CGRectMake(0, 0, 8, 6))
    # Pojok kiri atas biru. CoreGraphics menghitung y dari bawah.
    Quartz.CGContextSetRGBFillColor(context, 0.0, 0.0, 1.0, 1.0)
    Quartz.CGContextFillRect(context, Quartz.CGRectMake(0, 4, 2, 2))
    image = Quartz.CGBitmapContextCreateImage(context)

    result = _to_qimage(image, QSize(8, 6))

    assert result.size() == QSize(8, 6)
    assert result.pixelColor(7, 5) == QColor("#FF0000")
    assert result.pixelColor(0, 0) == QColor("#0000FF")


def test_grab_without_permission_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from kaelo.screen import mac
    from kaelo.screen.capture import ScreenPermissionDenied

    if mac.screen_permission_granted():
        pytest.skip("Mac ini sudah memberi izin, capture asli diuji di bawah")
    monkeypatch.setattr(mac, "request_screen_permission", lambda: None)  # tanpa dialog di CI

    with pytest.raises(ScreenPermissionDenied):
        mac.MacWindowGrabber().grab(QRect(0, 0, 10, 10), 1)


def test_real_window_capture_when_permitted(qapp: QApplication) -> None:
    from kaelo.screen.capture import CaptureService, Snapshot
    from kaelo.screen.mac import MacWindowGrabber, MacWindows, NoShield, screen_permission_granted

    if not screen_permission_granted():
        pytest.skip("Butuh izin Perekaman Layar, tidak ada di runner CI")
    windows = MacWindows()
    usable = [t for t in windows.find_targets() if windows.inspect(t).usable]
    if not usable:
        pytest.skip("Tidak ada jendela yang terlihat utuh")

    result = CaptureService(windows, MacWindowGrabber(), NoShield()).capture(usable[0], ())

    assert isinstance(result, Snapshot)
    assert result.image.size() == result.rect.size()


def test_title_bar_is_dark_on_mac_unless_high_contrast(qapp: QApplication) -> None:
    import AppKit

    from kaelo.ui.theme import HIGH_CONTRAST_PROPERTY
    from kaelo.ui.title_bar import _style_mac

    app = AppKit.NSApplication.sharedApplication()
    # Test lain bisa meninggalkan High Contrast menyala di QApplication yang sama.
    qapp.setProperty(HIGH_CONTRAST_PROPERTY, False)
    assert _style_mac()
    assert app.appearance() is not None
    assert app.appearance().name() == AppKit.NSAppearanceNameDarkAqua

    qapp.setProperty(HIGH_CONTRAST_PROPERTY, True)
    try:
        assert _style_mac()
        assert app.appearance() is None  # ikut sistem
    finally:
        qapp.setProperty(HIGH_CONTRAST_PROPERTY, False)


def test_platform_factory_picks_the_mac_layer() -> None:
    from kaelo.screen.mac import MacWindowGrabber, MacWindows, NoShield
    from kaelo.screen.platform import create_screen_platform

    screen = create_screen_platform("darwin")

    assert isinstance(screen.windows, MacWindows)
    assert isinstance(screen.grabber, MacWindowGrabber)
    assert isinstance(screen.shield, NoShield)


def test_doctor_runs_the_mac_checks() -> None:
    from kaelo.doctor import run_checks

    summaries = " ".join(check.summary for check in run_checks())

    assert "macOS" in summaries
    assert "Perekaman Layar" in summaries
    assert "jendela" in summaries
