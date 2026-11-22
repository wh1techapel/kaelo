"""Contoh layar di compact window (CP3): tombol, preview lokal, dan izin kirim yang belum aktif.

Panel ini hanya menampilkan. Pengambilan gambar diminta lewat `capture_requested` dan
dikerjakan WindowCoordinator, yang tahu jendela target dan jendela Kaelo.
"""

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
    QImage,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QCheckBox, QSizePolicy, QVBoxLayout, QWidget

from kaelo.screen.capture import Snapshot
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.widgets import TextLabel, create_button

CAPTURE = "Ambil contoh layar"
CAPTURE_AGAIN = "Ambil ulang"
CAPTURE_HELP = "Ambil gambar jendela pilihanmu sekarang. Gambarnya hanya ada di komputer ini."
PREVIEW_NAME = "Contoh layar"
LOCAL_ONLY = "Hanya di komputer ini, tidak disimpan."
SEND_TO_AI = "Izinkan gambar ini dikirim ke AI"
SEND_UNAVAILABLE = "Belum bisa dipilih. AI belum tersambung, jadi gambar tidak dikirim."
PREVIEW_MAX_HEIGHT = 220
# Preview cukup sebesar ini. Gambar asli tetap utuh di Snapshot untuk AI nanti.
PREVIEW_MAX_WIDTH = 640


def describe(snapshot: Snapshot) -> str:
    size = snapshot.rect.size()
    return (
        f"{size.width()} x {size.height()} px, skala {round(snapshot.scale * 100)}%, "
        f"diambil {snapshot.taken_at:%H.%M.%S}."
    )


class SnapshotPreview(QWidget):
    """Gambar diperkecil dengan rasio tetap. Tingginya mengikuti lebar."""

    def __init__(self) -> None:
        super().__init__()
        self._image = QImage()
        self.setAccessibleName(PREVIEW_NAME)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def set_image(self, image: QImage) -> None:
        if image.width() > PREVIEW_MAX_WIDTH:
            image = image.scaledToWidth(PREVIEW_MAX_WIDTH, Qt.TransformationMode.SmoothTransformation)
        self._image = image
        self.updateGeometry()
        self.update()

    def clear(self) -> None:
        self._image = QImage()
        self.updateGeometry()

    @property
    def has_image(self) -> bool:
        return not self._image.isNull()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        if self._image.isNull():
            return 0
        return min(PREVIEW_MAX_HEIGHT, round(width * self._image.height() / self._image.width()))

    def sizeHint(self) -> QSize:
        width = 300
        return QSize(width, self.heightForWidth(width))

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._image.isNull():
            return
        size = self._image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        box = QRectF(0, 0, size.width(), size.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(box, self._image)
        # Garis tipis supaya batas gambar terlihat di atas OBS yang juga gelap.
        painter.setPen(QPen(self.palette().mid().color(), 1))
        painter.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))
        painter.end()


class SnapshotPanel(QWidget):
    capture_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, Space.S, 0, 0)
        column.setSpacing(Space.XS)

        self.capture_button = create_button(CAPTURE, ButtonVariant.GHOST)
        self.capture_button.setAccessibleDescription(CAPTURE_HELP)
        self.capture_button.clicked.connect(self.capture_requested)
        self.problem = TextLabel("", "error")
        self.problem.hide()
        self.preview = SnapshotPreview()
        self.preview.hide()
        self.details = TextLabel("", "caption")
        self.details.hide()
        self.send_to_ai = QCheckBox(SEND_TO_AI)
        self.send_to_ai.setMinimumHeight(ControlHeight.NORMAL)
        self.send_to_ai.setEnabled(False)
        self.send_to_ai.setAccessibleDescription(SEND_UNAVAILABLE)
        self.send_note = TextLabel(SEND_UNAVAILABLE, "caption")
        self._extras = (self.preview, self.details, self.send_to_ai, self.send_note)

        column.addWidget(self.capture_button, alignment=Qt.AlignmentFlag.AlignLeft)
        column.addWidget(self.problem)
        column.addWidget(self.preview)
        column.addWidget(self.details)
        column.addWidget(self.send_to_ai)
        column.addWidget(self.send_note)
        self.clear()

    def show_snapshot(self, snapshot: Snapshot) -> None:
        self.problem.hide()
        self.preview.set_image(snapshot.image)
        text = f"{describe(snapshot)} {LOCAL_ONLY}"
        self.details.setText(text)
        self.preview.setAccessibleDescription(text)
        self.send_to_ai.setChecked(False)
        for widget in self._extras:
            widget.show()
        self.capture_button.setText(CAPTURE_AGAIN)
        self._announce(f"{PREVIEW_NAME} diambil. {text}")

    def show_problem(self, text: str) -> None:
        # Gambar lama tidak dipakai lagi: bisa jadi sudah tidak sesuai layar.
        self._hide_snapshot()
        self.problem.setText(text)
        self.problem.show()
        self._announce(text)

    def clear(self) -> None:
        """Buang gambar dari memori, misalnya saat panduan diakhiri."""
        self._hide_snapshot()
        self.problem.hide()

    def _hide_snapshot(self) -> None:
        self.preview.clear()
        for widget in self._extras:
            widget.hide()
        self.send_to_ai.setChecked(False)
        self.capture_button.setText(CAPTURE)

    def _announce(self, text: str) -> None:
        if self.isVisible():
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, text))

