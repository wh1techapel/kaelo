"""Izin per sesi sebelum panduan demo (FR-03, PRD §6.1).

Memakai open(), bukan exec(): tanpa event loop bersarang, sehingga menutup Kaelo saat
dialog terbuka tetap aman.

Daftar berisi jendela aplikasi apa pun yang terbuka (D-014). Judulnya hanya dibaca untuk
ditampilkan di sini, tidak di-log dan tidak dikirim.
"""

from collections.abc import Callable
from math import ceil

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from kaelo.screen.windows import TargetWindow
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.title_bar import style_title_bar
from kaelo.ui.widgets import ContentScroll, Divider, TextLabel, create_button

WIDTH = 440
MINIMUM_SIZE = QSize(340, 180)
SCREEN_MARGIN = Space.L

TITLE = "Mulai panduan demo?"
WHAT_HAPPENS = (
    "Kaelo mengecil ke kanan layar dan menandai langkah di jendela pilihanmu. "
    "AI belum tersambung, jadi langkahnya contoh dan kotak DEMO bukan posisi tombol "
    "yang sebenarnya."
)
NO_GOAL = "Belum ditulis. Demo memakai contoh menambahkan webcam di OBS."
TARGET_HELP = "Jendela yang ingin kamu dibantu. Judulnya hanya dibaca di komputer ini."
NO_TARGET = "Tidak ada jendela aplikasi yang terbuka"
TARGET_MISSING = "Buka aplikasi yang ingin dibantu, lalu klik Muat ulang."
SENSITIVE = (
    "Hindari jendela berisi data rahasia, seperti aplikasi bank atau pengelola password. "
    "Kaelo tidak pernah meminta password atau kode OTP."
)
RELOAD = "Muat ulang"
PRIVACY_NOW = (
    "Gambar jendela ini hanya diambil saat kamu menekan Ambil contoh layar. "
    "Gambarnya tetap di komputer ini, tidak disimpan dan tidak dikirim."
)
PRIVACY_LATER = (
    "Saat AI tersedia, gambar jendela pilihanmu bisa dikirim ke Gemini dan "
    "izin akan diminta lagi."
)
AGREE = "Aku setuju untuk sesi demo ini"
AGREE_HELP = "Izin hanya berlaku sampai panduan diakhiri."
AGREE_MISSING = "Centang persetujuan dulu untuk memulai."


def dialog_geometry(
    area: QRect, owner: QRect, preferred: QSize, frame: QSize
) -> tuple[QPoint, QSize]:
    """Di tengah pemiliknya, tetapi selalu utuh di dalam layar."""
    margin = QSize(2 * SCREEN_MARGIN, 2 * SCREEN_MARGIN)
    client = preferred.boundedTo(area.size() - frame - margin).expandedTo(QSize(1, 1))
    outer = client + frame
    x = owner.x() + (owner.width() - outer.width()) // 2
    y = owner.y() + (owner.height() - outer.height()) // 2
    x = max(area.x(), min(x, area.x() + area.width() - outer.width()))
    y = max(area.y(), min(y, area.y() + area.height() - outer.height()))
    return QPoint(x, y), client


