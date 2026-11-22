"""Halaman Riwayat dan Pengaturan di dalam main window."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kaelo.tutor.session import Conversation
from kaelo.ui.icons import Icon
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.widgets import ContentScroll, IconButton, TextLabel

PAGE_WIDTH = 640

SETTINGS = (
    ("Provider AI", "Mock (demo). Tidak ada API yang dipanggil."),
    ("Privasi", "Gambar jendela pilihanmu hanya diambil saat kamu minta dan tidak dikirim."),
    ("Penyimpanan", "Percakapan hanya di memori dan hilang saat Kaelo ditutup."),
    ("Tampilan", "Tema Ember. High Contrast Windows diikuti otomatis."),
    (
        "Batasan",
        "Eksperimental. Fitur AI (Gemini) hanya untuk pengguna 18 tahun ke atas. "
        "Chat belum memakai AI, hanya panduan di layar.",
    ),
)


class _Page(ContentScroll):
    back_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(Space.L, Space.S, Space.L, Space.L)
        outer.addStretch(1)
        inner = QWidget()
        inner.setMaximumWidth(PAGE_WIDTH)
        self.column = QVBoxLayout(inner)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(Space.S)
        outer.addWidget(inner, 100)
        outer.addStretch(1)

        heading = QHBoxLayout()
        heading.setSpacing(Space.S)
        self.column.addLayout(heading)
        self.back_button = IconButton(Icon.BACK, ButtonVariant.GHOST)
        self.back_button.setFixedSize(ControlHeight.ICON, ControlHeight.ICON)
        self.back_button.setAccessibleName("Kembali")
        self.back_button.setToolTip("Kembali (Esc)")
        self.back_button.clicked.connect(self.back_requested)
        heading.addWidget(self.back_button)
        heading.addWidget(TextLabel(title, "display"), 1)

        self.set_content(page)


class HistoryPage(_Page):
    chosen = Signal(object)  # Conversation

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Riwayat", parent)
        self._conversations: list[Conversation] = []

        self.note = TextLabel("Riwayat hanya ada di memori dan hilang saat Kaelo ditutup.", "muted")
        self.empty = TextLabel("Belum ada percakapan. Kembali, lalu tulis tujuanmu.", "body")
        self.items = QListWidget()
        self.items.setObjectName("history")
        self.items.setAccessibleName("Daftar percakapan")
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items.setTextElideMode(Qt.TextElideMode.ElideRight)

        self.column.addWidget(self.note)
        self.column.addSpacing(Space.M)
        self.column.addWidget(self.empty)
        self.column.addWidget(self.items)
        self.column.addStretch()

        self.items.itemClicked.connect(self._choose)
        self.items.itemActivated.connect(self._choose)

    def show_history(self, conversations: list[Conversation]) -> None:
        self._conversations = list(conversations)
        self.items.clear()
        for conversation in conversations:
            # Item QListWidget plain text, jadi judul dari pengguna aman.
            self.items.addItem(f"{conversation.title}  ({len(conversation.messages)} pesan)")
        if conversations:
            self.items.setCurrentRow(0)
            self._fit_items()
        self.items.setVisible(bool(conversations))
        self.empty.setVisible(not conversations)

    def focus_target(self) -> QWidget:
        return self.items if self._conversations else self.back_button

    def _fit_items(self) -> None:
        # Setinggi isinya. Kalau panjang, halaman yang scroll, bukan daftar di dalamnya.
        self.items.ensurePolished()
        rows = sum(self.items.sizeHintForRow(row) for row in range(self.items.count()))
        self.items.setFixedHeight(rows + 2 * self.items.frameWidth() + Space.XS)

    def _choose(self, item: QListWidgetItem) -> None:
        row = self.items.row(item)
        if 0 <= row < len(self._conversations):
            self.chosen.emit(self._conversations[row])


class SettingsPage(_Page):
    animation_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Pengaturan", parent)
        self.column.addSpacing(Space.M)
        self.animation_switch = QCheckBox("Animasi Kaelo")
        self.animation_switch.setChecked(True)
        self.animation_switch.setMinimumHeight(ControlHeight.NORMAL)
        explanation = (
            "Matikan kalau mengganggu atau untuk menghemat daya. "
            "Animasi juga berhenti sendiri saat Kaelo tidak aktif."
        )
        self.animation_switch.setAccessibleDescription(explanation)
        self.animation_switch.toggled.connect(self.animation_toggled)
        self.column.addWidget(self.animation_switch)
        self.column.addWidget(TextLabel(explanation, "caption"))

        self.values: dict[str, TextLabel] = {}
        for name, value in SETTINGS:
            self.column.addSpacing(Space.M)
            self.column.addWidget(TextLabel(name, "field"))
            self.values[name] = TextLabel(value, "muted")
            self.column.addWidget(self.values[name])
        self.column.addStretch()

    def set_value(self, name: str, value: str) -> None:
        self.values[name].setText(value)

    def focus_target(self) -> QWidget:
        return self.animation_switch
