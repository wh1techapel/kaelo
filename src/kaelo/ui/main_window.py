"""Main window: rumah Kaelo si bola, sekaligus tempat percakapan.

Satu jendela dengan tiga adegan (lihat main_layout.Scene). Perpindahan ke compact
window diatur window_coordinator.py, window ini hanya meminta lewat signal.
"""

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
    QCloseEvent,
    QKeySequence,
    QResizeEvent,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from kaelo.tutor.demo_replies import (
    CHAT_GUIDE_ONLY,
    NOT_CONNECTED,
    WORKFLOW_OVERVIEW,
    DemoResponder,
)
from kaelo.tutor.session import Conversation, ConversationSession, Message, Role
from kaelo.ui.composer import Composer
from kaelo.ui.conversation_view import AI_NAME, SIMULATED_NAME, ConversationView
from kaelo.ui.icons import Icon
from kaelo.ui.info_pages import HistoryPage, SettingsPage
from kaelo.ui.main_layout import Measures, Scene, arrange, is_dense
from kaelo.ui.orb_motion import Mood
from kaelo.ui.orb_view import OrbView
from kaelo.ui.quick_actions import UNAVAILABLE_NOTE, Action, QuickActions
from kaelo.ui.theme import ButtonVariant, ControlHeight, Space
from kaelo.ui.title_bar import style_title_bar
from kaelo.ui.widgets import (
    IconButton,
    ShieldMark,
    TextLabel,
    create_app_icon,
    create_button,
    set_dense,
    set_variant,
)

SCREEN_MARGIN = Space.L
GLIDE_MS = 520

GREETING = "Kaelo"
TAGLINE = "Teman belajarmu di desktop. Tulis tujuanmu, Kaelo tunjukkan langkahnya."
MODE_DEMO = "Mode demo"
GUIDANCE_PAUSED = "Panduan terjeda"
GUIDE = "Pandu aku di layar"
BACK_TO_GUIDE = "Kembali ke panduan"
PRIVACY = "Layar hanya diambil saat kamu minta. Tidak ada data yang dikirim."
PRIVACY_AI = "Gambar jendela pilihanmu dikirim ke Gemini hanya selama panduan."

LEARN_EXAMPLE = "Bantu tambahkan webcam ke OBS"
FIX_TEMPLATE = "Aku bingung di aplikasi ini.\nYang terjadi: \nYang sudah aku coba: "
FIX_CURSOR = FIX_TEMPLATE.index("Yang terjadi: ") + len("Yang terjadi: ")
WORKFLOW_REQUEST = "Lihat alur kerja yang tersedia"
DRAFT_KEPT = "Teksmu tidak diganti. Kosongkan dulu untuk memakai contoh."


def centered_geometry(area: QRect, preferred: QSize, frame: QSize) -> tuple[QPoint, QSize]:
    """Posisi frame dan ukuran isi supaya jendela utuh di dalam layar."""
    margin = QSize(2 * SCREEN_MARGIN, 2 * SCREEN_MARGIN)
    client = preferred.boundedTo(area.size() - frame - margin)
    x = area.x() + (area.width() - client.width() - frame.width()) // 2
    y = area.y() + (area.height() - client.height() - frame.height()) // 2
    return QPoint(x, y), client


