"""Test state machine panduan, tanpa window."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtWidgets import QApplication
from screen_fakes import OBS

from kaelo.ai.mock_provider import OBS_WEBCAM, MockProvider
from kaelo.tutor.controller import GuidanceController, State, Summary

TOTAL = len(OBS_WEBCAM)
ACTIONS: dict[str, Callable[[GuidanceController], bool]] = {
    "request": lambda c: c.request_guidance("Tambah webcam"),
    "grant": lambda c: c.grant_consent(OBS),
    "decline": lambda c: c.decline_consent(),
    "pause": lambda c: c.pause(),
    "resume": lambda c: c.resume(),
    "next": lambda c: c.next_step(),
    "back": lambda c: c.previous_step(),
    "restart": lambda c: c.restart(),
    "stop": lambda c: c.stop(),
}
PATH_TO = {
    State.IDLE: (),
    State.CONSENT_REQUIRED: ("request",),
    State.WAITING_FOR_USER: ("request", "grant"),
    State.PAUSED: ("request", "grant", "pause"),
    State.COMPLETED: ("request", "grant", *(["next"] * TOTAL)),
    State.STOPPED: ("request", "grant", "stop"),
}
# Semua yang tidak tertulis di sini wajib ditolak. Dari langkah 1, Kembali ditolak.
VALID = {
    (State.IDLE, "request"): State.CONSENT_REQUIRED,
    (State.STOPPED, "request"): State.CONSENT_REQUIRED,
    (State.CONSENT_REQUIRED, "grant"): State.WAITING_FOR_USER,
    (State.CONSENT_REQUIRED, "decline"): State.IDLE,
    (State.CONSENT_REQUIRED, "stop"): State.STOPPED,
    (State.WAITING_FOR_USER, "pause"): State.PAUSED,
    (State.WAITING_FOR_USER, "next"): State.WAITING_FOR_USER,
    (State.WAITING_FOR_USER, "restart"): State.WAITING_FOR_USER,
    (State.WAITING_FOR_USER, "stop"): State.STOPPED,
    (State.PAUSED, "resume"): State.WAITING_FOR_USER,
    (State.PAUSED, "next"): State.WAITING_FOR_USER,
    (State.PAUSED, "restart"): State.WAITING_FOR_USER,
    (State.PAUSED, "stop"): State.STOPPED,
    (State.COMPLETED, "back"): State.WAITING_FOR_USER,
    (State.COMPLETED, "restart"): State.WAITING_FOR_USER,
    (State.COMPLETED, "stop"): State.STOPPED,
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
    assert controller.is_demo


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
    # Pindah langkah di state yang sama memakai step_changed, bukan state_changed.
    assert changes == ([expected] if expected and expected is not state else [])


@pytest.mark.parametrize("state", State)
def test_consent_exists_only_during_a_session(controller: GuidanceController, state: State) -> None:
    go_to(controller, state)
    active = state in (State.WAITING_FOR_USER, State.PAUSED, State.COMPLETED)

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


def test_target_and_goal_belong_to_the_session(controller: GuidanceController) -> None:
    go_to(controller, State.WAITING_FOR_USER)

    assert controller.target == OBS
    assert controller.goal == "Tambah webcam"

    controller.stop()
    assert controller.goal == ""


def test_steps_move_forward_and_back(controller: GuidanceController) -> None:
    go_to(controller, State.WAITING_FOR_USER)
    seen: list[int] = []
    controller.step_changed.connect(lambda step: seen.append(step.number))

    controller.next_step()
    controller.next_step()
    controller.previous_step()

    assert seen == [2, 3, 2]
    assert controller.step.number == 2
    assert controller.step.total == TOTAL
    assert controller.step.instruction == OBS_WEBCAM[1].instruction


def test_next_after_the_last_step_completes(controller: GuidanceController) -> None:
    go_to(controller, State.COMPLETED)

    assert controller.step.number == TOTAL
    assert not controller.next_step()
    assert controller.previous_step()
    assert controller.state is State.WAITING_FOR_USER
    assert controller.step.number == TOTAL


def test_next_from_pause_resumes_at_the_new_step(controller: GuidanceController) -> None:
    go_to(controller, State.PAUSED)

    controller.next_step()

    assert controller.state is State.WAITING_FOR_USER
    assert controller.step.number == 2


def test_restart_keeps_consent(controller: GuidanceController) -> None:
    go_to(controller, State.COMPLETED)

    controller.restart()

    assert controller.step.number == 1
    assert controller.target == OBS


@pytest.mark.parametrize(
    ("path", "summary"),
    [
        (("request", "grant", "next", "next", "next", "stop"), Summary(4, TOTAL, False)),
        ((*PATH_TO[State.COMPLETED], "stop"), Summary(TOTAL, TOTAL, True)),
        (("request", "stop"), None),
    ],
)
def test_summary_says_how_far_the_session_went(
    controller: GuidanceController, path: tuple[str, ...], summary: Summary | None
) -> None:
    for action in path:
        ACTIONS[action](controller)

    assert controller.summary == summary


def test_state_is_final_before_it_is_announced(controller: GuidanceController) -> None:
    seen: list[tuple[State, bool]] = []
    controller.state_changed.connect(lambda _: seen.append((controller.state, controller.is_active)))

    go_to(controller, State.STOPPED)

    assert seen == [
        (State.CONSENT_REQUIRED, False),
        (State.WAITING_FOR_USER, True),
        (State.STOPPED, False),
    ]


def test_a_custom_provider_sets_the_length(qapp: QApplication) -> None:
    machine = GuidanceController(MockProvider(OBS_WEBCAM[:2]))
    machine.request_guidance()
    machine.grant_consent(OBS)

    machine.next_step()
    machine.next_step()

    assert machine.state is State.COMPLETED
    machine.deleteLater()


def test_transitions_are_logged_without_content(
    controller: GuidanceController, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="kaelo")

    go_to(controller, State.PAUSED)
    controller.next_step()

    assert "waiting_for_user" in caplog.text
    assert "langkah 2 dari" in caplog.text
    assert OBS_WEBCAM[0].instruction not in caplog.text
    assert OBS.title not in caplog.text
    assert "Tambah webcam" not in caplog.text
