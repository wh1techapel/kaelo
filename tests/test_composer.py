"""Test composer: keyboard, auto-resize, dan semua state."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from kaelo.tutor.session import MAX_MESSAGE_LENGTH
from kaelo.ui.composer import MAX_LINES, Composer
from kaelo.ui.theme import EMBER, apply_theme


@pytest.fixture
def composer(qapp: QApplication) -> Iterator[Composer]:
    apply_theme(qapp, EMBER)
    root = QWidget()
    column = QVBoxLayout(root)
    box = Composer()
    column.addWidget(box)
    column.addStretch()
    root.resize(700, 500)
    root.show()
    root.activateWindow()
    box.edit.setFocus()
    qapp.processEvents()
    yield box
    root.close()
    root.deleteLater()


def settle(qapp: QApplication) -> None:
    for _ in range(4):
        qapp.processEvents()


def sent_messages(composer: Composer) -> list[str]:
    sent: list[str] = []
    composer.submitted.connect(sent.append)
    return sent


# Keyboard


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_enter_sends(composer: Composer, key: Qt.Key) -> None:
    sent = sent_messages(composer)
    QTest.keyClicks(composer.edit, "Halo Kaelo")

    QTest.keyClick(composer.edit, key)

    assert sent == ["Halo Kaelo"]
    # Pemilik composer yang mengosongkan, setelah pesan benar-benar diterima.
    assert composer.text() == "Halo Kaelo"


def test_shift_enter_adds_a_line(composer: Composer) -> None:
    sent = sent_messages(composer)
    QTest.keyClicks(composer.edit, "Satu")

    QTest.keyClick(composer.edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClicks(composer.edit, "Dua")

    assert sent == []
    assert composer.text() == "Satu\nDua"


def test_enter_confirms_ime_instead_of_sending(qapp: QApplication, composer: Composer) -> None:
    sent = sent_messages(composer)
    composer.prefill("Halo ")
    qapp.sendEvent(composer.edit, QInputMethodEvent("ni", []))

    QTest.keyClick(composer.edit, Qt.Key.Key_Return)

    assert sent == []


def test_tab_leaves_the_composer(qapp: QApplication, composer: Composer) -> None:
    composer.prefill("Halo")

    QTest.keyClick(composer.edit, Qt.Key.Key_Tab)

    assert composer.text() == "Halo"
    assert qapp.focusWidget() is composer.send_button


# State


@pytest.mark.parametrize("text", ["", "   ", "\n\n"])
def test_empty_cannot_be_sent(composer: Composer, text: str) -> None:
    sent = sent_messages(composer)
    composer.edit.setPlainText(text)

    QTest.keyClick(composer.edit, Qt.Key.Key_Return)

    assert sent == []
    assert not composer.send_button.isEnabled()


def test_send_button_sends(composer: Composer) -> None:
    sent = sent_messages(composer)
    composer.prefill("Halo")

    composer.send_button.click()

    assert sent == ["Halo"]


def test_loading_blocks_sending_but_not_typing(composer: Composer) -> None:
    sent = sent_messages(composer)
    composer.prefill("Pesan berikutnya")

    composer.set_busy(True)
    QTest.keyClicks(composer.edit, "!")
    QTest.keyClick(composer.edit, Qt.Key.Key_Return)

    assert sent == []
    assert composer.text() == "Pesan berikutnya!"
    assert not composer.send_button.isEnabled()
    assert "simulasi" in composer.hint.text()

    composer.set_busy(False)
    assert composer.send_button.isEnabled()


def test_disabled_explains_why_and_keeps_the_text(composer: Composer) -> None:
    composer.prefill("Draf")

    composer.set_disabled_reason("Sesi sedang dijeda.")

    assert not composer.edit.isEnabled()
    assert not composer.send_button.isEnabled()
    assert composer.hint.text() == "Sesi sedang dijeda."
    assert composer.text() == "Draf"

    composer.set_disabled_reason(None)
    assert composer.edit.isEnabled()


def test_too_long_shows_an_error_without_losing_text(composer: Composer) -> None:
    text = "x" * (MAX_MESSAGE_LENGTH + 5)

    composer.prefill(text)

    assert composer.text() == text
    assert composer.error.isVisible()
    assert not composer.send_button.isEnabled()

    composer.prefill("pendek")
    assert not composer.error.isVisible()


def test_focus_is_shown_on_the_surface(qapp: QApplication, composer: Composer) -> None:
    focused = composer.grab().toImage()

    composer.edit.clearFocus()
    qapp.processEvents()

    assert composer.grab().toImage() != focused


def test_attachment_is_disabled_with_a_reason(composer: Composer) -> None:
    assert not composer.attach_button.isEnabled()
    assert "belum tersedia" in composer.attach_button.accessibleDescription()


def test_controls_have_accessible_names(composer: Composer) -> None:
    assert composer.edit.accessibleName()
    assert composer.edit.accessibleDescription()
    assert composer.send_button.accessibleName() == "Kirim"
    assert composer.attach_button.accessibleName()


# Auto-resize


def test_grows_with_lines_then_scrolls(qapp: QApplication, composer: Composer) -> None:
    heights = []
    for count in range(1, MAX_LINES + 4):
        composer.prefill("\n".join(f"baris {i}" for i in range(count)))
        settle(qapp)
        heights.append(composer.edit.height())
        if count <= MAX_LINES:
            assert composer.edit.verticalScrollBar().maximum() == 0, count

    assert heights == sorted(heights)
    assert heights[MAX_LINES - 1] > heights[0]
    assert heights[-1] == heights[MAX_LINES - 1]
    assert composer.edit.verticalScrollBar().maximum() > 0


def test_wrapped_text_also_grows(qapp: QApplication, composer: Composer) -> None:
    composer.edit.set_min_lines(1)
    settle(qapp)
    before = composer.edit.height()

    composer.prefill("https://example.com/" + "a" * 300)
    settle(qapp)

    assert composer.edit.height() > before


def test_shrinks_again_after_clearing(qapp: QApplication, composer: Composer) -> None:
    settle(qapp)
    empty = composer.edit.height()
    composer.prefill("1\n2\n3\n4\n5")
    settle(qapp)

    composer.clear()
    settle(qapp)

    assert composer.edit.height() == empty


# Privasi


def test_dropped_files_are_not_accepted(composer: Composer) -> None:
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile("C:/Dokumen/rahasia.pdf")])
    data.setText("file:///C:/Dokumen/rahasia.pdf")

    assert not composer.edit.canInsertFromMimeData(data)
    composer.edit.insertFromMimeData(data)
    assert composer.text() == ""


def test_pasted_html_becomes_plain_text(composer: Composer) -> None:
    data = QMimeData()
    data.setHtml('<b>tebal</b><img src="file://server/x.png">')
    data.setText("tebal")

    composer.edit.insertFromMimeData(data)

    assert composer.text() == "tebal"


def test_height_follows_dense_in_the_same_frame(qapp: QApplication, composer: Composer) -> None:
    # Main window mengukur composer tepat setelah set_dense, sebelum layout diproses.
    composer.heightForWidth(460)  # mengisi cache layout
    composer.set_dense(True)
    measured = composer.heightForWidth(460)
    settle(qapp)

    assert measured == composer.heightForWidth(460)
