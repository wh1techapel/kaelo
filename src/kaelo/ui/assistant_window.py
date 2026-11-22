"""Panel utama Kaelo: status, langkah sekarang, form, dan kontrol sesi."""

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from kaelo.ui.widgets import BrandMark, Divider, TextLabel, create_app_icon

GOAL_MAX_LENGTH = 200
SCREEN_MARGIN = 16
SIDE_PADDING = 20
CONTROL_HEIGHT = 36

TARGET_UNAVAILABLE = "Pemilihan jendela belum tersedia"
GUIDE_UNAVAILABLE = "Panduan belum tersedia di versi ini."


def fit_to_screen(area: QRect, preferred: QSize, frame: QSize) -> QSize:
    """Ukuran isi jendela yang muat di area layar setelah title bar dan margin."""
    width = area.width() - frame.width() - 2 * SCREEN_MARGIN
    height = area.height() - frame.height() - 2 * SCREEN_MARGIN
    return preferred.boundedTo(QSize(width, height)).expandedTo(AssistantWindow.MINIMUM_SIZE)


def right_edge_position(area: QRect, outer_size: QSize) -> QPoint:
    """Posisi sudut kiri atas supaya jendela menempel di kanan, tengah vertikal."""
    # Tidak memakai area.right() karena nilainya x + width - 1.
    x = area.x() + area.width() - SCREEN_MARGIN - outer_size.width()
    y = area.y() + (area.height() - outer_size.height()) // 2
    return QPoint(max(area.x(), x), max(area.y(), y))


class AssistantWindow(QWidget):
    """Panel yang tetap bisa diklik. Overlay click-through akan menjadi jendela terpisah."""

    DEFAULT_SIZE = QSize(380, 600)
    MINIMUM_SIZE = QSize(320, 360)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Kaelo")
        self.setWindowIcon(create_app_icon())
        # Supaya instruksi tidak hilang di belakang OBS saat pengguna mengklik OBS.
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumSize(self.MINIMUM_SIZE)
        self.resize(self.DEFAULT_SIZE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())
        layout.addWidget(Divider())
        # Hanya bagian tengah yang scroll, supaya tombol Hentikan selalu terlihat.
        layout.addWidget(self._build_content(), stretch=1)
        layout.addWidget(Divider())
        layout.addWidget(self._build_controls())

        QWidget.setTabOrder(self.scroll_area, self.goal_input)
        self.goal_input.setFocus()

    def show_at_right_edge(self) -> None:
        # Tebal title bar baru diketahui setelah jendela tampil.
        self.show()
        area = self.screen().availableGeometry()
        frame = self.frameGeometry().size() - self.size()
        client = fit_to_screen(area, self.DEFAULT_SIZE, frame)
        self.resize(client)
        self.move(right_edge_position(area, client + frame))

    def _build_header(self) -> QWidget:
        header = QWidget()
        row = QHBoxLayout(header)
        row.setContentsMargins(SIDE_PADDING, 12, SIDE_PADDING, 12)
        row.setSpacing(8)

        self.status_badge = TextLabel("○  Belum mulai", "status", wrap=False)
        self.status_badge.setAccessibleName("Status: Belum mulai")

        row.addWidget(BrandMark())
        row.addWidget(TextLabel("Kaelo", "brand", wrap=False))
        row.addStretch()
        row.addWidget(self.status_badge)
        return header

    def _build_content(self) -> QScrollArea:
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("content")
        self.scroll_area.setAccessibleName("Langkah dan pengaturan panduan")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(SIDE_PADDING - 2, 12, SIDE_PADDING - 2, 12)
        column.setSpacing(8)
        self._add_step(column)
        column.addSpacing(8)
        column.addWidget(Divider())
        column.addSpacing(8)
        self._add_form(column)
        column.addStretch()

        self.scroll_area.setWidget(content)
        return self.scroll_area

    def _add_step(self, column: QVBoxLayout) -> None:
        self.step_title = TextLabel("Belum ada langkah", "step")
        self.step_detail = TextLabel(
            "Instruksi akan muncul di sini, satu langkah setiap kali.", "muted"
        )
        column.addWidget(TextLabel("Langkah sekarang", "caption"))
        column.addWidget(self.step_title)
        column.addWidget(self.step_detail)

    def _add_form(self, column: QVBoxLayout) -> None:
        goal_label = TextLabel("Apa yang mau kamu lakukan?", "field")
        self.goal_input = QLineEdit()
        self.goal_input.setMaxLength(GOAL_MAX_LENGTH)
        self.goal_input.setPlaceholderText("Contoh: Bantu tambahkan webcam ke OBS")
        self.goal_input.setAccessibleName(goal_label.text())
        self.goal_input.setMinimumHeight(CONTROL_HEIGHT)
        goal_label.setBuddy(self.goal_input)

        target_label = TextLabel("Jendela aplikasi", "field")
        self.target_select = QComboBox()
        self.target_select.addItem(TARGET_UNAVAILABLE)
        self.target_select.setAccessibleName(target_label.text())
        self.target_select.setAccessibleDescription(TARGET_UNAVAILABLE)
        self.target_select.setMinimumHeight(CONTROL_HEIGHT)
        # Judul jendela yang panjang tidak boleh memaksa panel melebar.
        self.target_select.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.target_select.setMinimumContentsLength(10)
        self.target_select.setEnabled(False)
        target_label.setBuddy(self.target_select)

        column.addWidget(goal_label)
        column.addWidget(self.goal_input)
        column.addSpacing(8)
        column.addWidget(target_label)
        column.addWidget(self.target_select)

    def _build_controls(self) -> QWidget:
        controls = QWidget()
        column = QVBoxLayout(controls)
        column.setContentsMargins(SIDE_PADDING, 8, SIDE_PADDING, 10)
        column.setSpacing(8)

        self.availability_note = TextLabel(GUIDE_UNAVAILABLE, "caption")
        self.start_button = self._create_unavailable_button("Mulai panduan")
        self.start_button.setObjectName("primary")
        self.pause_button = self._create_unavailable_button("Jeda")
        self.stop_button = self._create_unavailable_button("Hentikan")
        self.privacy_status = TextLabel(
            "Layar tidak diambil dan tidak ada data yang dikirim.", "caption"
        )

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.pause_button)
        row.addWidget(self.stop_button)

        column.addWidget(self.availability_note)
        column.addWidget(self.start_button)
        column.addLayout(row)
        column.addWidget(self.privacy_status)
        return controls

    def _create_unavailable_button(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setMinimumHeight(CONTROL_HEIGHT)
        button.setAccessibleDescription(GUIDE_UNAVAILABLE)
        button.setEnabled(False)
        return button
