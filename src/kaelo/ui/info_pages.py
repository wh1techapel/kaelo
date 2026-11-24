"""Halaman Riwayat dan Pengaturan di dalam main window."""

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeyEvent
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
from kaelo.ui.widgets import ContentScroll, IconButton, TextLabel, create_button

PAGE_WIDTH = 640

SETTINGS = (
    ("Provider AI", "Mock (demo). Tidak ada API yang dipanggil."),
    ("Privasi", "Gambar jendela pilihanmu hanya diambil saat kamu minta dan tidak dikirim."),
    ("Izin panduan", "Diminta setiap kali panduan dimulai."),
    ("Pemakaian AI", "Belum ada permintaan AI."),
    ("Penyimpanan", "Percakapan hanya di memori dan hilang saat Kaelo ditutup."),
    ("Tampilan", "Tema Ember. High Contrast Windows diikuti otomatis."),
    (
        "Batasan",
        "Eksperimental. Fitur AI (Gemini) hanya untuk pengguna 18 tahun ke atas. "
        "Chat dipakai untuk menyebut tujuan. Pertanyaan di Tanya Kaelo dijawab AI.",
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


class OpenOnReturn(QObject):
    """Return membuka item yang terpilih di semua sistem.

    Di macOS, Qt memakai Return di daftar untuk mengedit item, bukan membukanya, jadi tanpa
    ini Riwayat tidak bisa dibuka dengan keyboard di Mac.
    """

    def __init__(self, view: QListWidget, choose: Callable[[QListWidgetItem], None]) -> None:
        super().__init__(view)
        self._view = view
        self._choose = choose
        view.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and self._view.currentItem() is not None
        ):
            self._choose(self._view.currentItem())
            return True
        return False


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
        self._open_on_return = OpenOnReturn(self.items, self._choose)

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
    auto_advance_toggled = Signal(bool)
    revoke_requested = Signal()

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

        # CP7: pengguna yang tidak ingin jendelanya diperiksa tiap detik bisa mematikannya.
        self.column.addSpacing(Space.M)
        self.auto_switch = QCheckBox("Lanjut sendiri setelah kamu klik")
        self.auto_switch.setChecked(True)
        self.auto_switch.setMinimumHeight(ControlHeight.NORMAL)
        auto_explanation = (
            "Selama panduan dengan AI, Kaelo memeriksa jendela aplikasinya sekali per detik di "
            "komputer ini. Saat tampilannya berubah setelah kamu klik, Kaelo memberi langkah "
            "berikutnya. Matikan untuk selalu memakai tombol Sudah kuklik."
        )
        self.auto_switch.setAccessibleDescription(auto_explanation)
        self.auto_switch.toggled.connect(self.auto_advance_toggled)
        self.column.addWidget(self.auto_switch)
        self.column.addWidget(TextLabel(auto_explanation, "caption"))

        self.values: dict[str, TextLabel] = {}
        for name, value in SETTINGS:
            self.column.addSpacing(Space.M)
            self.column.addWidget(TextLabel(name, "field"))
            self.values[name] = TextLabel(value, "muted")
            self.column.addWidget(self.values[name])
            if name == "Izin panduan":
                # Izin sekali (D-016) harus bisa dicabut di tempat yang mudah ditemukan.
                self.revoke_button = create_button("Cabut izin")
                self.revoke_button.setMinimumHeight(ControlHeight.NORMAL)
                self.revoke_button.setAccessibleDescription(
                    "Kaelo akan meminta izin lagi sebelum panduan berikutnya."
                )
                self.revoke_button.clicked.connect(self.revoke_requested)
                self.revoke_button.hide()
                self.column.addWidget(self.revoke_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.column.addStretch()

    def set_value(self, name: str, value: str) -> None:
        self.values[name].setText(value)

    def set_consent(self, text: str, can_revoke: bool) -> None:
        self.set_value("Izin panduan", text)
        self.revoke_button.setVisible(can_revoke)

    def focus_target(self) -> QWidget:
        return self.animation_switch
