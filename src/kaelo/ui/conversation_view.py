"""Tampilan percakapan: gelembung pengguna di kanan, Kaelo di kiri."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from kaelo.tutor.session import Message, Role
from kaelo.ui.theme import Space
from kaelo.ui.widgets import ContentScroll, OrbAvatar, TextLabel

READING_WIDTH = 720  # sekitar 75 karakter per baris
FOLLOW_TOLERANCE = 4
SIMULATED_NAME = "Kaelo (simulasi)"
AI_NAME = "Kaelo"  # jawaban dari AI sungguhan (Gemini), bukan teks tetap


class ConversationView(ContentScroll):
    def __init__(self, parent: QWidget | None = None, *, lead: QWidget | None = None) -> None:
        """`lead` ikut scroll di atas pesan, misalnya langkah sekarang di compact window."""
        super().__init__("Percakapan dengan Kaelo", parent)
        self._follow = True
        self._texts: list[str] = []
        self.speaker = SIMULATED_NAME

        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(Space.L, Space.S, Space.L, Space.L)
        outer.setSpacing(0)
        outer.addStretch(1)
        inner = QWidget()
        inner.setMaximumWidth(READING_WIDTH)
        stack = QVBoxLayout(inner)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(Space.L)
        if lead is not None:
            stack.addWidget(lead)
        # Terpisah dari lead, jadi show_messages tidak ikut membuangnya.
        self._column = QVBoxLayout()
        stack.addLayout(self._column, 1)
        self._column.setSpacing(Space.L)
        self._column.addStretch()
        outer.addWidget(inner, 100)
        outer.addStretch(1)
        self.set_content(page)

        bar = self.verticalScrollBar()
        bar.rangeChanged.connect(self._on_range_changed)
        bar.valueChanged.connect(self._on_scrolled)

    def message_texts(self) -> list[str]:
        return list(self._texts)

    def show_messages(self, messages: list[Message]) -> None:
        while self._column.count() > 1:
            widget = self._column.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._texts.clear()
        self._follow = True
        for message in messages:
            self.add_message(message)

    def scroll_to_top(self) -> None:
        self.verticalScrollBar().setValue(0)
        self._follow = False

    def add_message(self, message: Message) -> None:
        # Pesan sendiri selalu digulir ke bawah. Balasan tidak mengganggu yang sedang membaca.
        if message.role is Role.USER:
            self._follow = True
        row = QWidget(self.widget())
        if message.role is Role.USER:
            self._fill_user_row(row, message.text)
        else:
            self._fill_kaelo_row(row, message.text)
        self._column.insertWidget(self._column.count() - 1, row)
        self._texts.append(message.text)
        row.show()
        if self._follow:
            self._scroll_to_end()

    def _fill_user_row(self, row: QWidget, text: str) -> None:
        line = QHBoxLayout(row)
        line.setContentsMargins(Space.XXXL, 0, 0, 0)
        bubble = QFrame()
        bubble.setProperty("variant", "message_user")
        padding = QVBoxLayout(bubble)
        padding.setContentsMargins(Space.L, Space.M, Space.L, Space.M)
        label = TextLabel(text)
        label.setAccessibleName(f"Kamu: {text}")
        padding.addWidget(label)
        line.addStretch(1)
        line.addWidget(bubble)

    def _fill_kaelo_row(self, row: QWidget, text: str) -> None:
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, Space.L, 0)
        line.setSpacing(Space.M)
        line.addWidget(OrbAvatar(), alignment=Qt.AlignmentFlag.AlignTop)
        body = QVBoxLayout()
        body.setSpacing(Space.XS)
        line.addLayout(body, 1)
        body.addWidget(TextLabel(self.speaker, "eyebrow"))
        label = TextLabel(text)
        label.setAccessibleName(f"{self.speaker}: {text}")
        body.addWidget(label)

    def _scroll_to_end(self) -> None:
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _on_range_changed(self, *_: int) -> None:
        if self._follow:
            self._scroll_to_end()

    def _on_scrolled(self, value: int) -> None:
        self._follow = value >= self.verticalScrollBar().maximum() - FOLLOW_TOLERANCE
