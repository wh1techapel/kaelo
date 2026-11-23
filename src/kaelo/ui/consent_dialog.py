"""Izin sebelum panduan (FR-03, PRD §6.1, §11.1), dan pemilih aplikasi.

R.4 (D-016): dengan `remember`, izin cukup diberikan sekali dan disimpan sampai dicabut di
Pengaturan. Sesudahnya dialog ini hanya muncul sebagai pemilih aplikasi
(`needs_consent=False`), saat Kaelo tidak yakin aplikasi mana yang dimaksud.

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
NO_GOAL_AI = "Belum ditulis. Tulis dulu di chat supaya Kaelo tahu yang kamu butuhkan."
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
TITLE_AI = "Mulai panduan?"
WHAT_HAPPENS_AI = (
    "Kaelo mengecil ke kanan layar, melihat jendela pilihanmu, lalu menandai satu langkah "
    "setiap kali. Kamu yang klik."
)
PRIVACY_AI = (
    "Selama panduan, Kaelo memeriksa jendela ini sekali per detik di komputer ini untuk tahu "
    "kapan kamu sudah klik. Gambar dikirim ke Google {label} saat panduan mulai, saat "
    "tampilannya berubah setelah kamu klik, dan saat kamu menekan Sudah kuklik atau Periksa "
    "lagi. Gambarnya tidak disimpan."
)
PRIVACY_AI_LATER = (
    "Dengan paket berbayar Gemini API, Google tidak memakai gambarnya untuk melatih AI. "
    "Pastikan billing di Google AI Studio aktif."
)
PRIVACY_AI_FREE = (
    "Kamu memakai paket gratis Gemini API: Google boleh memakai gambar ini untuk melatih AI "
    "dan petugasnya bisa melihatnya. Jangan pilih jendela berisi data pribadi."
)
AGE_NOTE = "Fitur AI hanya untuk pengguna 18 tahun ke atas, sesuai aturan Gemini API."
AGREE_AI = "Aku 18 tahun ke atas dan setuju untuk sesi ini"
AGREE_HELP = "Izin hanya berlaku sampai panduan diakhiri."
AGREE_HELP_REMEMBER = "Cukup sekali. Izin disimpan di komputer ini, cabut kapan saja di Pengaturan."
AGREE_REMEMBER = "Aku setuju, jangan tanya lagi"
AGREE_AI_REMEMBER = "Aku 18 tahun ke atas dan setuju, jangan tanya lagi"
TITLE_PICK = "Aplikasi mana yang ingin dibantu?"
WHAT_HAPPENS_PICK = "Kaelo belum yakin aplikasi mana yang kamu maksud. Pilih jendelanya."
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

    def __init__(
        self,
        owner: QWidget,
        find_targets: Callable[[], list[TargetWindow]],
        ai_label: str = "",
        ai_paid: bool = False,
        *,
        remember: bool = False,
    ) -> None:
        super().__init__(owner)
        self._ai_label = ai_label
        self._ai_paid = ai_paid
        self._remember = remember
        self._needs_consent = True
        self._preselect: TargetWindow | None = None
        self._find_targets = find_targets
        self._targets: list[TargetWindow] = []
        self.setWindowTitle("Izin panduan Kaelo")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setAccessibleDescription(f"{self._what_happens()} {self._privacy_now()}")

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

    @property
    def needs_consent(self) -> bool:
        return self._needs_consent

    def ask(
        self,
        goal: str = "",
        *,
        preselect: TargetWindow | None = None,
        needs_consent: bool = True,
    ) -> None:
        """`preselect`: jendela yang ditebak dari tujuan. `needs_consent=False`: hanya memilih."""
        self._preselect = preselect
        self._needs_consent = needs_consent
        self.consent_part.setVisible(needs_consent)
        self.title_label.setText(self._title())
        self.what_label.setText(self._what_happens())
        self.goal.setText(goal or (NO_GOAL_AI if self._ai_label else NO_GOAL))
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
            (self.agree if needs_consent else self.start_button).setFocus()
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
        if self._preselect is not None:
            for index, target in enumerate(self._targets):
                if target.handle == self._preselect.handle:
                    self.target_select.setCurrentIndex(index)
                    break

    def _build_body(self) -> ContentScroll:
        body = ContentScroll("Penjelasan izin panduan")
        self._page = QWidget()
        column = QVBoxLayout(self._page)
        column.setContentsMargins(Space.XL, Space.XL, Space.XL, Space.L)
        column.setSpacing(Space.XS)

        self.title_label = TextLabel(self._title(), "step")
        self.what_label = TextLabel(self._what_happens(), "muted")
        column.addWidget(self.title_label)
        column.addWidget(self.what_label)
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

        # Bagian izin. Disembunyikan saat izin sudah diberikan dan dialog hanya untuk memilih.
        self.consent_part = QWidget()
        outer = column
        column = QVBoxLayout(self.consent_part)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(Space.XS)
        outer.addWidget(self.consent_part)

        column.addWidget(TextLabel("Privasi", "field"))
        column.addWidget(TextLabel(self._privacy_now(), "privacy"))
        if not self._ai_label:
            later = TextLabel(PRIVACY_LATER, "caption")
        elif self._ai_paid:
            later = TextLabel(PRIVACY_AI_LATER, "caption")
        else:
            later = TextLabel(PRIVACY_AI_FREE, "error")  # risiko nyata, jangan disamarkan
        column.addWidget(later)
        column.addWidget(TextLabel(SENSITIVE, "caption"))
        if self._ai_label:
            column.addWidget(TextLabel(AGE_NOTE, "caption"))
        column.addSpacing(Space.M)

        self.agree = QCheckBox(self._agree_text())
        self.agree.setMinimumHeight(ControlHeight.NORMAL)
        self.agree.setAccessibleDescription(self._agree_help())
        column.addWidget(self.agree)
        column.addWidget(TextLabel(self._agree_help(), "caption"))
        self.error = TextLabel(AGREE_MISSING, "error")
        column.addWidget(self.error)
        self.error.hide()
        outer.addStretch()

        body.set_content(self._page)
        return body

    def _what_happens(self) -> str:
        if not self._needs_consent:
            return WHAT_HAPPENS_PICK
        return WHAT_HAPPENS_AI if self._ai_label else WHAT_HAPPENS

    def _title(self) -> str:
        if not self._needs_consent:
            return TITLE_PICK
        return TITLE_AI if self._ai_label else TITLE

    def _agree_text(self) -> str:
        if self._remember:
            return AGREE_AI_REMEMBER if self._ai_label else AGREE_REMEMBER
        return AGREE_AI if self._ai_label else AGREE

    def _agree_help(self) -> str:
        return AGREE_HELP_REMEMBER if self._remember else AGREE_HELP

    def _privacy_now(self) -> str:
        return PRIVACY_AI.format(label=self._ai_label) if self._ai_label else PRIVACY_NOW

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
        if self.agree.isChecked() or not self._needs_consent:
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
        self.agree.setAccessibleDescription(self._agree_help())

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