class HomeHero(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(Space.XS)
        self.title = TextLabel(GREETING, "hero")
        self.subtitle = TextLabel(TAGLINE, "lead")
        for label in (self.title, self.subtitle):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(label)

    def set_dense(self, dense: bool) -> None:
        set_dense(self.title, dense)
        set_dense(self.subtitle, dense)


class MainWindow(QWidget):
    DEFAULT_SIZE = QSize(1120, 680)
    MINIMUM_SIZE = QSize(480, 400)

    guide_requested = Signal()  # mulai, atau kembali ke panduan yang terjeda
    goal_submitted = Signal(object)  # Conversation. Mode otomatis: chat langsung memandu
    consent_revoke_requested = Signal()
    auto_advance_toggled = Signal(bool)
    end_guidance_requested = Signal()
    close_requested = Signal()

    def __init__(self, session: ConversationSession, responder: DemoResponder) -> None:
        super().__init__()
        self.session = session
        self.responder = responder
        self._scene = Scene.HOME
        self._arranging = False
        self._guidance_active = False
        self._auto_guide = False
        self._idle_label = MODE_DEMO

        self.setWindowTitle("Kaelo")
        self.setWindowIcon(create_app_icon())
        self.setMinimumSize(self.MINIMUM_SIZE)

        # Urutan pembuatan menentukan tumpukan dan urutan Tab. Bola selalu paling bawah.
        self.orb = OrbView(self)
        self._header = self._build_header()
        self._build_stack()
        self.composer = Composer(self)
        self.quick_actions = QuickActions(self)
        self.action_note = TextLabel(UNAVAILABLE_NOTE, "caption")
        self.action_note.setParent(self)
        self.action_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._privacy_row = self._build_privacy()

        self._glide = QPropertyAnimation(self.composer, b"geometry", self)
        self._glide.setDuration(GLIDE_MS)
        self._glide.setEasingCurve(QEasingCurve.Type.OutQuint)

        self._measures = Measures(
            title=self.home.title.heightForWidth,
            subtitle=self.home.subtitle.heightForWidth,
            composer=self.composer.heightForWidth,
            chips=self.quick_actions.height_for,
            note=self.action_note.heightForWidth,
            privacy=self._privacy_height,
        )
        self._connect()
        self.resize(self.DEFAULT_SIZE)
        self._show_scene(Scene.HOME)

    # Bangun

    def _build_header(self) -> QWidget:
        header = QWidget(self)
        row = QHBoxLayout(header)
        row.setContentsMargins(Space.L, 0, Space.S, 0)
        row.setSpacing(Space.XS)
        self.demo_label = TextLabel(MODE_DEMO, "eyebrow", wrap=False)
        row.addWidget(self.demo_label)
        row.addStretch()

        self.guide_button = create_button(GUIDE, ButtonVariant.GHOST)
        # Pendek supaya header muat di lebar minimum 480.
        self.end_guidance_button = create_button("Akhiri", ButtonVariant.GHOST)
        self.end_guidance_button.setAccessibleName("Akhiri panduan")
        for button in (self.guide_button, self.end_guidance_button):
            row.addWidget(button)
            button.hide()

        self.new_button = IconButton(Icon.PLUS, ButtonVariant.GHOST)
        self.history_button = IconButton(Icon.HISTORY, ButtonVariant.GHOST)
        self.settings_button = IconButton(Icon.SETTINGS, ButtonVariant.GHOST)
        for button, name in (
            (self.new_button, "Percakapan baru"),
            (self.history_button, "Riwayat"),
            (self.settings_button, "Pengaturan"),
        ):
            button.setFixedSize(ControlHeight.CHIP_DENSE, ControlHeight.CHIP_DENSE)
            button.setAccessibleName(name)
            button.setToolTip(name)
            row.addWidget(button)
        return header

    def _build_stack(self) -> None:
        self.stack = QStackedWidget(self)
        self.home = HomeHero()
        self.conversation = ConversationView()
        self.history = HistoryPage()
        self.settings = SettingsPage()
        for page in (self.home, self.conversation, self.history, self.settings):
            self.stack.addWidget(page)

    def _build_privacy(self) -> QWidget:
        bar = QWidget(self)
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch()
        # Alas gelap, karena saat percakapan baris ini jatuh di puncak bola yang terang.
        pill = QFrame()
        pill.setObjectName("privacyPill")
        row.addWidget(pill)
        row.addStretch()
        inner = QHBoxLayout(pill)
        inner.setContentsMargins(Space.S, 0, Space.S, 0)
        inner.setSpacing(Space.S)
        inner.addWidget(ShieldMark())
        self.privacy_status = TextLabel(PRIVACY, "privacy", wrap=False)
        inner.addWidget(self.privacy_status)
        return bar

    def _connect(self) -> None:
        self.composer.submitted.connect(self._send)
        self.composer.changed.connect(self._update_mood)
        self.composer.height_changed.connect(self._on_composer_height)
        self.quick_actions.triggered.connect(self._run_action)
        self.guide_button.clicked.connect(self.guide_requested)
        self.end_guidance_button.clicked.connect(self.end_guidance_requested)
        self.new_button.clicked.connect(self._start_new)
        self.history_button.clicked.connect(self._toggle_history)
        self.settings_button.clicked.connect(self._toggle_settings)
        self.history.back_requested.connect(self._go_back)
        self.history.chosen.connect(self._open_conversation)
        self.settings.back_requested.connect(self._go_back)
        self.settings.animation_toggled.connect(self.orb.set_animation_allowed)
        self.settings.revoke_requested.connect(self.consent_revoke_requested)
        self.settings.auto_advance_toggled.connect(self.auto_advance_toggled)

        self.session.current_changed.connect(self._on_current_changed)
        self.session.message_added.connect(self._on_message_added)
        self.responder.busy_changed.connect(self._on_busy_changed)

        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self._go_back)

    # API untuk pemilik window

    def set_ai(self, label: str, problem: str = "", *, paid: bool = False) -> None:
        """Gemini aktif: header tidak lagi menulis mode demo, chat diarahkan ke panduan."""
        self._idle_label = f"AI: {label}" if label else MODE_DEMO
        self.demo_label.setText(self._idle_label)
        self.responder.default_reply = CHAT_GUIDE_ONLY if label else NOT_CONNECTED
        self.privacy_status.setText(PRIVACY_AI if label else PRIVACY)
        if label:
            privacy = (
                "Gambar jendela pilihanmu dikirim ke Google Gemini hanya selama panduan, "
                "bersama pertanyaan yang kamu ketik di Tanya Kaelo."
            )
            if not paid:
                privacy += " Paket gratis: Google boleh memakainya untuk melatih AI."
            provider = f"{label}. Dipakai untuk panduan di layar."
        else:
            privacy = "Gambar jendela pilihanmu hanya diambil saat kamu minta dan tidak dikirim."
            provider = "Mock (demo). Tidak ada API yang dipanggil."
            if problem:
                provider = f"{provider} Gemini tidak dipakai: {problem}"
        self.settings.set_value("Provider AI", provider)
        self.settings.set_value("Privasi", privacy)

    def set_auto_guide(self, enabled: bool) -> None:
        """R.4: pesan di chat menjadi tujuan panduan, tanpa tombol dan tanpa balasan simulasi."""
        self._auto_guide = enabled
        self.conversation.speaker = AI_NAME if enabled else SIMULATED_NAME

    @property
    def auto_guide(self) -> bool:
        return self._auto_guide

    def set_consent_status(self, text: str, can_revoke: bool) -> None:
        self.settings.set_consent(text, can_revoke)

    def set_guidance_active(self, active: bool) -> None:
        """Aktif di main window selalu berarti terjeda (K5)."""
        self._guidance_active = active
        self.demo_label.setText(GUIDANCE_PAUSED if active else self._idle_label)
        self.guide_button.setText(BACK_TO_GUIDE if active else GUIDE)
        set_variant(self.guide_button, ButtonVariant.PRIMARY if active else ButtonVariant.GHOST)
        self.end_guidance_button.setVisible(active)
        self._refresh_guide_button()

    def reveal(self) -> None:
        # Bukan showNormal: main yang di-maximize harus kembali maximize.
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()
        if self._scene is not Scene.PAGE:
            self.composer.edit.setFocus()

    # Aksi pengguna

    def _send(self, text: str) -> None:
        if self.responder.is_busy:
            return
        conversation = self.session.send(text)
        if conversation is None:
            return
        self.composer.clear()
        if self._auto_guide:
            self.goal_submitted.emit(conversation)
        else:
            self.responder.respond(conversation)
        self.composer.edit.setFocus()

    def _run_action(self, action: str) -> None:
        if action == Action.GUIDE:
            self.guide_requested.emit()
        elif action == Action.LEARN:
            self._use_template(LEARN_EXAMPLE)
        elif action == Action.FIX:
            self._use_template(FIX_TEMPLATE, FIX_CURSOR)
        elif action == Action.WORKFLOW and not self.responder.is_busy:
            conversation = self.session.send(WORKFLOW_REQUEST)
            if conversation is not None:
                self.responder.respond(conversation, WORKFLOW_OVERVIEW)
                self.composer.edit.setFocus()

    def _use_template(self, text: str, cursor_at: int | None = None) -> None:
        draft = self.composer.text().strip()
        if draft and draft not in (LEARN_EXAMPLE, FIX_TEMPLATE.strip()):
            self.composer.edit.setFocus()
            self.composer.show_notice(DRAFT_KEPT)
            return
        self.composer.prefill(text, cursor_at)

    def _start_new(self) -> None:
        self.session.start_new()
        self.composer.edit.setFocus()

    def _open_conversation(self, conversation: Conversation) -> None:
        self.session.open(conversation)
        self.composer.edit.setFocus()

    def _toggle_history(self) -> None:
        if self.stack.currentWidget() is self.history:
            self._go_back()
            return
        self.history.show_history(self.session.history())
        self._show_scene(Scene.PAGE, self.history)
        self.history.focus_target().setFocus()

    def _toggle_settings(self) -> None:
        if self.stack.currentWidget() is self.settings:
            self._go_back()
            return
        self._show_scene(Scene.PAGE, self.settings)
        self.settings.focus_target().setFocus()

    def _go_back(self) -> None:
        if self._scene is not Scene.PAGE:
            return
        self._show_scene(Scene.CONVERSATION if self.session.current else Scene.HOME)
        self.composer.edit.setFocus()

    # Reaksi terhadap state

    def _on_current_changed(self) -> None:
        conversation = self.session.current
        self.conversation.show_messages(conversation.messages if conversation else [])
        self._show_scene(Scene.CONVERSATION if conversation else Scene.HOME)

    def _on_message_added(self, conversation: Conversation, message: Message) -> None:
        if conversation is not self.session.current:
            return
        self.conversation.add_message(message)
        if message.role is Role.KAELO:
            self.orb.set_mood(Mood.HAPPY)
            # Saat tersembunyi, compact window yang mengumumkan.
            if self.isVisible():
                announcement = f"{self.conversation.speaker}: {message.text}"
                QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, announcement))

    def _on_busy_changed(self, busy: bool) -> None:
        self.composer.set_busy(busy)
        self.quick_actions.set_busy(busy)
        self._update_mood()

    def _update_mood(self) -> None:
        edit = self.composer.edit
        if self.responder.is_busy:
            mood = Mood.THINKING
        elif edit.hasFocus() and self.composer.text():
            mood = Mood.LISTENING
            caret = edit.viewport().mapTo(self, edit.cursorRect().center())
            self.orb.look_toward(QPointF(caret))
        else:
            mood = Mood.IDLE
        if mood is Mood.THINKING or self.orb.motion.mood is not Mood.HAPPY:
            self.orb.set_mood(mood)
        else:
            self.orb.motion.rest_as(mood)

    def _on_composer_height(self) -> None:
        if not self._arranging:
            self._arrange(glide=False, orb_immediate=False)

    # Tata letak

    def _show_scene(self, scene: Scene, page: QWidget | None = None) -> None:
        changed = scene is not self._scene
        self._scene = scene
        if page is None:
            page = self.home if scene is Scene.HOME else self.conversation
        self.stack.setCurrentWidget(page)
        self.composer.setVisible(scene is not Scene.PAGE)
        self.new_button.setVisible(self.session.current is not None)
        self._refresh_guide_button()
        self.orb.set_only_bottom(scene is not Scene.HOME)
        self._arrange(glide=changed, orb_immediate=False)

    def _refresh_guide_button(self) -> None:
        # Di Home sudah ada chip-nya. Saat panduan terjeda, jalan kembali selalu terlihat.
        self.guide_button.setVisible(self._guidance_active or self._scene is Scene.CONVERSATION)

    def _privacy_height(self, _width: int) -> int:
        return self._privacy_row.sizeHint().height()

    def _arrange(self, *, glide: bool, orb_immediate: bool) -> None:
        self._arranging = True
        try:
            size = self.size()
            dense = is_dense(size)
            height = ControlHeight.HEADER_DENSE if dense else ControlHeight.CHIP_DENSE
            for button in (self.guide_button, self.end_guidance_button):
                button.setFixedHeight(height)
            self.home.set_dense(dense)
            self.composer.set_dense(dense)
            self.quick_actions.set_dense(dense)
            plan = arrange(self._scene, size, self._measures)

            self.orb.setGeometry(self.rect())
            self._header.setGeometry(plan.header)
            self.home.subtitle.setVisible(plan.show_subtitle)
            self.stack.setGeometry(plan.content)
            self._privacy_row.setGeometry(plan.privacy)
            for widget, rect in ((self.quick_actions, plan.chips), (self.action_note, plan.note)):
                if rect is not None:
                    widget.setGeometry(rect)
                widget.setVisible(rect is not None)
            self._place_composer(plan.composer, glide)
            self.orb.set_shape(plan.orb, immediate=orb_immediate)
        finally:
            self._arranging = False

    def _place_composer(self, target: QRect, glide: bool) -> None:
        self._glide.stop()
        if glide and self.composer.isVisible() and self.orb.can_animate():
            # Mulai dari posisi sekarang, jadi bisa dipotong perpindahan berikutnya.
            self._glide.setStartValue(self.composer.geometry())
            self._glide.setEndValue(target)
            self._glide.start()
        else:
            self.composer.setGeometry(target)

    # Window

    def show_centered(self) -> None:
        screen = self.screen().availableGeometry()
        self.show()
        frame = self.frameGeometry().size() - self.size()
        position, client = centered_geometry(screen, self.DEFAULT_SIZE, frame)
        self.setMinimumSize(self.MINIMUM_SIZE.boundedTo(client))
        self.resize(client)
        self.move(position)
        self.composer.edit.setFocus()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        style_title_bar(self)
        self.composer.edit.fit_height()
        self._arrange(glide=False, orb_immediate=True)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._arrange(glide=False, orb_immediate=True)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.close_requested.emit()
        super().closeEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and self.isVisible():
            style_title_bar(self)  # High Contrast dinyalakan atau dimatikan
            self.orb.refresh()
