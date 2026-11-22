"""Enam quick action berbentuk pil yang membungkus baris dengan seimbang."""

from enum import StrEnum

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QResizeEvent, QShowEvent
from PySide6.QtWidgets import QAbstractButton, QButtonGroup, QWidget

from kaelo.ui.icons import Icon
from kaelo.ui.theme import ButtonVariant, Space
from kaelo.ui.widgets import IconButton


class Action(StrEnum):
    GUIDE = "guide"
    LEARN = "learn"
    DOCUMENT = "document"
    FIX = "fix"
    WORKFLOW = "workflow"
    EXPLAIN = "explain"


LOOKS = {
    Action.GUIDE: ("Pandu aku di layar", Icon.MONITOR),
    Action.LEARN: ("Belajar hal baru", Icon.BOOK),
    Action.DOCUMENT: ("Pahami dokumen", Icon.DOCUMENT),
    Action.FIX: ("Perbaiki masalah", Icon.WRENCH),
    Action.WORKFLOW: ("Lihat alur kerja", Icon.LAYERS),
    Action.EXPLAIN: ("Jelaskan layarku", Icon.SCAN),
}
UNAVAILABLE = {
    Action.DOCUMENT: "Dokumen di luar cakupan versi ini.",
    Action.EXPLAIN: "Penjelasan layar menunggu fitur berbagi jendela dan AI.",
}
UNAVAILABLE_NOTE = (
    "Panduan layar masih demo. Penjelasan layar dan lampiran belum tersedia. "
    "Dokumen di luar cakupan versi ini."
)
GUIDE_HELP = "Demo dengan izin per sesi. Hanya jendela OBS yang bisa diambil gambarnya."


def balanced_rows(widths: list[int], available: int, gap: int) -> list[list[int]]:
    """Baris sesedikit mungkin, lalu selebar serata mungkin (3+3, bukan 5+1)."""

    def fill(limit: int) -> list[list[int]]:
        rows: list[list[int]] = [[]]
        used = 0
        for index, width in enumerate(widths):
            needed = width if not rows[-1] else used + gap + width
            if rows[-1] and needed > limit:
                rows.append([])
                needed = width
            rows[-1].append(index)
            used = needed
        return rows

    count = len(fill(available))
    low, high = max(widths, default=0), max(available, max(widths, default=0))
    while low < high:
        middle = (low + high) // 2
        if len(fill(middle)) > count:
            low = middle + 1
        else:
            high = middle
    return fill(low)


class QuickActions(QWidget):
    triggered = Signal(str)  # nilai Action

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._dense = False
        self._busy = False
        self._group = QButtonGroup(self)
        self._group.setExclusive(False)
        self._buttons: dict[Action, IconButton] = {}

        for action in Action:
            text, icon = LOOKS[action]
            button = IconButton(icon, ButtonVariant.CHIP, text, parent=self)
            button.setProperty("action", action.value)
            if action is Action.GUIDE:
                button.setAccessibleDescription(GUIDE_HELP)
            if action in UNAVAILABLE:
                button.setEnabled(False)
                button.setAccessibleDescription(UNAVAILABLE[action])
            self._group.addButton(button)
            self._buttons[action] = button
        self._group.buttonClicked.connect(self._on_clicked)

    def button(self, action: Action) -> IconButton:
        return self._buttons[action]

    def set_busy(self, busy: bool) -> None:
        # Template tetap boleh dipakai. Hanya aksi yang meminta balasan yang menunggu.
        self._buttons[Action.WORKFLOW].setEnabled(not busy)

    def set_dense(self, dense: bool) -> None:
        if dense == self._dense:
            return
        self._dense = dense
        for button in self._buttons.values():
            button.set_dense(dense)
        self._arrange()

    def height_for(self, width: int) -> int:
        rows, _, height = self._plan(width)
        gap = self._gaps()[1]
        return len(rows) * height + (len(rows) - 1) * gap

    def sizeHint(self) -> QSize:
        return QSize(self.width(), self.height_for(self.width()))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._arrange()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._arrange()

    def _gaps(self) -> tuple[int, int]:
        return (Space.S, Space.S) if self._dense else (Space.L, Space.M)

    def _plan(self, width: int) -> tuple[list[list[int]], list[int], int]:
        buttons = list(self._buttons.values())
        for button in buttons:
            button.ensurePolished()
        widths = [button.chip_width() for button in buttons]
        rows = balanced_rows(widths, width, self._gaps()[0])
        return rows, widths, buttons[0].minimumHeight()

    def _arrange(self) -> None:
        rows, widths, height = self._plan(self.width())
        gap_x, gap_y = self._gaps()
        buttons = list(self._buttons.values())
        for number, row in enumerate(rows):
            x = (self.width() - sum(widths[i] for i in row) - gap_x * (len(row) - 1)) // 2
            for index in row:
                buttons[index].setGeometry(x, number * (height + gap_y), widths[index], height)
                x += widths[index] + gap_x

    def _on_clicked(self, button: QAbstractButton) -> None:
        self.triggered.emit(button.property("action"))
