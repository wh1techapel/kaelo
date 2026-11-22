"""Compact window: langkah sekarang, mini-chat, dan kontrol sesi di tepi layar.

Window ini tidak memutuskan state sesi. Ia meminta lewat signal, lalu pemiliknya
memanggil `set_step` dan `set_paused` (lihat window_coordinator.py).

Tombol X sama dengan Akhiri panduan. `end_requested` dikirim sebelum window hilang,
supaya window tujuan bisa ditampilkan dulu.
"""

from itertools import pairwise

from PySide6.QtCore import QEvent, QMargins, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
    QCloseEvent,
    QGuiApplication,
    QKeySequence,
    QMouseEvent,
    QResizeEvent,
    QScreen,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kaelo.tutor.demo_replies import STEP_QUESTION_REPLY, DemoResponder
from kaelo.tutor.session import Conversation, ConversationSession, Message, Role
from kaelo.screen.capture import Snapshot
from kaelo.ui.composer import Composer
from kaelo.ui.conversation_view import SIMULATED_NAME, ConversationView
from kaelo.ui.snapshot_panel import SnapshotPanel
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.title_bar import style_title_bar
from kaelo.ui.widgets import (
    Divider,
    OrbAvatar,
    ShieldMark,
    StatusBadge,
    StepPanel,
    TextLabel,
    create_app_icon,
    create_button,
    set_variant,
)

SCREEN_MARGIN = Space.L
# Di bawah tinggi ini avatar dan jarak dikorbankan supaya instruksi punya ruang baca.
DENSE_HEIGHT = 440
PROGRESS_HEIGHT = 5
# Di layar sangat pendek area baca yang mengalah, bukan tombol dan status privasi.
SMALLEST_READING_HEIGHT = Space.L

# Tanpa Maximize: jendela topmost selayar akan menutup aplikasi yang sedang dipandu.
WINDOW_FLAGS = (
    Qt.WindowType.Window
    | Qt.WindowType.CustomizeWindowHint
    | Qt.WindowType.WindowTitleHint
    | Qt.WindowType.WindowSystemMenuHint
    | Qt.WindowType.WindowMinimizeButtonHint
    | Qt.WindowType.WindowCloseButtonHint
    | Qt.WindowType.WindowStaysOnTopHint
)

NOT_STARTED = "Belum mulai"
WAITING = "Menunggu klik"
PAUSED = "Terjeda"
NO_STEP = "Belum ada langkah"
NO_STEP_DETAIL = "Kaelo akan menunjukkan satu langkah setiap kali. Kamu yang klik."
NO_PROGRESS = "Panduan belum dimulai"
PAUSE_HELP = "Sembunyikan highlight. Bisa juga dengan Esc."
RESUME_HELP = "Lanjutkan dari langkah ini."
EXPAND_UNAVAILABLE = "Perbesar belum tersedia di mode DEBUG."
ASK_PLACEHOLDER = "Tanya singkat..."
# Satu baris pada lebar minimum 300, supaya area baca layar pendek tidak berkurang.
PRIVACY = "Layar diambil saat diminta, tidak dikirim."


def fit_to_screen(area: QRect, preferred: QSize, frame: QSize) -> QSize:
    """Ukuran isi yang muat di layar. Layar selalu menang atas ukuran minimum (B3)."""
    margin = QSize(2 * SCREEN_MARGIN, 2 * SCREEN_MARGIN)
    return preferred.boundedTo(area.size() - frame - margin).expandedTo(QSize(1, 1))


def right_edge_position(area: QRect, outer_size: QSize) -> QPoint:
    """Posisi sudut kiri atas supaya jendela menempel di kanan, tengah vertikal."""
    # Tidak memakai area.right() karena nilainya x + width - 1.
    x = area.x() + area.width() - SCREEN_MARGIN - outer_size.width()
    y = area.y() + (area.height() - outer_size.height()) // 2
    return QPoint(max(area.x(), x), max(area.y(), y))


def clamp_into(area: QRect, top_left: QPoint, outer_size: QSize) -> QPoint:
    """Geser seminimal mungkin supaya jendela utuh di dalam area. Sisi kiri atas menang."""
    x = min(top_left.x(), area.x() + area.width() - outer_size.width())
    y = min(top_left.y(), area.y() + area.height() - outer_size.height())
    return QPoint(max(area.x(), x), max(area.y(), y))


def last_exchange(messages: list[Message]) -> list[Message]:
    """Pertanyaan terakhir dan jawabannya. Riwayat penuh ada di main window."""
    for index in range(len(messages) - 1, -1, -1):
        if messages[index].role is Role.USER:
            return messages[index:]
    return list(messages)


