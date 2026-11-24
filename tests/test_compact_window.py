"""Test compact window: langkah, mini-chat, kontrol sesi, keyboard, dan layar kecil."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from kaelo.tutor.demo_replies import STEP_QUESTION_REPLY, DemoResponder
from kaelo.tutor.session import MAX_MESSAGE_LENGTH, ConversationSession
from kaelo.ui.compact_window import (
    CompactWindow,
    clamp_into,
    fit_to_screen,
    right_edge_position,
)
from kaelo.ui.theme import EMBER, apply_theme, install_theme
from kaelo.ui.widgets import Divider, StepPanel

FRAME = QSize(2, 32)
INSTRUCTION = "Klik tombol + di bawah panel Sources."
DETAIL = "Tombol ini membuka daftar jenis sumber."
# Minimum, B3 (700x350), 1366x768 skala 150%, default, dan paling lebar.
SIZES = [(300, 260), (340, 286), (340, 400), (300, 600), (340, 600), (480, 900)]


@pytest.fixture(autouse=True)
def product_font(qapp: QApplication) -> Iterator[None]:
    # Font bawaan Qt lebih kecil, jadi test ruang sempit harus memakai font Kaelo.
    original = qapp.font()
    install_theme(qapp)
    yield
    qapp.setFont(original)


def settle(qapp: QApplication) -> None:
    for _ in range(6):
        qapp.processEvents()


def make_window(qapp: QApplication, session: ConversationSession | None = None) -> CompactWindow:
    session = session or ConversationSession()
    window = CompactWindow(session, DemoResponder(session, delay_ms=0))
    # Supaya session hidup selama window hidup, seperti di main().
    session.setParent(window)
    window.show()
    window.activateWindow()
    window.composer.edit.setFocus()
    settle(qapp)
    return window


@pytest.fixture(params=[EMBER, None], ids=["ember", "high_contrast"])
def window(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[CompactWindow]:
    apply_theme(qapp, request.param)
    compact = make_window(qapp)
    yield compact
    compact.close()
    compact.deleteLater()


def start_step(qapp: QApplication, window: CompactWindow) -> None:
    window.set_step(1, 6, INSTRUCTION, DETAIL)
    settle(qapp)


def ask(qapp: QApplication, window: CompactWindow, text: str) -> None:
    window.composer.prefill(text)
    QTest.keyClick(window.composer.edit, Qt.Key.Key_Return)
    QTest.qWait(10)
    settle(qapp)


def recorded(window: CompactWindow) -> list[str]:
    events: list[str] = []
    window.pause_requested.connect(lambda: events.append("pause"))
    window.resume_requested.connect(lambda: events.append("resume"))
    window.expand_requested.connect(lambda: events.append("expand"))
    window.end_requested.connect(lambda: events.append("end"))
    return events


def box_in(child: QWidget, parent: QWidget) -> QRect:
    return QRect(child.mapTo(parent, QPoint(0, 0)), child.size())


def is_inside(child: QWidget, parent: QWidget) -> bool:
    return parent.rect().contains(box_in(child, parent))


def shown_in_scroll(child: QWidget, window: CompactWindow) -> bool:
    viewport = window.conversation.viewport()
    box = QRect(child.mapTo(window, QPoint()) - viewport.mapTo(window, QPoint()), child.size())
    return viewport.rect().contains(box)


def assert_no_clipped_labels(window: CompactWindow) -> None:
    for label in window.findChildren(QLabel):
        if not label.isVisible():
            continue
        if label.wordWrap():
            assert label.height() >= label.heightForWidth(label.width()), label.text()
        else:
            assert label.width() >= label.sizeHint().width(), label.text()


# Jendela


def test_window_stays_on_top_but_is_a_normal_window(window: CompactWindow) -> None:
    flags = window.windowFlags()

    assert window.windowTitle() == "Kaelo"
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.WindowCloseButtonHint
    assert flags & Qt.WindowType.WindowMinimizeButtonHint
    # Tool akan hilang dari taskbar dan Alt+Tab.
    assert window.windowType() == Qt.WindowType.Window
    assert not flags & Qt.WindowType.FramelessWindowHint


def test_window_is_never_click_through(window: CompactWindow) -> None:
    flags = window.windowFlags()

    assert not flags & Qt.WindowType.WindowTransparentForInput
    assert not flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert not window.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert not window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


def test_window_cannot_grow_over_the_whole_target(window: CompactWindow) -> None:
    # Jendela topmost yang di-maximize akan menutup OBS seluruhnya.
    assert not window.windowFlags() & Qt.WindowType.WindowMaximizeButtonHint

    window.resize(1600, 700)
    assert window.width() == CompactWindow.MAXIMUM_WIDTH


def test_default_width_is_340(qapp: QApplication) -> None:
    session = ConversationSession()
    compact = CompactWindow(session, DemoResponder(session))

    assert compact.width() == 340
    compact.deleteLater()


def test_building_the_window_flashes_no_other_window(qapp: QApplication) -> None:
    shown: list[str] = []

    class Spy(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if event.type() == QEvent.Type.Show and isinstance(watched, QWidget):
                if watched.isWindow():
                    shown.append(type(watched).__name__)
            return False

    spy = Spy()
    qapp.installEventFilter(spy)
    session = ConversationSession()
    compact = CompactWindow(session, DemoResponder(session))
    qapp.removeEventFilter(spy)

    assert shown == []
    compact.deleteLater()


# Langkah dan progress


def test_initial_state_is_idle_and_honest(window: CompactWindow) -> None:
    assert window.progress_label.text() == "Belum mulai"
    assert window.step_title.text() == "Belum ada langkah"
    assert not window.progress.isVisible()
    assert not window.next_button.isVisible()
    assert not window.status_label.isVisible()
    assert "diambil saat diminta" in window.privacy_status.text()
    assert "tidak dikirim" in window.privacy_status.text()


def test_pause_is_disabled_with_a_reason_until_there_is_a_step(
    qapp: QApplication, window: CompactWindow
) -> None:
    assert not window.pause_button.isEnabled()
    assert window.pause_button.accessibleDescription()
    assert window.end_button.isEnabled()

    start_step(qapp, window)
    assert window.pause_button.isEnabled()


def test_step_shows_instruction_and_honest_progress(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(2, 6, INSTRUCTION, DETAIL)
    settle(qapp)

    assert window.step_title.text() == INSTRUCTION
    assert window.step_detail.text() == DETAIL
    # R.3: DEMO tetap jujur, tapi cukup sebagai tanda pendek di baris langkah.
    assert window.progress_label.text() == "Langkah 2 dari 6 · DEMO"
    assert window.progress.isVisible()
    assert window.progress.accessibleName() == "Langkah 2 dari 6"
    # Menunggu klik sudah dikatakan tombolnya. Tidak ada teks status tambahan.
    assert window.status_label.text() == ""
    assert not window.status_label.isVisible()
    # Alasan dilipat sampai diminta.
    assert window.why_button.isVisible()
    assert not window.step_detail.isVisible()
    window.why_button.click()
    assert window.step_detail.isVisible()
    window.why_button.click()
    assert not window.step_detail.isVisible()


def dot_colors(window: CompactWindow) -> list[str]:
    image = window.progress.grab().toImage()
    ratio = image.devicePixelRatio()
    middle = int(window.progress.height() / 2 * ratio)
    colors, x = [], 0.0
    for index in range(1, 7):
        width = window.progress.CURRENT if index == 3 else window.progress.DOT
        colors.append(image.pixelColor(int((x + width / 2) * ratio), middle).name())
        x += width + window.progress.GAP
    return colors


def test_progress_dots_show_done_current_and_remaining(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(3, 6, INSTRUCTION)
    settle(qapp)

    colors = dot_colors(window)

    assert colors[0] == colors[1]  # sudah lewat
    assert colors[3] == colors[5]  # belum
    assert len({colors[0], colors[2], colors[4]}) == 3
    assert window.palette().window().color().name() not in colors


def test_step_without_detail_leaves_no_empty_line(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(1, 6, INSTRUCTION)
    settle(qapp)

    assert not window.step_detail.isVisible()


def test_instruction_is_plain_text(window: CompactWindow) -> None:
    window.set_step(1, 6, "<b>Klik</b> <img src='file:///rahasia'>")

    assert window.step_title.textFormat() == Qt.TextFormat.PlainText


def test_instruction_is_the_largest_text_without_a_card(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)

    assert window.step_title.font().pointSizeF() > window.step_detail.font().pointSizeF() * 1.5
    assert not window.findChildren(StepPanel)
    assert not window.findChildren(Divider)


def test_kaelo_peeks_above_the_input(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    window.resize(window.DEFAULT_SIZE)
    settle(qapp)

    composer_top = box_in(window.composer, window).top()
    reading_bottom = box_in(window.conversation, window).bottom()
    assert window.orb.geometry() == window.rect()
    assert window.orb._top.value < composer_top
    # Teks berhenti sebelum wajah dan halo terang Kaelo.
    assert reading_bottom < window.orb._top.value


# Kontrol sesi


def test_window_asks_and_does_not_decide_to_pause(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)
    events = recorded(window)

    window.pause_button.click()

    # State milik controller (R.5). Window hanya berubah setelah diberi tahu.
    assert events == ["pause"]
    assert window.pause_button.text() == "Jeda"


def test_pause_and_resume_are_one_button(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    events = recorded(window)

    window.set_paused(True)
    assert window.status_label.text().startswith("Terjeda")
    assert window.pause_button.text() == "Lanjutkan"
    # Satu PRIMARY per layar: saat terjeda Lanjutkan, bukan Lanjut.
    assert window.pause_button.property("variant") == "primary"
    assert window.next_button.property("variant") == "secondary"

    window.pause_button.click()
    assert events == ["resume"]

    window.set_paused(False)
    assert window.status_label.text() == ""
    assert window.pause_button.text() == "Jeda"
    assert window.pause_button.property("variant") == "ghost"
    assert window.next_button.property("variant") == "primary"


def test_resume_is_repainted_as_the_primary_action(qapp: QApplication) -> None:
    # Style sheet tidak membaca ulang variant tanpa polish ulang.
    apply_theme(qapp, EMBER)
    compact = make_window(qapp)
    start_step(qapp, compact)

    compact.set_paused(True)
    settle(qapp)

    button = compact.pause_button
    pixel = button.grab().toImage().pixelColor(6, button.height() // 2)
    assert pixel.name().lower() == EMBER.primary.lower()
    compact.close()
    compact.deleteLater()


def test_a_new_step_keeps_a_pause(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    window.set_paused(True)

    window.set_step(2, 6, INSTRUCTION)

    assert window.status_label.text().startswith("Terjeda")


def test_expand_asks_the_owner(window: CompactWindow) -> None:
    events = recorded(window)

    window.expand_button.click()

    assert events == ["expand"]
    assert window.isVisible()


def test_end_button_and_title_bar_close_are_the_same_exit(
    qapp: QApplication, window: CompactWindow
) -> None:
    events = recorded(window)

    window.end_button.click()
    assert events == ["end"]
    assert not window.isVisible()

    window.show()
    settle(qapp)
    window.close()
    assert events == ["end", "end"]


def test_owner_can_show_the_next_window_before_this_one_hides(window: CompactWindow) -> None:
    still_visible: list[bool] = []
    window.end_requested.connect(lambda: still_visible.append(window.isVisible()))

    window.end_button.click()

    assert still_visible == [True]


def test_hiding_for_expand_does_not_end_guidance(window: CompactWindow) -> None:
    events = recorded(window)

    window.hide()

    assert events == []


def test_escape_pauses(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    events = recorded(window)

    QTest.keyClick(window.composer.edit, Qt.Key.Key_Escape)

    assert events == ["pause"]


def test_minimize_pauses(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    events = recorded(window)

    window.showMinimized()
    qapp.processEvents()

    assert events == ["pause"]


# Mini-chat


def test_question_goes_to_the_shared_session(qapp: QApplication, window: CompactWindow) -> None:
    ask(qapp, window, "Tombolnya yang mana?")

    assert window.session.current is not None
    texts = [message.text for message in window.session.current.messages]
    assert texts == ["Tombolnya yang mana?", STEP_QUESTION_REPLY]
    assert window.conversation.message_texts() == texts
    assert window.composer.text() == ""


def test_only_the_last_exchange_is_shown(qapp: QApplication, window: CompactWindow) -> None:
    ask(qapp, window, "Pertama")
    ask(qapp, window, "Kedua")

    assert window.conversation.message_texts() == ["Kedua", STEP_QUESTION_REPLY]
    # Yang lama tidak dibuang, hanya tidak ditampilkan di jendela kecil.
    assert window.session.current is not None
    assert len(window.session.current.messages) == 4


def test_existing_conversation_continues_here(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    conversation = session.send("Dari main window")
    assert conversation is not None
    session.add_reply(conversation, "Balasan main")

    compact = make_window(qapp, session)
    # R.3: tujuan dari main sudah menjadi langkahnya, jadi tidak diulang di compact.
    assert compact.conversation.message_texts() == []

    ask(qapp, compact, "Dari compact")
    assert compact.conversation.message_texts() == ["Dari compact", STEP_QUESTION_REPLY]
    assert session.current is conversation
    assert len(session.history()) == 1
    compact.close()
    compact.deleteLater()


def test_reply_to_another_conversation_is_not_shown(
    qapp: QApplication, window: CompactWindow
) -> None:
    old = window.session.send("Percakapan lama")
    assert old is not None
    window.session.start_new()

    window.session.add_reply(old, "Balasan terlambat")

    assert window.conversation.message_texts() == []


def test_step_survives_a_question_and_a_new_conversation(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)
    ask(qapp, window, "Yang mana?")
    window.session.start_new()
    settle(qapp)

    assert window.step_title.isVisible()
    assert window.step_title.text() == INSTRUCTION


def test_only_one_reply_at_a_time(qapp: QApplication, window: CompactWindow) -> None:
    window.composer.prefill("Satu")
    QTest.keyClick(window.composer.edit, Qt.Key.Key_Return)
    assert window.responder.is_busy
    assert "Menyiapkan" in window.composer.edit.placeholderText()

    window.composer.prefill("Dua")
    QTest.keyClick(window.composer.edit, Qt.Key.Key_Return)

    assert window.session.current is not None
    assert [message.text for message in window.session.current.messages] == ["Satu"]
    assert window.composer.text() == "Dua"


def test_window_opened_during_a_reply_knows_it_is_busy(qapp: QApplication) -> None:
    session = ConversationSession()
    responder = DemoResponder(session, delay_ms=10_000)
    conversation = session.send("Halo")
    assert conversation is not None
    responder.respond(conversation)

    compact = CompactWindow(session, responder)
    compact.composer.prefill("Lagi")

    assert not compact.composer.send_button.isEnabled()
    compact.deleteLater()


def test_input_grows_and_shrinks_with_the_question(
    qapp: QApplication, window: CompactWindow
) -> None:
    empty = window.composer.height()

    window.composer.prefill("satu\ndua\ntiga")
    settle(qapp)
    assert window.composer.height() > empty
    assert is_inside(window.composer.edit, window.composer)

    window.composer.clear()
    settle(qapp)
    assert window.composer.height() == empty


def test_question_length_is_limited_with_an_error(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.composer.prefill("x" * (MAX_MESSAGE_LENGTH + 1))
    settle(qapp)

    assert not window.composer.send_button.isEnabled()
    assert window.composer.error.isVisible()


@pytest.mark.parametrize("size", [(340, 286), (340, 600)])
def test_new_step_scrolls_back_to_the_instruction(
    qapp: QApplication, window: CompactWindow, size: tuple[int, int]
) -> None:
    window.resize(*size)
    ask(qapp, window, "Pertanyaan yang panjang " * 40)
    assert window.conversation.verticalScrollBar().value() > 0

    window.set_step(2, 6, INSTRUCTION, DETAIL)
    settle(qapp)

    assert window.conversation.verticalScrollBar().value() == 0


def test_opening_with_a_long_exchange_starts_at_the_instruction(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    conversation = session.send("Pertanyaan")
    assert conversation is not None
    session.add_reply(conversation, "Jawaban panjang. " * 80)
    compact = CompactWindow(session, DemoResponder(session))
    compact.set_step(1, 6, INSTRUCTION)

    compact.show_at_right_edge()
    settle(qapp)

    # Percakapan panjang dari main tidak ikut, jadi instruksi langsung terbaca di atas.
    assert compact.conversation.message_texts() == []
    assert compact.conversation.verticalScrollBar().value() == 0
    compact.close()
    compact.deleteLater()


def test_reply_is_scrolled_into_view(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    window.resize(340, 320)

    ask(qapp, window, "Yang mana?")

    bar = window.conversation.verticalScrollBar()
    assert bar.maximum() > 0
    assert bar.value() >= bar.maximum() - 4


# Keyboard dan aksesibilitas


def test_input_is_focused_first(qapp: QApplication, window: CompactWindow) -> None:
    assert qapp.focusWidget() is window.composer.edit


def test_every_control_is_reachable_by_tab_in_visual_order(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(2, 6, INSTRUCTION, DETAIL)
    window.resize(window.DEFAULT_SIZE)
    window.composer.prefill("Siap dikirim")
    window.pause_button.setFocus()
    settle(qapp)

    order = [qapp.focusWidget()]
    for _ in range(8):
        QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
        order.append(qapp.focusWidget())

    assert order == [
        window.pause_button,
        window.expand_button,
        window.end_button,
        window.why_button,
        window.back_button,
        window.restart_button,
        window.next_button,
        window.composer.edit,
        window.composer.send_button,
    ]


def test_scrollable_content_can_be_reached_by_keyboard(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(1, 6, INSTRUCTION * 4)
    window.resize(window.MINIMUM_SIZE)
    window.end_button.setFocus()
    settle(qapp)

    QTest.keyClick(window.end_button, Qt.Key.Key_Tab)

    assert qapp.focusWidget() is window.conversation


def test_tab_scrolls_the_debug_control_into_view(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.show_debug_control()
    window.set_step(1, 6, INSTRUCTION, DETAIL)
    window.resize(window.MINIMUM_SIZE)
    settle(qapp)
    window.conversation.setFocus()

    # "Kenapa?" ada di atas tombol DEBUG, jadi Tab kedua yang sampai.
    for _ in range(3):
        QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
        settle(qapp)
        if qapp.focusWidget() is window.demo_button:
            break

    assert qapp.focusWidget() is window.demo_button
    assert shown_in_scroll(window.demo_button, window)


def test_controls_have_accessible_names(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    for control in (
        window.composer.edit,
        window.composer.send_button,
        window.conversation,
        window.progress,
    ):
        assert control.accessibleName()
    assert window.end_button.accessibleName() == "Akhiri panduan"
    assert window.expand_button.text() == "Perbesar"
    for button in (window.back_button, window.next_button, window.restart_button):
        assert button.accessibleDescription()
    assert not window.composer.attach_button.isVisible()


# Drag


def press_header(window: CompactWindow, button: Qt.MouseButton) -> None:
    point = QPointF(window.header.rect().center())
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        point,
        window.header.mapToGlobal(point),
        button,
        button,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.header, event)


def test_header_drag_uses_the_native_window_move(
    window: CompactWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    moves: list[bool] = []

    class FakeHandle:
        def startSystemMove(self) -> bool:
            moves.append(True)
            return True

    monkeypatch.setattr(window, "windowHandle", lambda: FakeHandle())
    monkeypatch.setattr(window.header, "window", lambda: window)

    press_header(window, Qt.MouseButton.RightButton)
    assert moves == []

    press_header(window, Qt.MouseButton.LeftButton)
    assert moves == [True]


def test_only_the_draggable_area_shows_a_move_cursor(window: CompactWindow) -> None:
    assert window.header.cursor().shape() == Qt.CursorShape.SizeAllCursor
    assert window.expand_button.cursor().shape() == Qt.CursorShape.ArrowCursor


# Layout


def test_privacy_line_wraps_instead_of_clipping_with_wider_fonts(
    qapp: QApplication, window: CompactWindow
) -> None:
    # Regresi CI macOS (M3): font Mac lebih lebar, teks privasi terpotong 5 px di lebar 300.
    start_step(qapp, window)
    label = window.privacy_status
    font = label.font()
    font.setPointSizeF(font.pointSizeF() * 1.3)
    label.setFont(font)
    window.resize(300, 600)
    settle(qapp)

    assert label.wordWrap()
    assert box_in(label, window).right() < window.width()
    assert label.height() >= label.heightForWidth(label.width())


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("paused", [False, True], ids=["running", "paused"])
def test_layout_fits(
    qapp: QApplication, window: CompactWindow, size: tuple[int, int], paused: bool
) -> None:
    start_step(qapp, window)
    window.set_paused(paused)
    window.resize(*size)
    settle(qapp)

    assert (window.width(), window.height()) == size
    assert window.conversation.horizontalScrollBar().maximum() == 0
    fixed = (
        window.header,
        window.conversation,
        window.composer,
        window.privacy_status,
    )
    boxes = [box_in(part, window) for part in fixed]
    for index, box in enumerate(boxes):
        assert window.rect().contains(box), index
        assert not any(box.intersects(other) for other in boxes[index + 1 :]), index
    for control in (window.pause_button, window.end_button, window.expand_button):
        assert is_inside(control, window)
        assert control.height() >= 32
        assert control.width() >= control.fontMetrics().horizontalAdvance(control.text())
    assert window.composer.edit.height() >= window.composer.edit.fontMetrics().height()
    assert_no_clipped_labels(window)


def test_controls_stay_apart_on_a_tiny_screen(qapp: QApplication, window: CompactWindow) -> None:
    # 1366x768 pada 250% dengan taskbar menyisakan isi setinggi sekitar 197 px.
    start_step(qapp, window)
    window.place(QRect(0, 0, 546, 259), FRAME)
    settle(qapp)

    privacy = box_in(window.privacy_status, window)
    for button in (window.pause_button, window.end_button, window.expand_button):
        assert not box_in(button, window).intersects(privacy)
        assert is_inside(button, window)


def test_default_size_needs_no_scrolling(qapp: QApplication, window: CompactWindow) -> None:
    start_step(qapp, window)
    window.resize(window.DEFAULT_SIZE)
    settle(qapp)

    assert window.conversation.verticalScrollBar().maximum() == 0


def test_default_size_shows_step_and_answer_together(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)
    window.resize(window.DEFAULT_SIZE)

    ask(qapp, window, "Tombolnya yang mana?")

    assert shown_in_scroll(window.step_title, window)


@pytest.mark.parametrize("height", [260, 286, 400])
def test_short_window_still_shows_the_instruction(
    qapp: QApplication, window: CompactWindow, height: int
) -> None:
    start_step(qapp, window)
    window.resize(340, height)
    settle(qapp)

    assert shown_in_scroll(window.step_title, window)


def test_reading_room_at_the_old_minimum_height(qapp: QApplication, window: CompactWindow) -> None:
    window.resize(340, 360)
    settle(qapp)

    # Batas dari panel CP1. Desain pertamanya hanya sekitar 100 px.
    assert window.conversation.viewport().height() >= 150


def test_longest_instruction_wraps_at_minimum_size(
    qapp: QApplication, window: CompactWindow
) -> None:
    # PRD §8.2 membatasi instruksi hingga 160 karakter.
    window.set_step(1, 6, ("Klik tombol tambah di panel Sources. " * 5)[:160])
    window.resize(window.MINIMUM_SIZE)
    settle(qapp)

    assert window.conversation.horizontalScrollBar().maximum() == 0
    assert window.conversation.verticalScrollBar().maximum() > 0
    assert_no_clipped_labels(window)


def test_long_words_in_step_and_question_do_not_overflow(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.resize(window.MINIMUM_SIZE)
    window.set_step(1, 6, "Klik " + "x" * 120)

    ask(qapp, window, "https://example.com/" + "a" * 120)

    assert window.conversation.horizontalScrollBar().maximum() == 0
    assert_no_clipped_labels(window)


def test_error_stays_out_of_the_rounded_corner(qapp: QApplication, window: CompactWindow) -> None:
    window.composer.prefill("x" * (MAX_MESSAGE_LENGTH + 1))
    settle(qapp)

    error = box_in(window.composer.error, window.composer)
    assert window.composer.contentsRect().right() - error.right() >= 12




# Layar kecil dan posisi (B3)


AREAS = [
    QRect(0, 0, 1707, 960),
    QRect(0, 0, 911, 464),  # 1366x768 pada 150% dengan taskbar
    QRect(0, 48, 1280, 672),  # taskbar di atas
    QRect(-1920, 0, 1920, 1032),  # origin negatif
    QRect(0, 0, 700, 350),  # B3
    QRect(0, 0, 683, 336),  # 1366x768 pada 200%
    QRect(0, 0, 320, 240),  # lebih kecil dari ukuran minimum
]


@pytest.mark.parametrize("area", AREAS)
def test_initial_position_is_inside_screen(area: QRect) -> None:
    client = fit_to_screen(area, CompactWindow.DEFAULT_SIZE, FRAME)
    outer = client + FRAME

    placed = QRect(right_edge_position(area, outer), outer)

    assert area.contains(placed)
    assert area.x() + area.width() - (placed.x() + placed.width()) == 16


@pytest.mark.parametrize("area", AREAS)
def test_minimum_size_never_pushes_the_window_off_screen(
    qapp: QApplication, window: CompactWindow, area: QRect
) -> None:
    # Regresi B3: ukuran minimum dulu menang atas ukuran layar.
    window.place(area, FRAME)
    settle(qapp)

    assert window.size() == fit_to_screen(area, CompactWindow.DEFAULT_SIZE, FRAME)
    assert area.contains(QRect(window.pos(), window.size() + FRAME))


def test_minimum_returns_after_a_small_screen(window: CompactWindow) -> None:
    window.place(QRect(0, 0, 320, 240), FRAME)
    window.place(QRect(0, 0, 1707, 960), FRAME)

    assert window.minimumSize() == CompactWindow.MINIMUM_SIZE
    assert window.size() == CompactWindow.DEFAULT_SIZE


def test_show_at_right_edge(qapp: QApplication, window: CompactWindow) -> None:
    window.hide()

    window.show_at_right_edge()
    settle(qapp)

    area = window.screen().availableGeometry()
    assert window.isVisible()
    assert area.contains(window.frameGeometry())
    assert window.frameGeometry().center().x() > area.center().x()


# Resolusi berubah selagi compact tampil (isu R.4, diperbaiki R.6)


@pytest.mark.parametrize(
    ("area", "top_left", "expected"),
    [
        (QRect(0, 0, 1707, 960), QPoint(100, 50), QPoint(100, 50)),  # muat, tidak digeser
        (QRect(0, 0, 911, 464), QPoint(1300, 300), QPoint(569, 0)),  # keluar kanan dan bawah
        (QRect(0, 48, 1280, 672), QPoint(-40, 0), QPoint(0, 48)),  # keluar kiri dan atas
        (QRect(-1920, 0, 1920, 1032), QPoint(10, 10), QPoint(-342, 10)),  # origin negatif
        (QRect(0, 0, 320, 240), QPoint(50, 50), QPoint(0, 0)),  # lebih kecil dari jendela
    ],
)
def test_clamp_into_moves_only_as_far_as_needed(
    area: QRect, top_left: QPoint, expected: QPoint
) -> None:
    assert clamp_into(area, top_left, QSize(342, 632)) == expected


def test_fit_into_keeps_dragged_position_when_it_still_fits(window: CompactWindow) -> None:
    window.place(QRect(0, 0, 1707, 960), FRAME)
    window.move(200, 100)

    window.fit_into(QRect(0, 0, 1707, 960), FRAME)

    assert window.pos() == QPoint(200, 100)
    assert window.size() == CompactWindow.DEFAULT_SIZE


@pytest.mark.parametrize("area", AREAS)
def test_fit_into_pulls_the_window_back_after_resolution_drops(
    window: CompactWindow, area: QRect
) -> None:
    window.place(QRect(0, 0, 2560, 1400), FRAME)
    window.move(2100, 700)

    window.fit_into(area, FRAME)

    # Tanpa processEvents: offscreen menarik jendela di luar layar virtualnya sendiri.
    assert area.contains(QRect(window.pos(), window.size() + FRAME))


def test_fit_into_keeps_the_user_chosen_width(window: CompactWindow) -> None:
    window.place(QRect(0, 0, 1707, 960), FRAME)
    window.resize(420, 500)

    window.fit_into(QRect(0, 0, 1366, 728), FRAME)

    assert window.size() == QSize(420, 500)


def test_screen_change_signal_keeps_the_window_on_screen(
    qapp: QApplication, window: CompactWindow
) -> None:
    screen = window.screen()
    window.move(screen.geometry().right() + 500, screen.geometry().bottom() + 500)

    screen.availableGeometryChanged.emit(screen.availableGeometry())
    settle(qapp)

    assert screen.availableGeometry().contains(window.frameGeometry())


def test_show_again_pulls_a_stale_position_back(qapp: QApplication, window: CompactWindow) -> None:
    # Resolusi turun selagi main tampil, lalu Kembali ke panduan.
    window.hide()
    screen = window.screen()
    window.move(screen.geometry().right() + 500, 0)

    window.show_again()
    settle(qapp)

    assert screen.availableGeometry().contains(window.frameGeometry())


# Navigasi langkah (CP4)


def recorded_steps(window: CompactWindow) -> list[str]:
    events: list[str] = []
    window.next_requested.connect(lambda: events.append("next"))
    window.back_requested.connect(lambda: events.append("back"))
    window.restart_requested.connect(lambda: events.append("restart"))
    window.end_requested.connect(lambda: events.append("end"))
    return events


def test_navigation_asks_and_does_not_decide(qapp: QApplication, window: CompactWindow) -> None:
    window.set_step(2, 6, INSTRUCTION)
    events = recorded_steps(window)

    window.next_button.click()
    window.back_button.click()
    window.restart_button.click()

    assert events == ["next", "back", "restart"]
    assert window.progress_label.text() == "Langkah 2 dari 6 · DEMO"


def test_back_is_disabled_on_the_first_step_with_a_reason(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)

    assert not window.back_button.isEnabled()
    assert window.back_button.accessibleDescription() == "Ini langkah pertama."


def test_last_step_says_finish(qapp: QApplication, window: CompactWindow) -> None:
    window.set_step(6, 6, INSTRUCTION)

    assert window.next_button.text() == "Selesai"


def test_completed_view_is_honest_and_finish_ends(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(6, 6, INSTRUCTION)
    events = recorded_steps(window)

    window.show_completed()
    settle(qapp)

    assert window.step_title.text() == "Demo selesai"
    assert "belum memeriksa" in window.step_detail.text()
    assert window.back_button.isEnabled()
    assert not window.pause_button.isEnabled()
    window.next_button.click()
    assert events == ["end"]


def test_a_step_after_completion_returns_to_stepping(
    qapp: QApplication, window: CompactWindow
) -> None:
    window.set_step(6, 6, INSTRUCTION)
    window.show_completed()

    window.set_step(6, 6, INSTRUCTION)

    assert window.step_title.text() == INSTRUCTION
    assert window.next_button.text() == "Selesai"
    assert window.pause_button.isEnabled()


def test_notice_explains_why_the_highlight_is_gone(
    qapp: QApplication, window: CompactWindow
) -> None:
    start_step(qapp, window)

    window.show_notice("Jendela pilihanmu sedang diperkecil.")

    assert window.status_label.text() == "Jendela pilihanmu sedang diperkecil."


def test_debug_mode_hides_step_navigation(qapp: QApplication, window: CompactWindow) -> None:
    window.show_debug_control()
    start_step(qapp, window)

    assert not window.next_button.isVisible()
