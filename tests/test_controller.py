"""Test state machine panduan, tanpa window."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtWidgets import QApplication

from screen_fakes import OBS

from kaelo.tutor.controller import DEMO_STEP, GuidanceController, State

ACTIONS: dict[str, Callable[[GuidanceController], bool]] = {
    "request": lambda c: c.request_guidance(),
    "grant": lambda c: c.grant_consent(OBS),
    "decline": lambda c: c.decline_consent(),
    "pause": lambda c: c.pause(),
    "resume": lambda c: c.resume(),
    "stop": lambda c: c.stop(),
}
PATH_TO = {
    State.IDLE: (),
    State.CONSENT_REQUIRED: ("request",),
    State.WAITING_FOR_USER: ("request", "grant"),
    State.PAUSED: ("request", "grant", "pause"),
    State.STOPPED: ("request", "grant", "stop"),
}
# Semua yang tidak tertulis di sini wajib ditolak.
VALID = {
    (State.IDLE, "request"): State.CONSENT_REQUIRED,
    (State.STOPPED, "request"): State.CONSENT_REQUIRED,
    (State.CONSENT_REQUIRED, "grant"): State.WAITING_FOR_USER,
    (State.CONSENT_REQUIRED, "decline"): State.IDLE,
    (State.CONSENT_REQUIRED, "stop"): State.STOPPED,
    (State.WAITING_FOR_USER, "pause"): State.PAUSED,
    (State.WAITING_FOR_USER, "stop"): State.STOPPED,
    (State.PAUSED, "resume"): State.WAITING_FOR_USER,
    (State.PAUSED, "stop"): State.STOPPED,
}


@pytest.fixture
def controller(qapp: QApplication) -> Iterator[GuidanceController]:
    machine = GuidanceController()
    yield machine
    machine.deleteLater()


def go_to(controller: GuidanceController, state: State) -> None:
    for action in PATH_TO[state]:
        assert ACTIONS[action](controller)
    assert controller.state is state


def test_starts_idle_without_consent(controller: GuidanceController) -> None:
    assert controller.state is State.IDLE
    assert not controller.is_active
    assert controller.target is None
    assert controller.step is None


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("state", State)
def test_every_transition(controller: GuidanceController, state: State, action: str) -> None:
    go_to(controller, state)
    changes: list[State] = []
    controller.state_changed.connect(changes.append)
    expected = VALID.get((state, action))

    accepted = ACTIONS[action](controller)

    assert accepted is (expected is not None)
    assert controller.state is (expected or state)
    assert changes == ([expected] if expected else [])


@pytest.mark.parametrize("state", State)
def test_consent_exists_only_during_a_session(controller: GuidanceController, state: State) -> None:
    go_to(controller, state)
    active = state in (State.WAITING_FOR_USER, State.PAUSED)

    assert controller.is_active is active
    assert (controller.target is not None) is active
    assert (controller.step is not None) is active


def test_consent_needs_a_chosen_window(controller: GuidanceController) -> None:
    controller.request_guidance()

    assert not controller.grant_consent(None)
    assert controller.state is State.CONSENT_REQUIRED
    assert controller.target is None


def test_consent_is_asked_again_for_the_next_session(controller: GuidanceController) -> None:
    go_to(controller, State.STOPPED)

    controller.request_guidance()

    assert controller.target is None
    assert not controller.resume()


def test_target_is_the_chosen_window(controller: GuidanceController) -> None:
    go_to(controller, State.WAITING_FOR_USER)

    assert controller.target == OBS


def test_state_is_final_before_it_is_announced(controller: GuidanceController) -> None:
    seen: list[tuple[State, bool]] = []
    controller.state_changed.connect(lambda _: seen.append((controller.state, controller.is_active)))

    go_to(controller, State.STOPPED)

    assert seen == [
        (State.CONSENT_REQUIRED, False),
        (State.WAITING_FOR_USER, True),
        (State.STOPPED, False),
    ]


def test_demo_step_is_honest() -> None:
    assert (DEMO_STEP.number, DEMO_STEP.total) == (1, 6)
    assert "bukan posisi tombol" in DEMO_STEP.detail
    assert len(DEMO_STEP.instruction) <= 160  # PRD §8.2


def test_transitions_are_logged_without_content(
    controller: GuidanceController, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="kaelo")

    go_to(controller, State.PAUSED)

    assert "waiting_for_user" in caplog.text
    assert "paused" in caplog.text
    assert DEMO_STEP.instruction not in caplog.text
    assert OBS.title not in caplog.text