class DragHeader(QWidget):
    """Pegangan tambahan selain title bar. Geraknya diserahkan ke Windows."""

    def __init__(self) -> None:
        super().__init__()
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        handle = self.window().windowHandle()
        if event.button() is Qt.MouseButton.LeftButton and handle and handle.startSystemMove():
            event.accept()
            return
        super().mousePressEvent(event)


class CompactWindow(QWidget):
    """Jendela biasa yang selalu di atas dan bisa diklik. Overlay adalah jendela lain."""

    DEFAULT_SIZE = QSize(340, 600)
    MINIMUM_SIZE = QSize(300, 260)
    MAXIMUM_WIDTH = 480

    pause_requested = Signal()
    resume_requested = Signal()
    expand_requested = Signal()
    end_requested = Signal()
    demo_requested = Signal()
    capture_requested = Signal()

    def __init__(self, session: ConversationSession, responder: DemoResponder) -> None:
        super().__init__(None, WINDOW_FLAGS)
        self.session = session
        self.responder = responder
        self._dense: bool | None = None
        self._has_step = False
        self._paused = False
        self.demo_button: QPushButton | None = None

        self.setWindowTitle("Kaelo")
        self.setWindowIcon(create_app_icon())
        self.setMinimumSize(self.MINIMUM_SIZE)
        self.setMaximumWidth(self.MAXIMUM_WIDTH)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        # Urutan ini juga urutan Tab. Hanya langkah dan mini-chat yang ikut scroll.
        layout.addWidget(self._build_header())
        layout.addWidget(Divider())
        self.conversation = ConversationView(lead=self._build_lead())
        self.conversation.setAccessibleName("Langkah sekarang dan percakapan singkat")
        self.conversation.setMinimumHeight(SMALLEST_READING_HEIGHT)
        layout.addWidget(self.conversation, stretch=1)
        self.composer = Composer(short=True, placeholder=ASK_PLACEHOLDER)
        layout.addWidget(self.composer)
        layout.addWidget(Divider())
        layout.addWidget(self._build_controls())

        self._connect()
        self._refresh_state()
        self._show_last_exchange()
        self.composer.set_busy(responder.is_busy)
        self._set_dense(False)
        self.resize(self.DEFAULT_SIZE)
        self.composer.edit.setFocus()
        self._watch_screens()

    # API untuk pemilik window

    def set_step(self, number: int, total: int, instruction: str, detail: str = "") -> None:
        total = max(1, total)
        number = min(max(1, number), total)
        self._has_step = True
        self.progress_label.setText(f"Langkah {number} dari {total} (simulasi)")
        self.progress.setRange(0, total)
        self.progress.setValue(number)
        self.progress.show()
        self.step_title.setText(instruction)
        self.step_detail.setText(detail)
        self.step_detail.setVisible(bool(detail))
        self._refresh_state()
        self.conversation.scroll_to_top()
        self._announce(f"{self.progress_label.text()}: {instruction}")

    def set_paused(self, paused: bool) -> None:
        if paused == self._paused:
            return
        self._paused = paused
        self._refresh_state()
        self._announce(self.status_badge.accessibleName())

    def set_capture_available(self, available: bool) -> None:
        """Hanya saat ada jendela target yang diizinkan. Mode DEBUG tidak punya target."""
        self.snapshot.setVisible(available)
        if not available:
            self.snapshot.clear()

    def show_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot.show_snapshot(snapshot)

    def show_capture_problem(self, text: str) -> None:
        self.snapshot.show_problem(text)

    def show_debug_control(self) -> None:
        if self.demo_button is not None:
            return
        self.expand_button.setEnabled(False)
        self.expand_button.setAccessibleDescription(EXPAND_UNAVAILABLE)
        self.demo_button = create_button("DEBUG: tampilkan highlight contoh")
        self.demo_button.clicked.connect(self.demo_requested)
        self._lead_column.addSpacing(Space.S)
        self._lead_column.addWidget(self.demo_button)
        self._lead_column.addWidget(TextLabel(EXPAND_UNAVAILABLE, "caption"))
        # Qt mengabaikan setTabOrder dari area scroll selagi area itu NoFocus, jadi urutan
        # ditulis mulai dari tombol ini.
        order = (
            self.demo_button,
            self.composer.edit,
            self.composer.send_button,
            self.pause_button,
            self.end_button,
            self.expand_button,
        )
        for first, second in pairwise(order):
            QWidget.setTabOrder(first, second)

    def place(self, area: QRect, frame: QSize) -> None:
        client = fit_to_screen(area, self.DEFAULT_SIZE, frame)
        # Tanpa ini resize ditahan oleh ukuran minimum dan jendela keluar layar.
        self.setMinimumSize(self.MINIMUM_SIZE.boundedTo(client))
        self.resize(client)
        self.move(right_edge_position(area, client + frame))

    def show_at_right_edge(self, screen: QScreen | None = None) -> None:
        area = (screen or self.screen()).availableGeometry()
        self.winId()  # membuat jendela native supaya tebal frame diketahui tanpa berkedip
        self.place(area, self._frame_size())
        self.showNormal()
        # Frame final baru pasti setelah tampil.
        self.place(area, self._frame_size())
        self._take_focus()

    def show_again(self) -> None:
        """Tampil lagi di posisi terakhir, misalnya setelah Perbesar."""
        self.showNormal()
        # Resolusi bisa berubah selagi tersembunyi. Posisi drag dipakai selama masih muat.
        self.keep_on_screen()
        self._take_focus()

    def keep_on_screen(self) -> None:
        """Kecilkan dan geser seperlunya supaya jendela utuh di layarnya sendiri."""
        self.fit_into(self.screen().availableGeometry(), self._frame_size())

    def fit_into(self, area: QRect, frame: QSize) -> None:
        """Seperti `place`, tetapi ukuran dan posisi sekarang dipertahankan selama muat."""
        client = fit_to_screen(area, self.size(), frame)
        self.setMinimumSize(self.MINIMUM_SIZE.boundedTo(client))
        if client != self.size():
            self.resize(client)
        position = clamp_into(area, self.pos(), client + frame)
        if position != self.pos():
            self.move(position)

    def _take_focus(self) -> None:
        self.raise_()
        self.activateWindow()
        self.conversation.scroll_to_top()
        self.composer.edit.setFocus()

    # Bangun

    def _build_header(self) -> QWidget:
        self.header = DragHeader()
        self._header_layout = QHBoxLayout(self.header)
        self._header_layout.setSpacing(Space.S)

        self._avatar = OrbAvatar()
        self.status_badge = StatusBadge(NOT_STARTED)
        self.expand_button = create_button("Perbesar", ButtonVariant.GHOST)
        self.expand_button.setCursor(Qt.CursorShape.ArrowCursor)
        self.expand_button.setAccessibleDescription("Buka percakapan penuh di jendela utama.")

        self._header_layout.addWidget(self._avatar)
        # Tanpa alignment, badge ikut setinggi tombol dan bentuk pill-nya rusak.
        self._header_layout.addWidget(self.status_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._header_layout.addStretch()
        self._header_layout.addWidget(self.expand_button)
        return self.header

    def _build_lead(self) -> QWidget:
        lead = QWidget()
        column = QVBoxLayout(lead)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(Space.XS)
        self._lead_column = column

        self.progress_label = TextLabel(NO_PROGRESS, "eyebrow")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(PROGRESS_HEIGHT)
        self.progress.setAccessibleName("Progres simulasi")
        self.progress.hide()

        self.step_panel = StepPanel()
        panel = QVBoxLayout(self.step_panel)
        self._step_layout = panel
        panel.setSpacing(Space.XS)
        self.step_title = TextLabel(NO_STEP, "step")
        self.step_detail = TextLabel(NO_STEP_DETAIL, "muted")
        panel.addWidget(self.step_title)
        panel.addWidget(self.step_detail)

        self.snapshot = SnapshotPanel()
        self.snapshot.capture_requested.connect(self.capture_requested)
        self.snapshot.hide()

        column.addWidget(self.progress_label)
        column.addWidget(self.progress)
        column.addWidget(self.step_panel)
        column.addWidget(self.snapshot)
        return lead

    def _build_controls(self) -> QFrame:
        controls = QFrame()
        controls.setObjectName("controls")
        self._controls_layout = QVBoxLayout(controls)

        self.pause_button = create_button("Jeda")
        self.end_button = create_button("Akhiri panduan", ButtonVariant.STRONG)
        self.end_button.setAccessibleDescription(
            "Hapus highlight dan tutup panduan. Percakapan tidak dihapus."
        )
        actions = QHBoxLayout()
        actions.setSpacing(Space.S)
        actions.addWidget(self.pause_button, stretch=1)
        actions.addWidget(self.end_button, stretch=1)

        self.privacy_status = TextLabel(PRIVACY, "privacy")
        privacy = QHBoxLayout()
        privacy.setSpacing(Space.S)
        privacy.addWidget(ShieldMark(), alignment=Qt.AlignmentFlag.AlignTop)
        privacy.addWidget(self.privacy_status, stretch=1)

        self._controls_layout.addLayout(actions)
        self._controls_layout.addLayout(privacy)
        return controls

    def _connect(self) -> None:
        self.composer.submitted.connect(self._send)
        self.pause_button.clicked.connect(self._request_pause_or_resume)
        self.expand_button.clicked.connect(self.expand_requested)
        # Satu jalur keluar dengan tombol X, lewat closeEvent.
        self.end_button.clicked.connect(self.close)

        self.session.current_changed.connect(self._show_last_exchange)
        self.session.message_added.connect(self._on_message_added)
        self.responder.busy_changed.connect(self.composer.set_busy)

        # Hanya berlaku saat window fokus. Kaelo tidak memakai hook keyboard global.
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self.pause_requested)

    # Aksi dan state

    def _send(self, text: str) -> None:
        if self.responder.is_busy:
            return
        conversation = self.session.send(text)
        if conversation is None:
            return
        self.composer.clear()
        self.responder.respond(conversation, STEP_QUESTION_REPLY)
        self.composer.edit.setFocus()

    def _request_pause_or_resume(self) -> None:
        if self._paused:
            self.resume_requested.emit()
        else:
            self.pause_requested.emit()

    def _refresh_state(self) -> None:
        paused = self._has_step and self._paused
        if not self._has_step:
            status, help_text = NOT_STARTED, NO_STEP
        elif paused:
            status, help_text = PAUSED, RESUME_HELP
        else:
            status, help_text = WAITING, PAUSE_HELP
        self.status_badge.setText(status)
        self.pause_button.setText("Lanjutkan" if paused else "Jeda")
        set_variant(self.pause_button, ButtonVariant.PRIMARY if paused else ButtonVariant.SECONDARY)
        self.pause_button.setEnabled(self._has_step)
        self.pause_button.setAccessibleDescription(help_text)

    def _show_last_exchange(self) -> None:
        conversation = self.session.current
        messages = last_exchange(conversation.messages) if conversation else []
        self.conversation.show_messages(messages)
        self.conversation.scroll_to_top()

    def _on_message_added(self, conversation: Conversation, message: Message) -> None:
        if conversation is not self.session.current:
            return
        if message.role is Role.USER:
            self.conversation.show_messages([])
        self.conversation.add_message(message)
        if message.role is Role.KAELO:
            self._announce(f"{SIMULATED_NAME}: {message.text}")

    def _announce(self, text: str) -> None:
        if self.isVisible():
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, text))

    # Window

    def _frame_size(self) -> QSize:
        handle = self.windowHandle()
        margins = handle.frameMargins() if handle else QMargins()
        return QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def _watch_screens(self) -> None:
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._on_screen_added)
        app.screenRemoved.connect(self._on_screens_changed)
        for screen in QGuiApplication.screens():
            self._on_screen_added(screen)

    def _on_screen_added(self, screen: QScreen) -> None:
        screen.availableGeometryChanged.connect(self._on_screens_changed)
        self._on_screens_changed()

    def _on_screens_changed(self, *_: object) -> None:
        # Resolusi, taskbar, atau monitor berubah. Yang tersembunyi dicek saat tampil lagi.
        if self.isVisible() and not self.isMinimized():
            self.keep_on_screen()

    def _set_dense(self, dense: bool) -> None:
        if dense == self._dense:
            return
        self._dense = dense
        vertical = Space.XS if dense else Space.S
        header = 0 if dense else Space.S
        self._header_layout.setContentsMargins(Space.L, header, Space.S, header)
        step = Space.S if dense else Space.M
        self._step_layout.setContentsMargins(Space.L, step, Space.L, step)
        self._avatar.setVisible(not dense)
        self._controls_layout.setContentsMargins(Space.L, vertical, Space.L, vertical)
        self._controls_layout.setSpacing(vertical)
        height = ControlHeight.CHIP_DENSE if dense else ControlHeight.NORMAL
        for button in (self.expand_button, self.pause_button, self.end_button):
            button.setMinimumHeight(height)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        style_title_bar(self)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._set_dense(event.size().height() < DENSE_HEIGHT)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and self.isVisible():
            style_title_bar(self)  # High Contrast dinyalakan atau dimatikan
        elif event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            # Tombol Jeda ikut hilang, jadi highlight tidak boleh tertinggal.
            self.pause_requested.emit()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.end_requested.emit()
        super().closeEvent(event)
