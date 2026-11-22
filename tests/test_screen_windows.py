"""Bagian murni screen/windows.py. Akses Win32 diuji di tools/qa/qa_capture.py."""

import pytest
from PySide6.QtCore import QRect

from kaelo.screen.windows import EDGE_TOLERANCE, Problem, WindowState, covers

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
