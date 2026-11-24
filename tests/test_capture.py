"""Test CaptureService (CP3) dengan pengganti Win32 dan MSS. Layar asli tidak diambil."""

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from screen_fakes import OBS, OBS_RECT, FakeGrabber, FakeScreen, FakeShield

from kaelo.screen.capture import CaptureFailure, MssGrabber, Snapshot
from kaelo.screen.windows import Problem

KAELO = [11, 12]


def test_capture_crops_exactly_the_target_window(qapp: QApplication) -> None:
    screen = FakeScreen()

    result = screen.service().capture(OBS, KAELO)

    assert isinstance(result, Snapshot)
    assert screen.grabber.grabbed == [OBS_RECT]
    assert result.rect == OBS_RECT
    assert result.image.size() == OBS_RECT.size()
    assert result.scale == 1.5
    assert screen.windows.inspected == [OBS]


def test_kaelo_is_excluded_only_while_grabbing(qapp: QApplication) -> None:
    log: list[str] = []
    screen = FakeScreen(grabber=FakeGrabber(log=log), shield=FakeShield(log=log))

    screen.service().capture(OBS, KAELO)

    assert log == ["exclude", "grab", "restore"]
    assert screen.shield.excluded == [KAELO]
    assert screen.shield.restored == [KAELO]


def test_kaelo_is_restored_even_when_grabbing_fails(qapp: QApplication) -> None:
    screen = FakeScreen(grabber=FakeGrabber(fail=True))

    result = screen.service().capture(OBS, KAELO)

    assert result is CaptureFailure.FAILED
    assert screen.shield.restored == [KAELO]


def test_no_capture_when_kaelo_cannot_be_excluded(qapp: QApplication) -> None:
    # Windows sebelum 10 2004: highlight Kaelo akan ikut terekam.
    screen = FakeScreen(shield=FakeShield(works=False))

    result = screen.service().capture(OBS, KAELO)

    assert result is CaptureFailure.CANNOT_EXCLUDE
    assert screen.grabber.grabbed == []
    assert screen.shield.restored == [KAELO]


@pytest.mark.parametrize("problem", list(Problem))
def test_unusable_window_is_never_grabbed(qapp: QApplication, problem: Problem) -> None:
    screen = FakeScreen()
    screen.windows.problem = problem

    result = screen.service().capture(OBS, KAELO)

    assert result == CaptureFailure(problem)
    assert screen.grabber.grabbed == []
    assert screen.shield.excluded == []


def test_no_capture_without_a_consented_target(qapp: QApplication) -> None:
    screen = FakeScreen()

    assert screen.service().capture(None, KAELO) is CaptureFailure.NO_SESSION
    assert screen.windows.inspected == []


def test_grabber_is_told_which_window_to_take(qapp: QApplication) -> None:
    # Grabber Mac mengambil satu jendela, bukan wilayah layar (M1).
    screen = FakeScreen()

    screen.service().capture(OBS, KAELO)

    assert screen.grabber.windows == [OBS.handle]


def test_wrong_image_size_is_refused(qapp: QApplication) -> None:
    class HalfGrabber(FakeGrabber):
        def grab(self, rect: QRect, window: int = 0) -> QImage:
            return super().grab(QRect(rect.topLeft(), rect.size() / 2), window)

    screen = FakeScreen(grabber=HalfGrabber())

    assert screen.service().capture(OBS, KAELO) is CaptureFailure.FAILED


def test_log_has_size_but_no_title_or_pixels(
    qapp: QApplication, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="kaelo")

    FakeScreen().service().capture(OBS, KAELO)

    assert "1080x1050" in caplog.text
    assert OBS.title not in caplog.text
    assert "Profil" not in caplog.text


def test_mss_grabber_returns_an_independent_image(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Shot:
        width, height = 2, 1
        bgra = bytes([0x56, 0x34, 0x12, 0xFF, 0x00, 0x00, 0x00, 0xFF])

    class FakeMss:
        def __enter__(self) -> "FakeMss":
            return self

        def __exit__(self, *_: object) -> None:
            Shot.bgra = b""  # buffer MSS dibebaskan

        def grab(self, region: dict) -> Shot:
            assert region == {"left": 5, "top": 6, "width": 2, "height": 1}
            return Shot()

    monkeypatch.setattr("kaelo.screen.capture.mss.MSS", FakeMss)

    image = MssGrabber().grab(QRect(5, 6, 2, 1))

    assert image.pixelColor(0, 0) == QColor("#123456")
    assert image.pixelColor(1, 0) == QColor("#000000")
