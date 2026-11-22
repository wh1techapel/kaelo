"""Area contoh dan mode DEBUG untuk menguji overlay, tanpa AI dan tanpa capture.

`demo_rect` juga dipakai panduan simulasi berlabel DEMO. Posisinya tetap dan tidak boleh
dipakai jalur panduan nyata (PRD §10). `OverlayDemo` hanya untuk `--debug-overlay`.
"""

from PySide6.QtCore import QObject, QRect

from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.overlay_window import OverlayWindow

DEMO_LABEL = "DEBUG: klik harus tembus"
DEMO_STEPS = 6  # panjang alur webcam di PRD §10, di sini hanya langkah pertama
DEMO_INSTRUCTION = "Klik di dalam kotak contoh."
DEMO_DETAIL = "Klikmu harus mengenai aplikasi di bawahnya. Kaelo tidak mendeteksi klik."


def demo_rect(area: QRect) -> QRect:
    """Area contoh di kiri tengah layar, jauh dari panel yang dibuka di kanan."""
    width = min(240, area.width() // 4)
    height = min(120, area.height() // 4)
    x = area.x() + area.width() // 5
    y = area.y() + (area.height() - height) // 2
    return QRect(x, y, width, height)


class OverlayDemo(QObject):
    """Pengganti controller, khusus mode DEBUG. Aplikasi biasa memakai WindowCoordinator."""

    def __init__(self, panel: CompactWindow, overlay: OverlayWindow) -> None:
        super().__init__(panel)
        self._panel = panel
        self._overlay = overlay
        panel.demo_requested.connect(self._start)
        panel.pause_requested.connect(overlay.clear_highlight)
        panel.resume_requested.connect(self._show_highlight)
        panel.end_requested.connect(overlay.clear_highlight)
        overlay.highlight_changed.connect(self._on_highlight_changed)

    def _start(self) -> None:
        self._panel.set_step(1, DEMO_STEPS, DEMO_INSTRUCTION, DEMO_DETAIL)
        self._show_highlight()

    def _show_highlight(self) -> None:
        area = self._panel.screen().availableGeometry()
        shown = self._overlay.show_highlight(demo_rect(area), DEMO_LABEL)
        self._panel.set_paused(not shown)

    def _on_highlight_changed(self, active: bool) -> None:
        # Highlight juga bisa hilang sendiri, misalnya saat layar berubah.
        self._panel.set_paused(not active)
        if active:
            # Keduanya topmost. Panel dinaikkan supaya highlight tidak pernah menutupinya.
            self._panel.raise_()


def enable_overlay_demo(panel: CompactWindow, overlay: OverlayWindow) -> None:
    panel.show_debug_control()
    OverlayDemo(panel, overlay)  # hidup selama panel, karena panel parent-nya