class ConsentDialog(QDialog):
    """Selalu mulai tanpa centang. Izin sesi lalu tidak pernah dipakai ulang."""

    def __init__(self, owner: QWidget, find_targets: Callable[[], list[TargetWindow]]) -> None:
        super().__init__(owner)
        self._find_targets = find_targets
        self._targets: list[TargetWindow] = []
        self.setWindowTitle("Izin panduan Kaelo")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setAccessibleDescription(f"{WHAT_HAPPENS} {PRIVACY_NOW}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        # Tombol tidak ikut scroll, supaya Batal selalu terjangkau.
        self.body = self._build_body()
        layout.addWidget(self.body, stretch=1)
        self._divider = Divider()
        layout.addWidget(self._divider)
        self._footer = self._build_footer()
        layout.addWidget(self._footer)
        # Harus setelah tombol masuk dialog. Sebelum itu setDefault tidak dikenali dan
        # Enter menekan tombol autoDefault pertama, yaitu Batal.
        self.start_button.setDefault(True)

        self.agree.toggled.connect(self._clear_error)
        self.reload_button.clicked.connect(self.reload_targets)
        self.cancel_button.clicked.connect(self.reject)
        self.start_button.clicked.connect(self._try_start)

    def ask(self, goal: str = "") -> None:
        self.goal.setText(goal or NO_GOAL)
        self.goal.setProperty("role", "" if goal else "muted")
        self.goal.style().unpolish(self.goal)
        self.goal.style().polish(self.goal)
        self.agree.setChecked(False)
        self.reload_targets()
        self._clear_error()
        fits = self._place()
        self.open()
        self.activateWindow()
        self.body.verticalScrollBar().setValue(0)
        if fits:
            self.agree.setFocus()
        else:
            # Centangnya di luar pandangan. Fokus ke penjelasan, bisa digulir dengan panah.
            self.body.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.body.setFocus()

    def selected_target(self) -> TargetWindow | None:
        index = self.target_select.currentIndex()
        if not self._targets or index < 0:
            return None
        return self._targets[index]

    def reload_targets(self) -> None:
        self._targets = self._find_targets()
        self.target_select.clear()
        if self._targets:
            for index, target in enumerate(self._targets):
                self.target_select.addItem(target.title)
                # Judul panjang terpotong di combo. Tooltip menampilkan utuhnya.
                self.target_select.setItemData(index, target.title, Qt.ItemDataRole.ToolTipRole)
        else:
            self.target_select.addItem(NO_TARGET)
        self.target_select.setEnabled(bool(self._targets))
        self.target_error.hide()

    def _build_body(self) -> ContentScroll:
        body = ContentScroll("Penjelasan izin panduan")
        self._page = QWidget()
        column = QVBoxLayout(self._page)
        column.setContentsMargins(Space.XL, Space.XL, Space.XL, Space.L)
        column.setSpacing(Space.XS)

        column.addWidget(TextLabel(TITLE, "step"))
        column.addWidget(TextLabel(WHAT_HAPPENS, "muted"))
        column.addSpacing(Space.L)

        column.addWidget(TextLabel("Tujuan", "field"))
        self.goal = TextLabel(NO_GOAL)
        self.goal.setAccessibleName("Tujuan panduan")
        column.addWidget(self.goal)
        column.addSpacing(Space.M)

        target_label = TextLabel("Jendela aplikasi", "field")
        self.target_select = QComboBox()
        # Judul jendela bisa panjang. Tanpa ini combo melebarkan dialog keluar layar.
        self.target_select.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.target_select.setMinimumContentsLength(12)
        self.target_select.setAccessibleName(target_label.text())
        self.target_select.setAccessibleDescription(TARGET_HELP)
        self.target_select.setMinimumHeight(ControlHeight.NORMAL)
        target_label.setBuddy(self.target_select)
        self.reload_button = create_button(RELOAD)
        self.reload_button.setMinimumHeight(ControlHeight.NORMAL)
        self.reload_button.setAccessibleDescription("Cari lagi jendela aplikasi yang terbuka.")
        target_row = QHBoxLayout()
        target_row.setSpacing(Space.S)
        target_row.addWidget(self.target_select, stretch=1)
        target_row.addWidget(self.reload_button)
        column.addWidget(target_label)
        column.addLayout(target_row)
        column.addWidget(TextLabel(TARGET_HELP, "caption"))
        self.target_error = TextLabel(TARGET_MISSING, "error")
        column.addWidget(self.target_error)
        self.target_error.hide()
        column.addSpacing(Space.M)

        column.addWidget(TextLabel("Privasi", "field"))
        column.addWidget(TextLabel(PRIVACY_NOW, "privacy"))
        column.addWidget(TextLabel(PRIVACY_LATER, "caption"))
        column.addWidget(TextLabel(SENSITIVE, "caption"))
        column.addSpacing(Space.M)

        self.agree = QCheckBox(AGREE)
        self.agree.setMinimumHeight(ControlHeight.NORMAL)
        self.agree.setAccessibleDescription(AGREE_HELP)
        column.addWidget(self.agree)
        column.addWidget(TextLabel(AGREE_HELP, "caption"))
        self.error = TextLabel(AGREE_MISSING, "error")
        column.addWidget(self.error)
        self.error.hide()
        column.addStretch()

        body.set_content(self._page)
        return body

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("controls")
        row = QHBoxLayout(footer)
        row.setContentsMargins(Space.XL, Space.M, Space.XL, Space.M)
        row.setSpacing(Space.S)
        self.cancel_button = create_button("Batal")
        self.start_button = create_button("Mulai panduan", ButtonVariant.PRIMARY)
        row.addStretch()
        row.addWidget(self.cancel_button)
        row.addWidget(self.start_button)
        return footer

    def _try_start(self) -> None:
        if self.selected_target() is None:
            self.target_error.show()
            self.reload_button.setFocus()
            QTimer.singleShot(0, lambda: self._reveal(self.target_error))
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, TARGET_MISSING))
            return
        if self.agree.isChecked():
            self.accept()
            return
        self.error.show()
        self.agree.setAccessibleDescription(f"{AGREE_MISSING} {AGREE_HELP}")
        self.agree.setFocus()
        # Tinggi isi baru berubah setelah event loop memproses label error.
        QTimer.singleShot(0, lambda: self._reveal(self.error))
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, AGREE_MISSING))

    def _reveal(self, label: QWidget) -> None:
        if label.isVisible():
            self.body.ensureWidgetVisible(label, 0, Space.S)

    def _clear_error(self, *_: object) -> None:
        self.error.hide()
        self.agree.setAccessibleDescription(AGREE_HELP)

    def _available_area(self) -> QRect:
        return self.parentWidget().screen().availableGeometry()

    def _place(self) -> bool:
        """True jika seluruh isi muat tanpa scroll."""
        self.winId()  # frame native diketahui sebelum tampil, supaya tidak berkedip
        margins = self.windowHandle().frameMargins()
        frame = QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

        self.ensurePolished()
        for child in self.findChildren(QWidget):
            child.ensurePolished()
        # Cadangkan garis fokus area scroll dan ruang untuk pesan error.
        inner = WIDTH - 2 * Space.XS
        content = self._page.layout().totalHeightForWidth(inner)
        error = 2 * (self.error.heightForWidth(inner - 2 * Space.XL) + Space.XS)
        fixed = self._divider.height() + self._footer.sizeHint().height() + Space.S
        preferred = QSize(WIDTH, ceil(content + error + fixed))

        area, owner = self._available_area(), self.parentWidget().frameGeometry()
        position, client = dialog_geometry(area, owner, preferred, frame)
        self.setMinimumSize(MINIMUM_SIZE.boundedTo(client))
        self.resize(client)
        self.move(position)
        return client.height() >= preferred.height()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        style_title_bar(self)
