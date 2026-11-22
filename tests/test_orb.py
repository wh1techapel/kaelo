"""Test Kaelo si bola: gerak, ekspresi, dan gambar."""

from dataclasses import astuple

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from kaelo.ui.orb_motion import Mood, OrbMotion, Pose, Spring
from kaelo.ui.orb_painter import OrbShape, paint_avatar, paint_orb

FRAME = 1 / 60


def run(motion: OrbMotion, seconds: float) -> list[Pose]:
    poses = []
    for _ in range(int(seconds / FRAME)):
        motion.step(FRAME)
        poses.append(motion.pose())
    return poses


# Gerak


@pytest.mark.parametrize("step", [1 / 144, 1 / 60, 1 / 30, 1 / 10, 0.5])
def test_spring_is_stable_at_any_frame_rate(step: float) -> None:
    spring = Spring(0.0)
    spring.target = 100.0

    values = []
    for _ in range(int(4 / step)):
        spring.step(step)
        values.append(spring.value)

    assert max(values) < 135
    assert abs(spring.value - 100) < 0.5
    assert spring.settled


@pytest.mark.parametrize("mood", list(Mood))
def test_motion_never_jumps_between_frames(mood: Mood) -> None:
    motion = OrbMotion(seed=1)
    run(motion, 0.5)
    motion.set_mood(mood)

    poses = run(motion, 6)

    for before, after in zip(poses, poses[1:]):
        assert abs(after.look_x - before.look_x) < 0.12
        assert abs(after.look_y - before.look_y) < 0.12
        assert abs(after.openness - before.openness) < 0.36  # kedipan paling cepat
        assert abs(after.happiness - before.happiness) < 0.2
        assert abs(after.stretch - before.stretch) < 0.02


def test_kaelo_breathes_and_flows_while_idle() -> None:
    poses = run(OrbMotion(seed=1), 5)

    assert max(p.breath for p in poses) - min(p.breath for p in poses) > 0.5
    assert poses[-1].flow > poses[0].flow


def test_kaelo_blinks() -> None:
    poses = run(OrbMotion(seed=3), 12)

    assert min(p.openness for p in poses) < 0.2
    open_frames = sum(p.openness > 0.9 for p in poses)
    assert open_frames / len(poses) > 0.85


def test_listening_looks_down_at_the_composer() -> None:
    motion = OrbMotion(seed=1)
    motion.set_mood(Mood.LISTENING)

    assert run(motion, 1)[-1].look_y > 0.3


def test_thinking_looks_up_and_around() -> None:
    motion = OrbMotion(seed=1)
    motion.set_mood(Mood.THINKING)

    poses = run(motion, 4)[60:]

    assert max(p.look_y for p in poses) < 0.1
    assert max(p.look_x for p in poses) - min(p.look_x for p in poses) > 0.4


def test_happy_is_short_and_returns_to_the_previous_mood() -> None:
    motion = OrbMotion(seed=1)
    motion.set_mood(Mood.LISTENING)
    motion.set_mood(Mood.HAPPY)

    assert run(motion, 0.8)[-1].happiness > 0.8
    assert run(motion, 3)[-1].happiness < 0.1
    assert motion.mood is Mood.LISTENING


def test_gaze_is_limited() -> None:
    motion = OrbMotion(seed=1)
    motion.look_at(50, -50)

    pose = run(motion, 2)[-1]

    assert -1.3 < pose.look_x < 1.3
    assert -1.3 < pose.look_y < 1.3


def test_still_pose_does_not_depend_on_time() -> None:
    fresh, used = OrbMotion(seed=1), OrbMotion(seed=9)
    run(used, 3.3)

    assert astuple(fresh.still_pose()) == astuple(used.still_pose())
    assert used.still_pose().openness == 1


def test_mood_can_be_interrupted_at_any_moment() -> None:
    motion = OrbMotion(seed=1)
    for mood in list(Mood) * 5:
        motion.set_mood(mood)
        run(motion, 0.05)
    motion.set_mood(Mood.IDLE)

    assert run(motion, 4)[-1].happiness < 0.05


# Gambar


def render(shape: OrbShape, pose: Pose, size: tuple[int, int] = (1115, 627)) -> QImage:
    image = QImage(*size, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    paint_orb(painter, QRectF(0, 0, *size), shape, pose)
    painter.end()
    return image


SHAPE = OrbShape(center_x=557, top=186, radius=645, peek=120)


def test_sphere_has_bright_top_dark_core_and_dark_sky(qapp: QApplication) -> None:
    image = render(SHAPE, OrbMotion(seed=1).still_pose())

    sky = image.pixelColor(40, 30)
    rim = image.pixelColor(557, 190)
    core = image.pixelColor(557, 610)

    assert sky.lightness() < 20
    assert rim.lightness() > 120
    assert rim.red() > rim.green() > rim.blue()
    assert core.lightness() < 45


def test_halo_glows_outside_the_sphere(qapp: QApplication) -> None:
    image = render(SHAPE, OrbMotion(seed=1).still_pose())

    near, far = image.pixelColor(557, 172), image.pixelColor(557, 20)

    assert near.lightness() > far.lightness() + 25


def test_expressions_change_the_face(qapp: QApplication) -> None:
    motion = OrbMotion(seed=1)
    neutral = render(SHAPE, motion.still_pose())
    motion.set_mood(Mood.HAPPY)

    assert render(SHAPE, run(motion, 0.8)[-1]) != neutral


@pytest.mark.parametrize("size", [(1, 1), (480, 400), (2560, 1368)])
def test_any_size_renders(qapp: QApplication, size: tuple[int, int]) -> None:
    shape = OrbShape(center_x=size[0] / 2, top=size[1] / 3, radius=max(1, size[0] * 0.58), peek=60)

    assert not render(shape, OrbMotion(seed=1).still_pose(), size).isNull()


def test_avatar_is_a_small_kaelo(qapp: QApplication) -> None:
    image = QImage(32, 32, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    paint_avatar(painter, QRectF(0, 0, 32, 32), OrbMotion(seed=1).still_pose())
    painter.end()

    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(16, 5).alpha() == 255


def test_full_frame_rate_only_for_quick_movement() -> None:
    motion = OrbMotion(seed=1)
    run(motion, 1)
    assert not motion.needs_smooth_frames

    motion.look_at(1, 0)
    run(motion, 0.1)
    assert motion.needs_smooth_frames

    motion.look_at(0, 0)
    motion.set_mood(Mood.THINKING)
    assert motion.needs_smooth_frames
