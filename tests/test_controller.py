"""Test state machine panduan, tanpa window dan tanpa jaringan."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtWidgets import QApplication
from screen_fakes import OBS

from kaelo.ai.guidance import GuidanceResult, Status
from kaelo.ai.mock_provider import DEMO_DONE, OBS_WEBCAM, MockProvider
from kaelo.ai.provider import AIError, ErrorKind, Feedback, GuidanceRequest
from kaelo.tutor.controller import GuidanceController, Outcome, State, Summary

TOTAL = len(OBS_WEBCAM)


class FakeAI:
    """Provider bukan demo: jawabannya dikirim test lewat receive/fail."""

    is_demo = False
    needs_image = True
    supports_back = False
    label = "Gemini (palsu)"

    def analyze(self, request: GuidanceRequest) -> GuidanceResult:
        raise AssertionError("controller tidak boleh memanggil provider sendiri")


def answer_with_mock(controller: GuidanceController) -> None:
    """Pengganti coordinator: setiap permintaan langsung dijawab mock."""

    def respond() -> None:
        feedback, number = controller.pending
        request = GuidanceRequest(controller.goal, "", number, feedback)
        controller.receive(controller.provider.analyze(request))

    controller.analysis_requested.connect(respond)


ACTIONS: dict[str, Callable[[GuidanceController], bool]] = {
    "request": lambda c: c.request_guidance("Tambah webcam"),
    "grant": lambda c: c.grant_consent(OBS),
    "decline": lambda c: c.decline_consent(),
    "pause": lambda c: c.pause(),
    "resume": lambda c: c.resume(),
    "next": lambda c: c.next_step(),
    "back": lambda c: c.previous_step(),
    "restart": lambda c: c.restart(),
    "recheck": lambda c: c.recheck(),
    "retry": lambda c: c.retry(),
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
ASKS = [State.ANALYZING, State.WAITING_FOR_USER]
# Dengan mock yang langsung menjawab. Semua yang tidak tertulis wajib ditolak.
VALID = {
    (State.IDLE, "request"): [State.CONSENT_REQUIRED],
    (State.STOPPED, "request"): [State.CONSENT_REQUIRED],
    (State.CONSENT_REQUIRED, "grant"): ASKS,
    (State.CONSENT_REQUIRED, "decline"): [State.IDLE],
    (State.CONSENT_REQUIRED, "stop"): [State.STOPPED],
    (State.WAITING_FOR_USER, "pause"): [State.PAUSED],
    (State.WAITING_FOR_USER, "next"): ASKS,
    (State.WAITING_FOR_USER, "restart"): ASKS,
    (State.WAITING_FOR_USER, "recheck"): ASKS,
    (State.WAITING_FOR_USER, "stop"): [State.STOPPED],
    (State.PAUSED, "resume"): [State.WAITING_FOR_USER],
    (State.PAUSED, "next"): ASKS,
    (State.PAUSED, "restart"): ASKS,
    (State.PAUSED, "recheck"): ASKS,
    (State.PAUSED, "stop"): [State.STOPPED],
    (State.COMPLETED, "back"): ASKS,
    (State.COMPLETED, "restart"): ASKS,
    (State.COMPLETED, "recheck"): ASKS,
    (State.COMPLETED, "stop"): [State.STOPPED],
}


@pytest.fixture
def controller(qapp: QApplication) -> Iterator[GuidanceController]:
    machine = GuidanceController()
    answer_with_mock(machine)
    yield machine
    machine.deleteLater()


@pytest.fixture
def ai(qapp: QApplication) -> Iterator[GuidanceController]:
    machine = GuidanceController(FakeAI(), max_requests=3)
    yield machine
    machine.deleteLater()


def go_to(controller: GuidanceController, state: State) -> None:
    for action in PATH_TO[state]:
        assert ACTIONS[action](controller)
    assert controller.state is state


def step(instruction: str, status: Status = Status.UNCERTAIN) -> GuidanceResult:
    return GuidanceResult(
        status=status,
        step_id="x",
        step_title="x",
        instruction=instruction,
        expected_observation="Sesuatu muncul.",
        verification="Terlihat di layar." if status is Status.COMPLETE else "",
    )


def test_starts_idle_without_consent(controller: GuidanceController) -> None:
    assert controller.state is State.IDLE
    assert not controller.is_active
    assert controller.target is None
    assert controller.step is None
    assert controller.is_demo


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("state", PATH_TO)
def test_every_transition(controller: GuidanceController, state: State, action: str) -> None:
    go_to(controller, state)
    changes: list[State] = []
    controller.state_changed.connect(changes.append)
    expected = VALID.get((state, action))

    accepted = ACTIONS[action](controller)

    assert accepted is (expected is not None)
    assert changes == (expected or [])
    assert controller.state is (expected[-1] if expected else state)


@pytest.mark.parametrize("state", PATH_TO)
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


def test_demo_steps_move_forward_and_back(controller: GuidanceController) -> None:
    go_to(controller, State.WAITING_FOR_USER)

    controller.next_step()
    controller.next_step()
    controller.previous_step()

    assert controller.step.number == 2
    assert controller.step.total == TOTAL
    assert controller.step.instruction == OBS_WEBCAM[1].instruction
    assert controller.pending == (Feedback.BACK, 2)


def test_demo_completes_after_the_last_step(controller: GuidanceController) -> None:
    go_to(controller, State.COMPLETED)

    assert controller.step.number == TOTAL
    assert controller.completion == DEMO_DONE
    assert not controller.next_step()
    assert controller.previous_step()
    assert controller.state is State.WAITING_FOR_USER
    assert controller.step.number == TOTAL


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

    got = controller.summary
    actual = (got.reached, got.total, got.completed) if got else None
    expected = (summary.reached, summary.total, summary.completed) if summary else None
    assert actual == expected


# Alur AI: jawaban datang belakangan


def test_ai_waits_for_an_answer(ai: GuidanceController) -> None:
    asked: list[tuple[Feedback, int]] = []
    ai.analysis_requested.connect(lambda: asked.append(ai.pending))
    ai.request_guidance("Ganti wallpaper")

    ai.grant_consent(OBS)

    assert ai.state is State.ANALYZING
    assert asked == [(Feedback.START, 1)]
    assert ai.step is None
    assert not ai.pause()
    assert not ai.next_step()

    assert ai.receive(step("Buka Settings."))
    assert ai.state is State.WAITING_FOR_USER
    assert ai.step.number == 1
    assert ai.step.total is None


def test_ai_clicked_and_recheck(ai: GuidanceController) -> None:
    ai.request_guidance()
    ai.grant_consent(OBS)
    ai.receive(step("Satu."))

    ai.next_step()
    assert ai.pending == (Feedback.CLICKED, 2)
    ai.receive(step("Dua."))
    ai.recheck()
    assert ai.pending == (Feedback.RECHECK, 2)
    ai.receive(step("Dua, lebih jelas."))

    assert ai.step.number == 2
    assert ai.history == ("Satu.", "Dua.")  # periksa lagi tidak menambah riwayat
    assert not ai.previous_step()  # AI tidak bisa memutar balik aplikasi


def test_ai_error_and_retry(ai: GuidanceController) -> None:
    ai.request_guidance()
    ai.grant_consent(OBS)

    assert ai.fail(AIError(ErrorKind.NETWORK))
    assert ai.state is State.ERROR
    assert ai.error.kind is ErrorKind.NETWORK
    assert ai.is_active  # izin tetap berlaku

    assert ai.retry()
    assert ai.state is State.ANALYZING
    assert ai.pending == (Feedback.START, 1)
    assert ai.error is None


def test_answers_outside_analyzing_are_refused(ai: GuidanceController) -> None:
    assert not ai.receive(step("Terlambat."))
    ai.request_guidance()
    ai.grant_consent(OBS)
    ai.stop()

    assert not ai.receive(step("Setelah Akhiri."))
    assert not ai.fail(AIError(ErrorKind.TIMEOUT))
    assert ai.state is State.STOPPED


def test_request_limit_needs_the_users_permission(ai: GuidanceController) -> None:
    ai.request_guidance()
    ai.grant_consent(OBS)
    ai.receive(step("Satu."))
    ai.next_step()
    ai.receive(step("Dua."))
    ai.next_step()
    ai.receive(step("Tiga."))
    assert ai.requests_used == 3

    ai.next_step()

    assert ai.state is State.ERROR
    assert ai.error.kind is ErrorKind.LIMIT
    assert ai.requests_used == 3
    assert ai.retry()
    assert ai.requests_allowed == 6
    assert ai.requests_used == 4
    assert ai.pending == (Feedback.CLICKED, 4)


def test_limit_resets_for_a_new_session(ai: GuidanceController) -> None:
    ai.request_guidance()
    ai.grant_consent(OBS)
    ai.stop()

    ai.request_guidance()
    ai.grant_consent(OBS)

    assert ai.requests_used == 1
    assert ai.requests_allowed == 3


def test_ai_completion_keeps_the_evidence(ai: GuidanceController) -> None:
    ai.request_guidance()
    ai.grant_consent(OBS)
    ai.receive(step("Klik Simpan."))
    ai.next_step()

    ai.receive(step("Selesai.", Status.COMPLETE))

    assert ai.state is State.COMPLETED
    assert ai.completion.verification == "Terlihat di layar."
    ai.stop()
    assert ai.summary == Summary(1, None, True, Outcome.DONE, "Terlihat di layar.")


def test_demo_requests_are_not_counted(controller: GuidanceController) -> None:
    go_to(controller, State.COMPLETED)

    assert controller.requests_used == 0


def test_a_custom_provider_sets_the_length(qapp: QApplication) -> None:
    machine = GuidanceController(MockProvider(OBS_WEBCAM[:2]))
    answer_with_mock(machine)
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
    assert "minta langkah 2" in caplog.text
    assert OBS_WEBCAM[0].instruction not in caplog.text
    assert OBS.title not in caplog.text
    assert "Tambah webcam" not in caplog.text
