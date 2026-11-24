"""Kotak pesan multiline yang membesar mengikuti isi."""

from math import ceil

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import (
    QFocusEvent,
    QInputMethodEvent,
    QKeyEvent,
    QResizeEvent,
    QTextCursor,
    QTextOption,
)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from kaelo.tutor.session import MAX_MESSAGE_LENGTH
from kaelo.ui.icons import Icon
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.widgets import ElevatedSurface, IconButton, TextLabel

MAX_LINES = 6
MAX_LINES_DENSE = 3
HINT_MIN_WIDTH = 560  # lebih sempit dari ini, petunjuk keyboard disembunyikan

PLACEHOLDER = "Tulis permintaanmu..."
KEYBOARD_HINT = "Enter kirim, Shift+Enter baris baru"
BUSY_HINT = "Kaelo sedang menyiapkan jawaban simulasi."
BUSY_SHORT = "Menyiapkan jawaban..."
ATTACH_UNAVAILABLE = "Lampiran belum tersedia"


class MessageEdit(QPlainTextEdit):
    submitted = Signal()
    focus_changed = Signal(bool)
    height_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._composing = False
        self._min_lines = 2
        self._max_lines = MAX_LINES
        self.setProperty("variant", "composer")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setTabChangesFocus(True)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.textChanged.connect(self.fit_height)

    def set_min_lines(self, lines: int) -> None:
        self._min_lines = lines
        self.fit_height()

    def set_max_lines(self, lines: int) -> None:
        self._max_lines = lines
        self.fit_height()

    def fit_height(self) -> None:
        # Tinggi dokumen QPlainTextEdit dihitung dalam paragraf, jadi baris visual dihitung sendiri.
        self.ensurePolished()
        layout = self.document().documentLayout()
        lines = 0
        block = self.document().firstBlock()
        while block.isValid() and lines <= self._max_lines:
            layout.blockBoundingRect(block)  # memaksa Qt menata blok ini
            lines += max(1, block.layout().lineCount())
            block = block.next()

        shown = min(max(lines, self._min_lines), self._max_lines)
        policy = Qt.ScrollBarPolicy
        overflow = lines > self._max_lines
        self.setVerticalScrollBarPolicy(
            policy.ScrollBarAsNeeded if overflow else policy.ScrollBarAlwaysOff
        )
        margin = self.document().documentMargin()
        padding = self.height() - self.viewport().height() if self.isVisible() else 0
        # Dokumen menata baris setinggi ascent + descent. Di font dengan leading negatif
        # (runner Windows CI) itu lebih tinggi dari lineSpacing, dan baris terakhir tergulir.
        metrics = self.fontMetrics()
        line = max(metrics.lineSpacing(), metrics.height())
        height = ceil(shown * line + 2 * margin + padding) + 1
        if height != self.maximumHeight():
            self.setFixedHeight(height)
            self.height_changed.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() not in (Qt.Key.Key_Return, Qt.Key.Key_Enter) or self._composing:
            super().keyPressEvent(event)
        elif event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.insertPlainText("\n")
            self.ensureCursorVisible()
        elif not event.isAutoRepeat():
            self.submitted.emit()

    def inputMethodEvent(self, event: QInputMethodEvent) -> None:
        # Selama IME menyusun kata, Enter berarti memilih kata, bukan kirim.
        self._composing = bool(event.preeditString())
        super().inputMethodEvent(event)

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self.focus_changed.emit(False)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.fit_height()

    def canInsertFromMimeData(self, source: QMimeData) -> bool:
        # File yang di-drop akan menempelkan path pribadi. Lampiran belum didukung.
        if any(url.isLocalFile() for url in source.urls()):
            return False
        return source.hasText()

    def insertFromMimeData(self, source: QMimeData) -> None:
        if self.canInsertFromMimeData(source):
            self.insertPlainText(source.text())


