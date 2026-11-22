"""Satu sumber state percakapan untuk main window dan compact window.

Semuanya hanya di memori dan hilang saat Kaelo ditutup (K4, PRD §11 poin 7).
"""

from dataclasses import dataclass, field
from enum import StrEnum

from PySide6.QtCore import QObject, Signal

MAX_MESSAGE_LENGTH = 2000
TITLE_LENGTH = 60


class Role(StrEnum):
    USER = "user"
    KAELO = "kaelo"


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


# eq=False: dua percakapan dengan isi sama tetap dua percakapan berbeda.
@dataclass(eq=False)
class Conversation:
    messages: list[Message] = field(default_factory=list)

    @property
    def title(self) -> str:
        if not self.messages:
            return "Percakapan baru"
        return " ".join(self.messages[0].text.split())[:TITLE_LENGTH]


class ConversationSession(QObject):
    message_added = Signal(object, object)  # Conversation, Message
    current_changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._conversations: list[Conversation] = []
        self.current: Conversation | None = None

    def send(self, text: str) -> Conversation | None:
        """Tambahkan pesan pengguna. None berarti pesannya ditolak."""
        cleaned = text.strip()
        if not cleaned or len(cleaned) > MAX_MESSAGE_LENGTH:
            return None
        if self.current is None:
            self.current = Conversation()
            self._conversations.append(self.current)
            # Sebelum pesan masuk, supaya tampilan tidak menggambar pesan pertama dua kali.
            self.current_changed.emit()
        conversation = self.current
        self._add(conversation, Message(Role.USER, cleaned))
        return conversation

    def add_reply(self, conversation: Conversation, text: str) -> None:
        self._add(conversation, Message(Role.KAELO, text))

    def latest_request(self) -> str:
        """Pesan pengguna terakhir di percakapan sekarang, dipakai sebagai tujuan panduan."""
        if self.current is None:
            return ""
        for message in reversed(self.current.messages):
            if message.role is Role.USER:
                return message.text
        return ""

    def add_note(self, text: str) -> None:
        """Pesan Kaelo tanpa pertanyaan, misalnya ringkasan panduan. Membuat percakapan bila perlu."""
        if self.current is None:
            self.current = Conversation()
            self._conversations.append(self.current)
            self.current_changed.emit()
        self._add(self.current, Message(Role.KAELO, text))

    def start_new(self) -> None:
        self.current = None
        self.current_changed.emit()

    def open(self, conversation: Conversation) -> None:
        self.current = conversation
        self.current_changed.emit()

    def history(self) -> list[Conversation]:
        return self._conversations[::-1]

    def _add(self, conversation: Conversation, message: Message) -> None:
        conversation.messages.append(message)
        self.message_added.emit(conversation, message)
