"""Test main window: home, percakapan, quick action, History, Settings, dan layout."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from kaelo.tutor.demo_replies import NOT_CONNECTED, WORKFLOW_OVERVIEW, DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.main_layout import arrange
from kaelo.ui.main_window import MainWindow, centered_geometry
from kaelo.ui.orb_motion import Mood, Pose
from kaelo.ui.orb_painter import paint_orb
from kaelo.ui.quick_actions import Action, balanced_rows
from kaelo.ui.theme import EMBER, Glass, apply_theme, with_alpha
from test_theme import contrast_ratio


def settle(qapp: QApplication) -> None:
    for _ in range(5):
        qapp.processEvents()


def make_window(qapp: QApplication, delay_ms: int = 0) -> MainWindow:
    session = ConversationSession()
    window = MainWindow(session, DemoResponder(session, delay_ms=delay_ms))
    # Supaya session hidup selama window hidup, seperti di main().
    session.setParent(window)
    window.show()
    window.activateWindow()
    window.composer.edit.setFocus()
    settle(qapp)
    return window


@pytest.fixture
def window(qapp: QApplication) -> Iterator[MainWindow]:
    apply_theme(qapp, EMBER)
    main = make_window(qapp)
    yield main
    main.close()
    main.deleteLater()


def send(qapp: QApplication, window: MainWindow, text: str) -> None:
    window.composer.prefill(text)
    QTest.keyClick(window.composer.edit, Qt.Key.Key_Return)
    QTest.qWait(10)
    settle(qapp)


def is_inside(child: QWidget, parent: QWidget) -> bool:
    return parent.rect().contains(QRect(child.mapTo(parent, QPoint(0, 0)), child.size()))


# Home


def test_home_shows_greeting_and_focuses_the_composer(
    qapp: QApplication, window: MainWindow
) -> None:
    assert window.stack.currentWidget() is window.home
    assert window.home.title.text() == "Kaelo"
    assert "belajar" in window.home.subtitle.text()
    assert window.quick_actions.isVisible()
    assert qapp.focusWidget() is window.composer.edit


def test_home_is_honest_about_demo_and_privacy(window: MainWindow) -> None:
    assert "demo" in window.demo_label.text().lower()
    assert "Tidak ada data yang dikirim" in window.privacy_status.text()
    assert "hanya diambil saat kamu minta" in window.privacy_status.text()
    assert "apa saja" not in window.home.subtitle.text().lower()


def test_main_window_is_a_normal_window(window: MainWindow) -> None:
    flags = window.windowFlags()

    assert not flags & Qt.WindowType.WindowStaysOnTopHint
    assert not flags & Qt.WindowType.WindowTransparentForInput
    assert not flags & Qt.WindowType.FramelessWindowHint


def test_building_the_window_flashes_no_other_window(qapp: QApplication) -> None:
    shown: list[str] = []

    class Spy(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            if event.type() == QEvent.Type.Show and isinstance(watched, QWidget):
                if watched.isWindow() and not isinstance(watched, MainWindow):
                    shown.append(type(watched).__name__)
            return False

    spy = Spy()
    qapp.installEventFilter(spy)
    window = make_window(qapp)
    send(qapp, window, "Halo")
    qapp.removeEventFilter(spy)
    window.close()
    window.deleteLater()

    assert shown == []


# Percakapan


def test_sending_turns_the_greeting_into_a_conversation(
    qapp: QApplication, window: MainWindow
) -> None:
    visible_before = [w for w in qapp.topLevelWidgets() if w.isVisible()]

    send(qapp, window, "Bantu tambahkan webcam ke OBS")

    assert window.stack.currentWidget() is window.conversation
    assert not window.quick_actions.isVisible()
    assert window.conversation.message_texts() == ["Bantu tambahkan webcam ke OBS", NOT_CONNECTED]
    assert window.composer.text() == ""
    assert qapp.focusWidget() is window.composer.edit
    # Tanpa jendela baru.
    assert [w for w in qapp.topLevelWidgets() if w.isVisible()] == visible_before


def test_every_reply_is_labelled_as_simulation(qapp: QApplication, window: MainWindow) -> None:
    send(qapp, window, "Halo")

    labels = [label.text() for label in window.conversation.findChildren(QLabel)]

    assert "Kaelo (simulasi)" in labels


def test_loading_state_while_waiting_for_the_reply(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    window = make_window(qapp, delay_ms=150)

    send(qapp, window, "Halo")
    window.composer.prefill("Lagi")
    assert not window.composer.send_button.isEnabled()
    assert len(window.conversation.message_texts()) == 1

    QTest.qWait(250)
    settle(qapp)
    assert window.composer.send_button.isEnabled()
    assert len(window.conversation.message_texts()) == 2
    window.close()
    window.deleteLater()


def test_untrusted_text_is_shown_as_is(qapp: QApplication, window: MainWindow) -> None:
    markup = '<b>Klik</b><img src="file://server/share/x.png">'

    send(qapp, window, markup)

    label = next(w for w in window.conversation.findChildren(QLabel) if w.text() == markup)
    assert label.textFormat() == Qt.TextFormat.PlainText


def test_newest_message_is_scrolled_into_view(qapp: QApplication, window: MainWindow) -> None:
    for index in range(8):
        send(qapp, window, f"Pesan {index} " + "kata " * 20)

    bar = window.conversation.verticalScrollBar()

    assert bar.maximum() > 0
    assert bar.value() == bar.maximum()


def test_reading_older_messages_is_not_interrupted(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    window = make_window(qapp)
    for index in range(8):
        send(qapp, window, f"Pesan {index} " + "kata " * 20)
    bar = window.conversation.verticalScrollBar()
    bar.setValue(0)
    settle(qapp)

    # Balasan datang saat pengguna sedang membaca pesan lama.
    window.session.add_reply(window.session.current, "Balasan baru")
    settle(qapp)

    assert bar.value() == 0
    window.close()
    window.deleteLater()


def test_new_conversation_returns_home(qapp: QApplication, window: MainWindow) -> None:
    assert not window.new_button.isVisible()
    send(qapp, window, "Halo")
    assert window.new_button.isVisible()

    window.new_button.click()
    settle(qapp)

    assert window.stack.currentWidget() is window.home
    assert window.quick_actions.isVisible()
    assert qapp.focusWidget() is window.composer.edit
    assert len(window.session.history()) == 1


# Quick action


def test_all_six_actions_are_present(window: MainWindow) -> None:
    labels = [window.quick_actions.button(action).text() for action in Action]

    assert labels == [
        "Pandu aku di layar",
        "Belajar hal baru",
        "Pahami dokumen",
        "Perbaiki masalah",
        "Lihat alur kerja",
        "Jelaskan layarku",
    ]


@pytest.mark.parametrize("action", [Action.DOCUMENT, Action.EXPLAIN])
def test_unfinished_actions_are_disabled_with_a_reason(window: MainWindow, action: Action) -> None:
    button = window.quick_actions.button(action)

    assert not button.isEnabled()
    assert button.accessibleDescription()
    assert window.action_note.isVisible()


def test_guide_asks_the_owner(window: MainWindow) -> None:
    asked: list[bool] = []
    window.guide_requested.connect(lambda: asked.append(True))
    button = window.quick_actions.button(Action.GUIDE)

    button.click()

    assert asked == [True]
    assert "Demo" in button.accessibleDescription()
    assert "demo" in window.action_note.text()


def test_guide_is_reachable_from_a_conversation(qapp: QApplication, window: MainWindow) -> None:
    assert not window.guide_button.isVisible()  # di Home sudah ada chip-nya

    send(qapp, window, "Halo")

    assert window.guide_button.isVisible()
    assert window.guide_button.text() == "Pandu aku di layar"


def test_learn_fills_an_example(qapp: QApplication, window: MainWindow) -> None:
    window.quick_actions.button(Action.LEARN).click()

    assert window.composer.text() == "Bantu tambahkan webcam ke OBS"
    assert window.stack.currentWidget() is window.home  # belum terkirim
    assert qapp.focusWidget() is window.composer.edit


def test_fix_fills_a_template_with_the_cursor_ready(window: MainWindow) -> None:
    window.quick_actions.button(Action.FIX).click()

    cursor = window.composer.edit.textCursor()
    assert "Yang terjadi: " in window.composer.text()
    assert cursor.block().text() == "Yang terjadi: "
    assert cursor.atBlockEnd()


@pytest.mark.parametrize("action", [Action.LEARN, Action.FIX])
def test_templates_never_replace_a_draft(window: MainWindow, action: Action) -> None:
    window.composer.prefill("Draf punyaku")

    window.quick_actions.button(action).click()

    assert window.composer.text() == "Draf punyaku"
    assert "tidak diganti" in window.composer.hint.text()


def test_templates_can_replace_each_other(window: MainWindow) -> None:
    window.quick_actions.button(Action.LEARN).click()
    window.quick_actions.button(Action.FIX).click()

    assert "Yang terjadi: " in window.composer.text()


def test_workflow_shows_the_flow_without_losing_a_draft(
    qapp: QApplication, window: MainWindow
) -> None:
    window.composer.prefill("Draf punyaku")

    window.quick_actions.button(Action.WORKFLOW).click()
    QTest.qWait(10)
    settle(qapp)

    assert window.stack.currentWidget() is window.conversation
    assert window.conversation.message_texts()[-1] == WORKFLOW_OVERVIEW
    assert window.composer.text() == "Draf punyaku"


def test_workflow_waits_while_kaelo_is_replying(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    window = make_window(qapp, delay_ms=200)
    send(qapp, window, "Halo")

    window.new_button.click()

    assert not window.quick_actions.button(Action.WORKFLOW).isEnabled()
    QTest.qWait(300)
    assert window.quick_actions.button(Action.WORKFLOW).isEnabled()
    window.close()
    window.deleteLater()


def test_chips_wrap_into_balanced_rows() -> None:
    widths = [140, 130, 130, 140, 130, 130]

    assert balanced_rows(widths, 2000, 8) == [[0, 1, 2, 3, 4, 5]]
    assert balanced_rows(widths, 720, 8) == [[0, 1, 2], [3, 4, 5]]
    assert balanced_rows(widths, 300, 8) == [[0, 1], [2, 3], [4, 5]]
    assert balanced_rows(widths, 50, 8) == [[0], [1], [2], [3], [4], [5]]


# History dan Settings


def test_history_explains_itself_when_empty(qapp: QApplication, window: MainWindow) -> None:
    window.history_button.click()
    settle(qapp)

    assert window.stack.currentWidget() is window.history
    assert window.history.empty.isVisible()
    assert "ditutup" in window.history.note.text()
    assert not window.composer.isVisible()
    assert window.privacy_status.isVisible()


def test_history_reopens_a_conversation(qapp: QApplication, window: MainWindow) -> None:
    send(qapp, window, "Pertama")
    window.new_button.click()
    send(qapp, window, "Kedua")

    window.history_button.click()
    settle(qapp)
    assert window.history.items.count() == 2
    assert qapp.focusWidget() is window.history.items

    window.history.items.setCurrentRow(1)
    QTest.keyClick(window.history.items, Qt.Key.Key_Return)
    settle(qapp)

    assert window.stack.currentWidget() is window.conversation
    assert window.conversation.message_texts()[0] == "Pertama"


def test_return_opens_history_without_qt_activation(qapp: QApplication) -> None:
    # Di macOS Qt memakai Return untuk mengedit item, jadi itemActivated tidak terpanggil.
    # Daftar tanpa sambungan itemActivated meniru itu.
    from PySide6.QtWidgets import QListWidget

    from kaelo.ui.info_pages import OpenOnReturn

    items = QListWidget()
    items.addItems(["Pertama", "Kedua"])
    items.setCurrentRow(1)
    opened: list[str] = []
    OpenOnReturn(items, lambda item: opened.append(item.text()))

    QTest.keyClick(items, Qt.Key.Key_Return)
    QTest.keyClick(items, Qt.Key.Key_Enter)

    assert opened == ["Kedua", "Kedua"]


def test_return_opens_history_only_once(qapp: QApplication, window: MainWindow) -> None:
    send(qapp, window, "Pertama")
    window.history_button.click()
    settle(qapp)
    chosen: list[object] = []
    window.history.chosen.connect(chosen.append)

    QTest.keyClick(window.history.items, Qt.Key.Key_Return)

    assert len(chosen) == 1


def test_history_opens_with_a_single_click(qapp: QApplication, window: MainWindow) -> None:
    send(qapp, window, "Pertama")
    window.history_button.click()
    settle(qapp)

    items = window.history.items
    position = items.visualItemRect(items.item(0)).center()
    QTest.mouseClick(items.viewport(), Qt.MouseButton.LeftButton, pos=position)
    settle(qapp)

    assert window.stack.currentWidget() is window.conversation


def test_settings_are_honest(qapp: QApplication, window: MainWindow) -> None:
    window.settings_button.click()
    settle(qapp)

    text = " ".join(label.text() for label in window.settings.findChildren(QLabel))

    assert window.stack.currentWidget() is window.settings
    assert "Mock" in text
    assert "18 tahun ke atas" in text


@pytest.mark.parametrize("page", ["history_button", "settings_button"])
@pytest.mark.parametrize("way_back", ["escape", "button"])
def test_pages_return_to_where_you_were(
    qapp: QApplication, window: MainWindow, page: str, way_back: str
) -> None:
    send(qapp, window, "Halo")
    window.composer.prefill("Draf")
    getattr(window, page).click()
    settle(qapp)

    current = window.stack.currentWidget()
    if way_back == "escape":
        QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Escape)
    else:
        current.back_button.click()
    settle(qapp)

    assert window.stack.currentWidget() is window.conversation
    assert window.composer.text() == "Draf"
    assert qapp.focusWidget() is window.composer.edit


# Layout


SIZES = [
    (480, 400),  # minimum
    (877, 400),  # 1366x768 pada 150% setelah taskbar, title bar, dan margin
    (911, 432),  # 1366x768 pada 150%, maximize
    (1040, 550),  # 1366x768 pada 125%
    (1040, 720),
    (1120, 680),  # default
    (1707, 912),  # 2560x1440 pada 150%, maximize
    (640, 800),
]


@pytest.mark.parametrize("theme", [EMBER, None], ids=["ember", "high_contrast"])
@pytest.mark.parametrize("guided", [False, True], ids=["plain", "guidance_paused"])
@pytest.mark.parametrize("state", ["home", "conversation", "history", "settings"])
@pytest.mark.parametrize("size", SIZES)
def test_layout_fits(
    qapp: QApplication, theme: object, state: str, guided: bool, size: tuple[int, int]
) -> None:
    apply_theme(qapp, theme)
    window = make_window(qapp)
    window.set_guidance_active(guided)
    if state == "conversation":
        send(qapp, window, "Buka https://example.com/" + "a" * 150)
    elif state != "home":
        getattr(window, f"{state}_button").click()
    window.resize(*size)
    settle(qapp)

    try:
        assert (window.width(), window.height()) == size
        fixed: list[QWidget] = [window.privacy_status, window.history_button, window.settings_button]
        if guided:
            fixed += [window.demo_label, window.guide_button, window.end_guidance_button]
            header = [*fixed[3:], window.history_button]
            for left, right in zip(header, header[1:]):
                assert left.geometry().right() < right.geometry().left(), right
        if state in ("home", "conversation"):
            fixed += [window.composer, window.composer.send_button, window.composer.attach_button]
        if state == "conversation":
            assert window.conversation.horizontalScrollBar().maximum() == 0
        if state == "home":
            fixed += [window.quick_actions.button(action) for action in Action]
        for widget in fixed:
            assert is_inside(widget, window), type(widget).__name__
        for button in window.findChildren(QPushButton):
            if button.isVisible():
                text_width = button.fontMetrics().horizontalAdvance(button.text())
                assert button.width() >= text_width, button.text()
        for label in window.findChildren(QLabel):
            if not label.isVisible():
                continue
            if label.wordWrap():
                assert label.height() >= label.heightForWidth(label.width()), label.text()
            else:
                assert label.width() >= label.sizeHint().width(), label.text()
    finally:
        window.close()
        window.deleteLater()


@pytest.mark.parametrize("size", SIZES)
def test_home_parts_never_overlap(
    qapp: QApplication, window: MainWindow, size: tuple[int, int]
) -> None:
    window.resize(*size)
    settle(qapp)

    header = window.history_button.parentWidget().geometry()
    parts = [header, window.stack.geometry(), window.composer.geometry()]
    parts += [window.quick_actions.geometry(), window.action_note.geometry()]
    parts += [window.privacy_status.parentWidget().parentWidget().geometry()]

    for above, below in zip(parts, parts[1:]):
        assert above.y() + above.height() <= below.y() + 1, (above, below)
    # Wajah Kaelo selalu punya ruang di atas composer.
    gap = window.composer.y() - window.stack.geometry().bottom()
    assert gap >= 24


@pytest.mark.parametrize("size", [(480, 400), (911, 432)])
def test_return_button_does_not_touch_the_title_bar(
    qapp: QApplication, window: MainWindow, size: tuple[int, int]
) -> None:
    window.set_guidance_active(True)
    window.resize(*size)
    settle(qapp)

    assert window.guide_button.mapTo(window, QPoint()).y() >= 2


def test_animation_stops_when_switched_off(qapp: QApplication, window: MainWindow) -> None:
    assert window.orb.is_animating

    window.settings.animation_switch.setChecked(False)

    assert not window.orb.is_animating


def test_animation_stops_when_minimized(qapp: QApplication, window: MainWindow) -> None:
    window.showMinimized()
    settle(qapp)

    assert not window.orb.is_animating


def test_animation_stops_when_another_window_is_active(
    qapp: QApplication, window: MainWindow
) -> None:
    other = QWidget()
    other.show()
    other.activateWindow()
    settle(qapp)

    assert not window.orb.is_animating

    other.close()
    other.deleteLater()


def test_kaelo_reacts_to_typing_thinking_and_replying(qapp: QApplication) -> None:
    window = make_window(qapp, delay_ms=80)
    assert window.orb.motion.mood is Mood.IDLE

    QTest.keyClicks(window.composer.edit, "Halo")
    assert window.orb.motion.mood is Mood.LISTENING

    QTest.keyClick(window.composer.edit, Qt.Key.Key_Return)
    assert window.orb.motion.mood is Mood.THINKING

    QTest.qWait(160)
    assert window.orb.motion.mood is Mood.HAPPY
    window.close()
    window.deleteLater()


def test_wide_window_keeps_lines_readable(qapp: QApplication, window: MainWindow) -> None:
    window.resize(1707, 912)
    settle(qapp)

    assert window.composer.width() <= 800
    centre = window.composer.mapTo(window, window.composer.rect().center()).x()
    assert abs(centre - window.width() // 2) <= 3


def test_chips_do_not_overlap(qapp: QApplication, window: MainWindow) -> None:
    for width in range(480, 1201, 60):
        window.resize(width, 720)
        settle(qapp)
        boxes = [window.quick_actions.button(action).geometry() for action in Action]
        for index, box in enumerate(boxes):
            assert window.quick_actions.rect().contains(box), width
            assert not any(box.intersects(other) for other in boxes[index + 1 :]), width


@pytest.mark.parametrize(
    "area",
    [
        QRect(0, 0, 911, 464),
        QRect(0, 0, 1707, 960),
        QRect(0, 48, 1280, 672),
        QRect(-1920, 0, 1920, 1032),
        QRect(0, 0, 700, 350),  # kasus B3
    ],
)
def test_initial_geometry_is_inside_the_screen(area: QRect) -> None:
    frame = QSize(2, 32)

    position, client = centered_geometry(area, MainWindow.DEFAULT_SIZE, frame)

    assert area.contains(QRect(position, client + frame))


def worst_contrast_on_orb(
    window: MainWindow, box: QRect, ink: str, *, on_pill: bool = False
) -> float:
    """Kontras terburuk di baris paling dekat bola, saat pendar paling terang."""
    image = QImage(window.size(), QImage.Format.Format_RGB32)
    painter = QPainter(image)
    shape = arrange(window._scene, window.size(), window._measures).orb
    paint_orb(painter, QRectF(window.rect()), shape, Pose(glow=1.2, wobble=0.0))
    if on_pill:
        painter.fillRect(box, with_alpha(Glass.CHIP, Glass.CHIP_ALPHA))
    painter.end()
    middle, reach = box.center().x(), box.width() // 2
    ratios = [
        contrast_ratio(ink, image.pixelColor(x, y).name())
        for x in range(max(0, middle - reach), min(image.width(), middle + reach), 7)
        for y in range(max(0, box.bottom() - 3), min(image.height(), box.bottom() + 1))
    ]
    return min(ratios)


@pytest.mark.parametrize("size", SIZES)
def test_greeting_stays_readable_over_the_halo(
    qapp: QApplication, window: MainWindow, size: tuple[int, int]
) -> None:
    window.resize(*size)
    settle(qapp)
    label = window.home.subtitle if window.home.subtitle.isVisible() else window.home.title
    text_width = min(label.width(), label.fontMetrics().horizontalAdvance(label.text()))
    origin = label.mapTo(window, QPoint((label.width() - text_width) // 2, 0))

    box = QRect(origin, QSize(text_width, label.height()))

    assert worst_contrast_on_orb(window, box, EMBER.text) >= 4.5


@pytest.mark.parametrize("size", SIZES)
def test_messages_stay_readable_over_the_halo(
    qapp: QApplication, window: MainWindow, size: tuple[int, int]
) -> None:
    window.resize(*size)
    send(qapp, window, "Halo")
    area = window.stack.geometry()
    width = min(720, area.width())

    box = QRect(area.center().x() - width // 2, area.y(), width, area.height())

    assert worst_contrast_on_orb(window, box, EMBER.secondary_text) >= 4.5


def test_history_list_is_only_as_tall_as_its_items(qapp: QApplication, window: MainWindow) -> None:
    send(qapp, window, "Pertama")

    window.history_button.click()
    settle(qapp)

    assert window.history.items.height() < 120


@pytest.mark.parametrize("state", ["home", "conversation", "settings"])
@pytest.mark.parametrize("size", SIZES)
def test_fixed_text_stays_readable_over_the_orb(
    qapp: QApplication, window: MainWindow, size: tuple[int, int], state: str
) -> None:
    window.resize(*size)
    if state == "conversation":
        send(qapp, window, "Halo")
    elif state == "settings":
        window.settings_button.click()
    settle(qapp)

    texts = [(window.privacy_status, EMBER.text), (window.demo_label, EMBER.secondary_text)]
    if window.action_note.isVisible():
        texts.append((window.action_note, EMBER.muted_text))
    for label, ink in texts:
        width = min(label.width(), label.fontMetrics().horizontalAdvance(label.text()))
        offset = 0 if label is window.demo_label else (label.width() - width) // 2
        box = QRect(label.mapTo(window, QPoint(offset, 0)), QSize(width, label.height()))
        on_pill = label is window.privacy_status
        assert worst_contrast_on_orb(window, box, ink, on_pill=on_pill) >= 4.5, label.text()
