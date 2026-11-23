"""Tanya Kaelo (pertanyaan di compact dijawab AI) dan CP8 (verifikasi dan pemulihan)."""

import json
import threading
from collections.abc import Iterator

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from waiting import wait_until

from kaelo.ai.gemini_provider import GeminiProvider
from kaelo.ai.guidance import GuidanceResult, Status, Target
from kaelo.ai.prompts import QUESTION_INSTRUCTION, build_question_context
from kaelo.ai.provider import AIError, Answer, ErrorKind, Feedback, QuestionRequest
from kaelo.tutor.controller import STUCK_REPEATS, State
from kaelo.tutor.session import Role
from kaelo.ui.compact_window import CONFIRM_NO, CONFIRM_YES, NOT_FOUND
from kaelo.ui.window_coordinator import (
    ANSWER_BUSY,
    ANSWER_DROPPED,
    ANSWER_LIMIT,
    BLOCKED_NOTICE,
    STUCK_NOTICE,
    VERIFY_NOTICE,
    summary_text,
)
from test_ai_flow import Kaelo, ScriptedAI, guide, kaelo, settle, start, wait_for  # noqa: F401
from test_gemini_provider import FakeClient

BOX = Target(method="vision_bbox", label="Tombol Putar", bbox=(400, 800, 460, 860),
             confidence=0.9)


class AnsweringAI(ScriptedAI):
    """ScriptedAI yang juga bisa menjawab pertanyaan, seperti Gemini."""

    def __init__(self) -> None:
        super().__init__()
        self.answers: list[object] = []
        self.questions: list[QuestionRequest] = []
        self.answer_gate: threading.Event | None = None

    def answer(self, request: QuestionRequest) -> Answer:
        self.questions.append(request)
        if self.answer_gate is not None:
            self.answer_gate.wait(5)
        reply = self.answers.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def asking(qapp: QApplication, kaelo: Kaelo) -> Iterator[Kaelo]:  # noqa: F811
    ai = AnsweringAI()
    kaelo.controller.provider = ai
    kaelo.coordinator.worker.provider = ai
    kaelo.ai = ai
    kaelo.coordinator.changes._threaded = False
    kaelo.coordinator.changes._pair_gap_s = 0
    yield kaelo


def ask(qapp: QApplication, kaelo: Kaelo, text: str) -> None:
    kaelo.compact.composer.prefill(text)
    kaelo.compact.composer.send_button.click()
    QTest.qWait(10)
    settle(qapp)


def replies(kaelo: Kaelo) -> list[str]:
    conversation = kaelo.session.current
    assert conversation is not None
    return [m.text for m in conversation.messages if m.role is Role.KAELO]


def verify_step(text: str = "Apakah wallpaper sudah berganti?") -> GuidanceResult:
    return guide(text, Status.VERIFY, box=False)


# Tanya Kaelo


