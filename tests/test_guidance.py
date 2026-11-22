"""Kontrak langkah (PRD §8.2), mock provider, dan konversi koordinat."""

import pytest
from pydantic import ValidationError
from PySide6.QtCore import QPoint, QRect

from kaelo.ai.guidance import MAX_INSTRUCTION, GuidanceResult, Status, Target
from kaelo.ai.mock_provider import OBS_WEBCAM, MockProvider
from kaelo.screen.coordinates import bbox_to_physical, physical_to_logical


def target(bbox: tuple[int, int, int, int]) -> Target:
    return Target(method="mock", label="Tombol", bbox=bbox, confidence=0.5)


@pytest.mark.parametrize(
    "bbox",
    [(-1, 0, 10, 10), (0, 0, 1001, 10), (50, 0, 50, 10), (60, 0, 50, 10), (0, 20, 10, 20)],
)
def test_invalid_boxes_are_refused(bbox: tuple[int, int, int, int]) -> None:
    with pytest.raises(ValidationError):
        target(bbox)


def test_unknown_fields_and_long_instructions_are_refused() -> None:
    base = dict(
        status="guide",
        step_id="x",
        step_title="x",
        instruction="Klik.",
        target=target((0, 0, 10, 10)),
        expected_observation="Menu muncul.",
    )
    GuidanceResult(**base)
    with pytest.raises(ValidationError):
        GuidanceResult(**base, click_for_me=True)
    with pytest.raises(ValidationError):
        GuidanceResult(**{**base, "instruction": "a" * (MAX_INSTRUCTION + 1)})


def test_complete_without_evidence_is_refused() -> None:
    with pytest.raises(ValidationError):
        GuidanceResult(
            status=Status.COMPLETE, step_id="x", step_title="x", instruction="Selesai.",
            expected_observation="-",
        )


def test_guiding_without_a_target_is_refused() -> None:
    with pytest.raises(ValidationError):
        GuidanceResult(
            status=Status.GUIDE, step_id="x", step_title="x", instruction="Klik.",
            expected_observation="-",
        )


def test_mock_scenario_is_honest_and_complete() -> None:
    provider = MockProvider()

    assert provider.is_demo
    assert provider.total == 6
    assert [provider.step(n).step_id for n in range(1, 7)] == [s.step_id for s in OBS_WEBCAM]
    assert all(step.target.method == "mock" for step in OBS_WEBCAM)
    assert all(step.target.confidence == 0.0 for step in OBS_WEBCAM)
    # Langkah terakhir tidak boleh mengaku berhasil: pengguna yang menilai.
    assert OBS_WEBCAM[-1].status is Status.VERIFY
    assert OBS_WEBCAM[-1].needs_user_confirmation


def test_empty_scenario_is_refused() -> None:
    with pytest.raises(ValueError):
        MockProvider(())


@pytest.mark.parametrize(
    ("bbox", "window", "expected"),
    [
        ((0, 0, 1000, 1000), QRect(100, 50, 2000, 1000), QRect(100, 50, 2000, 1000)),
        ((500, 500, 1000, 1000), QRect(0, 0, 1000, 800), QRect(500, 400, 500, 400)),
        ((200, 930, 240, 975), QRect(0, 0, 2560, 1440), QRect(512, 1339, 102, 65)),
        ((100, 100, 200, 200), QRect(-1920, 0, 1920, 1080), QRect(-1728, 108, 192, 108)),
    ],
)
def test_box_maps_into_the_window(
    bbox: tuple[int, int, int, int], window: QRect, expected: QRect
) -> None:
    rect = bbox_to_physical(bbox, window)

    assert rect == expected
    assert window.contains(rect)


@pytest.mark.parametrize(
    ("physical", "origin", "scale", "expected"),
    [
        (QRect(300, 150, 600, 300), QPoint(0, 0), 1.5, QRect(200, 100, 400, 200)),
        (QRect(300, 150, 600, 300), QPoint(0, 0), 1.0, QRect(300, 150, 600, 300)),
        (QRect(-1920 + 250, 125, 500, 250), QPoint(-1920, 0), 1.25, QRect(-1720, 100, 400, 200)),
        (QRect(10, 10, 1, 1), QPoint(0, 0), 2.0, QRect(5, 5, 1, 1)),
    ],
)
def test_physical_to_logical_keeps_the_screen_origin(
    physical: QRect, origin: QPoint, scale: float, expected: QRect
) -> None:
    assert physical_to_logical(physical, origin, scale) == expected