class Composer(ElevatedSurface):
    submitted = Signal(str)
    height_changed = Signal()
    changed = Signal()  # isi atau fokus berubah

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        short: bool = False,
        placeholder: str = PLACEHOLDER,
    ) -> None:
        """`short`: satu baris dengan tombol kirim di sampingnya, untuk compact window."""
        super().__init__(parent)
        self._short = short
        self._placeholder = placeholder
        self._busy = False
        self._dense: bool | None = None
        self._disabled_reason: str | None = None
        self._notice: str | None = None

        self._column = QVBoxLayout(self)
        self._column.setSpacing(Space.XS)

        self.edit = MessageEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setAccessibleName("Pesan untuk Kaelo")
        self.edit.setAccessibleDescription(KEYBOARD_HINT)
        if short:
            input_row = QHBoxLayout()
            input_row.setSpacing(Space.S)
            self._column.addLayout(input_row)
            input_row.addWidget(self.edit, stretch=1)
        else:
            # Langsung di kolom. Layout bertingkat menyimpan tinggi lama, sedangkan main
            # window mengukur composer sebelum layout sempat diproses.
            self._column.addWidget(self.edit)

        row = QHBoxLayout()
        row.setSpacing(Space.S)
        self._column.addLayout(row)

        self.attach_button = IconButton(Icon.PAPERCLIP, ButtonVariant.GHOST)
        self.attach_button.setAccessibleName("Lampirkan")
        self.attach_button.setAccessibleDescription(ATTACH_UNAVAILABLE)
        self.attach_button.setToolTip(ATTACH_UNAVAILABLE)
        self.attach_button.setEnabled(False)

        alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        self.hint = TextLabel(KEYBOARD_HINT, "caption")
        self.hint.setAlignment(alignment)
        self.error = TextLabel("", "error")
        self.error.setAlignment(alignment)

        self.send_button = IconButton(Icon.ARROW_UP, ButtonVariant.SEND)
        self.send_button.setAccessibleName("Kirim")
        self.send_button.setToolTip("Kirim (Enter)")

        row.addWidget(self.attach_button)
        row.addWidget(self.hint, stretch=1)
        row.addWidget(self.error, stretch=1)
        if short:
            input_row.addWidget(self.send_button, alignment=Qt.AlignmentFlag.AlignBottom)
            self.attach_button.hide()
            # Pesan error tidak boleh masuk ke lengkungan sudut composer.
            row.setContentsMargins(0, 0, Space.M, 0)
        else:
            row.addWidget(self.send_button)

        self.edit.submitted.connect(self._submit)
        self.edit.textChanged.connect(self._on_text_changed)
        self.edit.focus_changed.connect(self._on_focus_changed)
        self.edit.height_changed.connect(self.height_changed)
        self.send_button.clicked.connect(self._submit)

        self.set_dense(short)
        self._refresh()

    def text(self) -> str:
        return self.edit.toPlainText()

    def prefill(self, text: str, cursor_at: int | None = None) -> None:
        self.edit.setPlainText(text)
        cursor = self.edit.textCursor()
        if cursor_at is None:
            cursor.movePosition(QTextCursor.MoveOperation.End)
        else:
            cursor.setPosition(cursor_at)
        self.edit.setTextCursor(cursor)
        self.edit.setFocus()

    def clear(self) -> None:
        self.edit.clear()

    def show_notice(self, text: str) -> None:
        self._notice = text
        self._refresh()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._refresh()

    def set_disabled_reason(self, reason: str | None) -> None:
        self._disabled_reason = reason
        self.edit.setEnabled(reason is None)
        self._refresh()

    def set_dense(self, dense: bool) -> None:
        if dense == self._dense:
            return
        self._dense = dense
        if dense:
            self._column.setContentsMargins(Space.M, Space.XS, Space.S, Space.XS)
        else:
            self._column.setContentsMargins(Space.L, Space.M, Space.M, Space.M)
        side = ControlHeight.CHIP_DENSE if dense else ControlHeight.ICON
        for button in (self.attach_button, self.send_button):
            button.setFixedSize(side, side)
        self.edit.set_max_lines(MAX_LINES_DENSE if dense else MAX_LINES)
        self.edit.set_min_lines(1 if dense else 2)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self._refresh()

    def _can_send(self) -> bool:
        length = len(self.text().strip())
        available = not self._busy and self._disabled_reason is None
        return available and 0 < length <= MAX_MESSAGE_LENGTH

    def _submit(self) -> None:
        if self._can_send():
            # Tidak dikosongkan di sini: hanya setelah pemiliknya benar-benar menerima.
            self.submitted.emit(self.text().strip())

    def _on_text_changed(self) -> None:
        self._notice = None
        self._refresh()
        self.changed.emit()

    def _on_focus_changed(self, focused: bool) -> None:
        self.set_focused(focused)
        self.changed.emit()

    def _refresh(self) -> None:
        length = len(self.text().strip())
        too_long = length > MAX_MESSAGE_LENGTH
        self.send_button.setEnabled(self._can_send())

        if too_long:
            self.error.setText(f"{length}/{MAX_MESSAGE_LENGTH} karakter. Ringkas dulu pesannya.")
        busy_hint = BUSY_HINT if self._busy else None
        if self._short:
            # Di window kecil status sibuk masuk placeholder, supaya layout tidak melompat.
            self.edit.setPlaceholderText(BUSY_SHORT if self._busy else self._placeholder)
            busy_hint = None
        message = self._disabled_reason or busy_hint or self._notice
        if message is None:
            message = KEYBOARD_HINT if self.width() >= HINT_MIN_WIDTH else ""
        self.hint.setText(message)
        self.hint.setVisible(not too_long and (bool(message) or not self._short))
        self.error.setVisible(too_long)