def test_question_is_answered_from_the_same_window(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik Personalization."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answers.append(Answer("Ada di kiri, di bawah System."))
    used = asking.controller.requests_used

    ask(qapp, asking, "Personalization yang mana?")
    assert wait_until(lambda: "Ada di kiri, di bawah System." in replies(asking))

    request = asking.ai.questions[0]
    assert request.question == "Personalization yang mana?"
    assert request.instruction == "Klik Personalization."
    assert request.image  # gambar jendela ikut
    assert asking.controller.requests_used == used + 1
    assert asking.compact.conversation.message_texts() == [
        "Personalization yang mana?", "Ada di kiri, di bawah System."
    ]
    assert asking.controller.state is State.WAITING_FOR_USER  # langkahnya tidak berubah
    assert not asking.compact.answer_thinking.isVisible()


def test_answer_can_point_at_the_element(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik tombol putar."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answers.append(Answer("Yang bulat putih di tengah bawah.", BOX))

    ask(qapp, asking, "Tombolnya yang mana?")
    assert wait_until(lambda: asking.controller.step.guidance.target == BOX)
    settle(qapp)

    assert asking.overlay.label_text == "Ini: Tombol Putar"
    assert asking.coordinator.changes.armed


def test_thinking_is_shown_while_answering(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answer_gate = threading.Event()
    asking.ai.answers.append(Answer("Di kanan."))

    ask(qapp, asking, "Di mana?")

    assert asking.compact.answer_thinking.isVisible()
    assert not asking.compact.composer.send_button.isEnabled()
    asking.ai.answer_gate.set()
    assert wait_until(lambda: not asking.compact.answer_thinking.isVisible())


def test_question_while_thinking_is_declined_politely(
    qapp: QApplication, asking: Kaelo
) -> None:
    asking.ai.gate = threading.Event()
    start(qapp, asking, guide("Klik."))
    ask(qapp, asking, "Lama ya?")

    assert replies(asking)[-1] == ANSWER_BUSY
    assert asking.ai.questions == []
    asking.ai.gate.set()


def test_failed_answer_says_why(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answers.append(AIError(ErrorKind.QUOTA))

    ask(qapp, asking, "Di mana?")

    assert wait_until(lambda: "Kuota" in replies(asking)[-1])
    assert asking.controller.state is State.WAITING_FOR_USER


def test_questions_share_the_request_limit(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.controller._allowed = asking.controller.requests_used

    ask(qapp, asking, "Di mana?")

    assert replies(asking)[-1] == ANSWER_LIMIT
    assert asking.ai.questions == []


def test_next_step_wins_over_a_pending_answer(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.answer_gate = threading.Event()
    asking.ai.answers.append(Answer("Terlambat."))
    ask(qapp, asking, "Di mana?")

    asking.ai.replies.append(guide("Klik Simpan."))
    asking.compact.next_button.click()
    QTest.qWait(400)
    asking.ai.answer_gate.set()
    wait_for(qapp, asking, State.WAITING_FOR_USER)

    assert ANSWER_DROPPED in replies(asking)
    assert "Terlambat." not in replies(asking)
    assert asking.compact.step_title.text() == "Klik Simpan."


# CP8: verifikasi


def test_verify_step_asks_yes_or_not_yet(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, verify_step())
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    compact = asking.compact

    assert asking.controller.needs_confirmation
    assert compact.next_button.text() == CONFIRM_YES
    assert compact.restart_button.text() == CONFIRM_NO
    assert compact.next_button.property("variant") == "primary"
    assert not compact.not_found_button.isVisible()
    assert compact.status_label.text() == VERIFY_NOTICE
    assert not asking.coordinator.changes.armed  # tidak ada yang perlu diklik


def test_yes_completes_as_confirmed_by_the_user(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, verify_step())
    wait_for(qapp, asking, State.WAITING_FOR_USER)

    asking.compact.next_button.click()
    settle(qapp)

    assert asking.controller.state is State.COMPLETED
    assert asking.controller.confirmed_by_user
    assert "Kamu yang memastikan" in asking.compact.step_detail.text()
    asking.compact.next_button.click()  # Selesai
    settle(qapp)
    assert "Kamu yang memastikan hasilnya" in asking.session.current.messages[-1].text


def test_not_yet_looks_for_the_fix(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, verify_step())
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.replies.append(guide("Klik Simpan dulu."))

    asking.compact.restart_button.click()
    wait_for(qapp, asking, State.WAITING_FOR_USER)

    assert asking.ai.requests[-1].feedback is Feedback.NOT_DONE
    assert asking.compact.step_title.text() == "Klik Simpan dulu."
    assert asking.compact.next_button.text() == "Sudah kuklik"


# CP8: pemulihan


def test_not_found_asks_for_another_way(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik ikon roda gigi."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    asking.ai.replies.append(guide("Klik titik tiga di kanan atas, lalu Settings."))
    number = asking.controller.step.number

    assert asking.compact.not_found_button.isVisible()
    assert asking.compact.not_found_button.text() == NOT_FOUND
    asking.compact.not_found_button.click()
    wait_for(qapp, asking, State.WAITING_FOR_USER)

    assert asking.ai.requests[-1].feedback is Feedback.NOT_FOUND
    assert asking.controller.step.number == number


def test_blocked_step_says_so_and_ends_as_blocked(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Kamera dipakai aplikasi lain. Tutup dulu aplikasinya.",
                              Status.BLOCKED, box=False))
    wait_for(qapp, asking, State.WAITING_FOR_USER)

    assert asking.compact.status_label.text() == BLOCKED_NOTICE
    assert not asking.overlay.isVisible()
    assert not asking.coordinator.changes.armed

    asking.compact.end_button.click()
    settle(qapp)
    note = asking.session.current.messages[-1].text
    assert note.startswith("Panduan tertahan di langkah 1.")
    assert "Kamera dipakai aplikasi lain" in note


def test_repeated_step_suggests_help(qapp: QApplication, asking: Kaelo) -> None:
    start(qapp, asking, guide("Klik Simpan."))
    wait_for(qapp, asking, State.WAITING_FOR_USER)
    for _ in range(STUCK_REPEATS - 1):
        asking.ai.replies.append(guide("Klik Simpan."))
        asking.compact.next_button.click()
        wait_for(qapp, asking, State.WAITING_FOR_USER)

    assert asking.controller.stuck
    assert asking.compact.status_label.text() == STUCK_NOTICE


def test_summary_names_the_outcome() -> None:
    from kaelo.tutor.controller import Outcome, Summary

    assert "berhasil" in summary_text(Summary(3, None, True, Outcome.DONE, "Webcam tampil."), False)
    assert "Webcam tampil." in summary_text(Summary(3, None, True, Outcome.DONE, "Webcam tampil."),
                                            False)
    assert "Kamu yang memastikan" in summary_text(Summary(2, None, True, Outcome.CONFIRMED), False)
    assert "tertahan" in summary_text(Summary(2, None, False, Outcome.BLOCKED, "x"), False)
    assert summary_text(Summary(2, None, False), False) == "Panduan berhenti di langkah 2."


# Gemini menjawab


def gemini_answer(**fields: object) -> str:
    base = {"answer": "Di kiri bawah.", "target_label": "Tombol Putar",
            "box_2d": [800, 400, 860, 460], "confidence": 0.9}
    base.update(fields)
    return json.dumps(base)


QUESTION = QuestionRequest(
    question="Tombolnya yang mana?", goal="Putar lagu", app_name="Spotify.exe",
    instruction="Klik tombol putar.", recent=(("Di mana?", "Di bawah."),),
    image=b"\xff\xd8x", image_size=(1600, 900),
)


def test_gemini_answer_points_with_kaelo_box_order() -> None:
    client = FakeClient(gemini_answer())
    answer = GeminiProvider("", "m", 30, client=client).answer(QUESTION)

    assert answer.text == "Di kiri bawah."
    assert answer.target is not None
    assert answer.target.bbox == (400, 800, 460, 860)
    call = client.models.calls[0]
    assert call["config"].system_instruction == QUESTION_INSTRUCTION


def test_gemini_answer_without_box_has_no_target() -> None:
    client = FakeClient(gemini_answer(box_2d=[]))

    assert GeminiProvider("", "m", 30, client=client).answer(QUESTION).target is None


def test_empty_answer_is_refused() -> None:
    client = FakeClient(gemini_answer(answer="   "))

    with pytest.raises(AIError) as caught:
        GeminiProvider("", "m", 30, client=client).answer(QUESTION)
    assert caught.value.kind is ErrorKind.INVALID


def test_question_context_has_no_window_title() -> None:
    text = build_question_context(QUESTION)

    assert "Question: Tombolnya yang mana?" in text
    assert "Current instruction: Klik tombol putar." in text
    assert "Earlier question: Di mana?" in text
    assert "Spotify Premium" not in text


def test_question_rules_are_in_the_instruction() -> None:
    text = QUESTION_INSTRUCTION.lower()

    assert "untrusted" in text
    assert "never guess a location" in text
    assert "passwords" in text


def test_ai_answers_are_not_labelled_as_simulation(qapp: QApplication, asking: Kaelo) -> None:
    from kaelo.ui.conversation_view import AI_NAME

    assert asking.compact.conversation.speaker == AI_NAME
    assert "simulasi" not in asking.compact.conversation.speaker
