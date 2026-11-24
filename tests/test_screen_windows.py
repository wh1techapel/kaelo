"""Bagian murni screen/windows.py. Akses Win32 diuji di tools/qa/qa_capture.py."""

import pytest
from PySide6.QtCore import QRect

from kaelo.screen.windows import (
    EDGE_TOLERANCE,
    Problem,
    WindowState,
    covers,
    fit_to_monitor,
)

OBS = QRect(0, 0, 2560, 1440)


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        (QRect(0, 1438, 2560, 72), False),  # taskbar auto-hide, sisa 2 px
        (QRect(2556, 0, 300, 1440), False),  # jendela di monitor sebelah, 4 px
        (QRect(0, 1340, 2560, 100), True),  # taskbar biasa di atas OBS
        (QRect(900, 500, 300, 120), True),  # notifikasi di tengah
        (QRect(2600, 0, 300, 300), False),  # tidak bersentuhan
        (QRect(-20, -20, 2600, 1500), True),  # menutup penuh
    ],
)
def test_only_real_overlap_counts_as_covering(other: QRect, expected: bool) -> None:
    assert covers(other, OBS) is expected


def test_tolerance_is_a_thin_line() -> None:
    assert EDGE_TOLERANCE <= 4
    assert covers(QRect(0, 0, 2560, EDGE_TOLERANCE + 1), OBS)


def test_state_is_usable_only_without_a_problem() -> None:
    assert WindowState(None, OBS).usable
    assert not WindowState(Problem.COVERED, OBS).usable


@pytest.mark.parametrize(
    ("rect", "expected"),
    [
        (QRect(0, 0, 2560, 1440), QRect(0, 0, 2560, 1440)),  # pas
        (QRect(0, 0, 2561, 1440), QRect(0, 0, 2560, 1440)),  # Spotify maximize, 1 px
        (QRect(-3, -3, 2566, 1446), QRect(0, 0, 2560, 1440)),  # tepi tipis di semua sisi
        (QRect(100, 100, 800, 600), QRect(100, 100, 800, 600)),  # di tengah
        (QRect(-40, 0, 800, 600), None),  # benar-benar keluar layar
        (QRect(2000, 0, 600, 600), None),  # lewat kanan 40 px
    ],
)
def test_thin_edges_are_trimmed_to_the_monitor(rect: QRect, expected: QRect | None) -> None:
    assert fit_to_monitor(rect, OBS) == expected


def test_real_and_fake_window_systems_implement_the_whole_protocol() -> None:
    # Regresi CP9: window_title sempat hanya ada di Protocol, aplikasi asli crash saat mulai.
    from screen_fakes import FakeWindows

    from kaelo.screen.windows import Win32Windows, WindowSystem

    names = [n for n in vars(WindowSystem) if not n.startswith("_")]
    for cls in (Win32Windows, FakeWindows):
        for name in names:
            method = getattr(cls, name, None)
            assert callable(method), f"{cls.__name__}.{name}"
            assert method is not getattr(WindowSystem, name), f"{cls.__name__}.{name} kosong"
