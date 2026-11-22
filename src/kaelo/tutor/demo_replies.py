"""Balasan simulasi sampai provider AI ada di CP5. Tanpa jaringan dan tanpa API."""

from PySide6.QtCore import QObject, QTimer, Signal

from kaelo.tutor.session import Conversation, ConversationSession

# Cukup lama supaya state berpikir terbaca, tanpa terasa lambat.
REPLY_DELAY_MS = 1100

NOT_CONNECTED = (
    "AI belum terhubung, jadi aku belum bisa memahami atau menjawab pesan ini. "
    "Versi ini disiapkan untuk satu alur dulu: menambahkan webcam ke OBS. "
    "Pilih “Lihat alur kerja” di halaman awal untuk melihatnya."
)
# Untuk mini-chat: di sana tidak ada halaman awal dan ruangnya sempit.
STEP_QUESTION_REPLY = (
    "AI belum terhubung, jadi aku belum bisa menjawab pertanyaan ini. "
    "Langkah di atas masih simulasi."
)
WORKFLOW_OVERVIEW = (
    "Alur yang disiapkan: tambah webcam ke OBS 32.1.\n\n"
    "Sources → tombol + → Video Capture Device → beri nama → pilih kamera → OK.\n\n"
    "Ini gambaran umum. Aku tidak membaca layar kamu, jadi posisi tombol di OBS-mu bisa berbeda."
)


class DemoResponder(QObject):
    busy_changed = Signal(bool)

    def __init__(self, session: ConversationSession, delay_ms: int = REPLY_DELAY_MS) -> None:
        super().__init__(session)
        self._session = session
        self._waiting: tuple[Conversation, str] | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(delay_ms)
        self._timer.timeout.connect(self._finish)

    @property
    def is_busy(self) -> bool:
        return self._waiting is not None

    def respond(self, conversation: Conversation, text: str = NOT_CONNECTED) -> bool:
        """False berarti masih ada balasan lain. Hanya satu request aktif (PRD §6.3)."""
        if self._waiting is not None:
            return False
        # Balasan kembali ke percakapan yang bertanya, walau pengguna sudah pindah.
        self._waiting = (conversation, text)
        self._timer.start()
        self.busy_changed.emit(True)
        return True

    def _finish(self) -> None:
        if self._waiting is None:
            return
        conversation, text = self._waiting
        self._waiting = None
        self.busy_changed.emit(False)
        self._session.add_reply(conversation, text)
