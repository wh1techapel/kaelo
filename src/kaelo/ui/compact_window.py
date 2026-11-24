"""Compact window: mini beranda di tepi layar selama panduan (CP4, arah A).

Seperti beranda, Kaelo terbit di bawah dan mengintip di atas kotak tanya. Langkah ditulis
langsung di atas langit, tanpa kartu. Satu-satunya tombol terang adalah aksi berikutnya.

R.3: hanya yang dibaca saat panduan yang tampil. Alasan langkah dilipat di "Kenapa?",
percakapan hanya muncul bila ditanya dari sini, penghitung AI hanya saat hampir habis, dan
baris bawah cukup menyebut aplikasi yang sedang dilihat. Saat berpikir, instruksi lama
diganti indikator berpikir (R.2), supaya tidak terbaca seolah masih berlaku.

Window ini tidak memutuskan state sesi. Ia meminta lewat signal, lalu pemiliknya
memanggil `set_step`, `set_paused`, dan `show_completed` (lihat window_coordinator.py).

Tombol X sama dengan Akhiri. `end_requested` dikirim sebelum window hilang, supaya window
tujuan bisa ditampilkan dulu.
"""

from itertools import pairwise
from math import ceil

from PySide6.QtCore import QEvent, QMargins, QObject, QPoint, QRect, QSize, Qt, Signal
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
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from kaelo.screen.capture import Snapshot
from kaelo.tutor.demo_replies import STEP_QUESTION_REPLY, DemoResponder
from kaelo.tutor.session import Conversation, ConversationSession, Message, Role
from kaelo.ui.composer import Composer
from kaelo.ui.conversation_view import AI_NAME, SIMULATED_NAME, ConversationView
from kaelo.ui.main_layout import MESSAGE_CLEARANCE
from kaelo.ui.orb_motion import Mood
from kaelo.ui.orb_painter import OrbShape
from kaelo.ui.orb_view import OrbView
from kaelo.ui.snapshot_panel import SnapshotPanel
from kaelo.ui.theme import ButtonVariant, Space
from kaelo.ui.thinking_indicator import ThinkingIndicator
from kaelo.ui.title_bar import style_title_bar
from kaelo.ui.widgets import (
    ShieldMark,
    StepDots,
    TextLabel,
    create_app_icon,
    create_button,
    set_variant,
)

SCREEN_MARGIN = Space.L
# Di bawah tinggi ini judul mengecil dan Kaelo lebih rendah, supaya instruksi tetap terbaca.
DENSE_HEIGHT = 440
# Di layar sangat pendek area baca yang mengalah, bukan tombol dan status privasi.
SMALLEST_READING_HEIGHT = Space.L
FACE = 40
FACE_DENSE = 0  # layar pendek: ruang baca lebih penting, Kaelo tinggal pendar di bawah
ORB_RADIUS_RATIO = 1.25  # radius dibagi lebar: lengkung landai seperti beranda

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
NO_STEP = "Belum ada langkah"
NO_STEP_DETAIL = "Kaelo akan menunjukkan satu langkah setiap kali. Kamu yang klik."
PAUSED = "Terjeda. Kotak oranye disembunyikan."
DEMO_TAG = " · DEMO"
COMPLETED = "Demo selesai"
COMPLETED_DETAIL = (
    "Kaelo belum memeriksa hasilnya karena AI belum tersambung. "
    "Lihat sendiri apakah tujuanmu sudah tercapai."
)
PAUSE_HELP = "Sembunyikan highlight. Bisa juga dengan Esc."
RESUME_HELP = "Lanjutkan dari langkah ini."
NEXT_HELP = "Pindah ke langkah berikutnya setelah kamu klik."
LAST_HELP = "Tandai demo selesai."
FINISH_HELP = "Tutup panduan dan kembali ke jendela utama."
COMPLETED_AI = "Selesai"
COMPLETED_AI_DETAIL = "Kaelo melihat tujuanmu sudah tercapai. Periksa juga hasilnya sendiri."
CLICKED = "Sudah kuklik"
CLICKED_HELP = "Kaelo melihat jendelamu lagi dan memberi langkah berikutnya."
CLICKED_HELP_AUTO = "Cadangan: tekan bila Kaelo belum lanjut sendiri setelah kamu klik."
# CP8: AI belum yakin tujuan tercapai, pengguna yang memastikan.
CONFIRM_YES = "Ya, berhasil"
CONFIRM_YES_HELP = "Tujuanmu sudah tercapai. Panduan selesai."
CONFIRM_NO = "Belum"
CONFIRM_NO_HELP = "Kaelo melihat lagi dan mencari langkah perbaikan."
NOT_FOUND = "Tidak ketemu"
NOT_FOUND_HELP = "Kaelo mencari cara lain untuk menunjukkan elemen ini."
COMPLETED_CONFIRMED_DETAIL = "Kamu yang memastikan tujuanmu sudah tercapai."
# Tanya Kaelo: tahap saat menjawab
ANSWER_STAGE = "Melihat jendela untuk menjawab"
# CP7: Kaelo mendeteksi klik lewat perubahan tampilan. Satu kalimat yang bisa langsung diikuti.
AUTO_HINT = "Klik saja di {app}. Kaelo lanjut sendiri."
RECHECK = "Periksa lagi"
RECHECK_HELP = "Minta Kaelo melihat jendelamu lagi tanpa pindah langkah."
RETRY = "Coba lagi"
ALLOW_MORE = "Lanjutkan"
END_HELP = "Hapus highlight dan tutup panduan. Percakapan tidak dihapus."
EXPAND_UNAVAILABLE = "Perbesar belum tersedia di mode DEBUG."
ASK_PLACEHOLDER = "Tanya Kaelo soal langkah ini..."
WHY = "Kenapa?"
WHY_HIDE = "Tutup alasan"
# Penghitung permintaan AI hanya tampil bila sisanya sedikit. Sebelum itu tidak berguna.
USAGE_WARN = 5
# Satu baris pada lebar minimum 300, supaya area baca layar pendek tidak berkurang.
PRIVACY = "Layar diambil saat diminta, tidak dikirim."
# Mode AI: gambar memang dikirim. Tetap satu baris pada lebar 300.
PRIVACY_AI = "Gambar jendela dikirim ke Gemini saat panduan."
# D-016: tanda aplikasi yang sedang dilihat Kaelo selalu terlihat selama panduan.
WATCHING = "Kaelo melihat {app}"
WATCHING_HELP = "Gambar jendela {app} hanya diambil saat kamu minta dan tidak dikirim."
WATCHING_HELP_AI = (
    "Kaelo memeriksa jendela {app} di komputer ini untuk tahu kapan kamu sudah klik. "
    "Gambarnya dikirim ke Gemini setiap Kaelo memberi langkah, dan tidak disimpan."
)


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

    DEFAULT_SIZE = QSize(340, 560)
    MINIMUM_SIZE = QSize(300, 260)
    MAXIMUM_WIDTH = 480

    pause_requested = Signal()
    resume_requested = Signal()
    expand_requested = Signal()
    end_requested = Signal()
    demo_requested = Signal()
    capture_requested = Signal()
    next_requested = Signal()
    back_requested = Signal()
    restart_requested = Signal()
    retry_requested = Signal()
    question_asked = Signal(str)  # Tanya Kaelo dengan AI. Tanpa AI, DemoResponder menjawab
    not_found_requested = Signal()

    def __init__(self, session: ConversationSession, responder: DemoResponder) -> None:
        super().__init__(None, WINDOW_FLAGS)
        self.session = session
        self.responder = responder
        self._dense: bool | None = None
        self._has_step = False
        self._paused = False
        self._completed = False
        self._analyzing = False
        self._error = ""
        self._error_is_limit = False
        self._ai = False
        self._can_go_back = True
        self._number = 0
        self._total: int | None = 0
        self._detail_open = False
        self._own_exchange = False  # percakapan yang ditanya dari compact ini
        self._sending = False
        self._watching = ""
        self._auto_app = ""  # CP7: aplikasi yang diawasi perubahannya, kosong bila tidak
        self._verify = False  # CP8: menunggu jawaban Ya atau Belum
        self._answering = False  # Tanya Kaelo sedang menunggu jawaban AI
        self.demo_button: QPushButton | None = None

        self.setWindowTitle("Kaelo")
        self.setWindowIcon(create_app_icon())
        self.setMinimumSize(self.MINIMUM_SIZE)
        self.setMaximumWidth(self.MAXIMUM_WIDTH)

        # Kaelo dilukis di belakang semua isi, seperti beranda.
        self.orb = OrbView(self)
        self.orb.set_only_bottom(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, Space.S)
        layout.setSpacing(0)
        # Urutan ini juga urutan Tab. Hanya langkah dan mini-chat yang ikut scroll.
        layout.addWidget(self._build_header())
        layout.addWidget(self._build_progress())
        self.conversation = ConversationView(lead=self._build_lead())
        self.conversation.setAccessibleName("Langkah sekarang dan percakapan singkat")
        self.conversation.setMinimumHeight(SMALLEST_READING_HEIGHT)
        layout.addWidget(self.conversation, stretch=1)
        self._face_space = QWidget()  # wajah Kaelo, tidak boleh ditutup teks
        layout.addWidget(self._face_space)
        self.composer = Composer(short=True, placeholder=ASK_PLACEHOLDER)
        self._composer_row = QHBoxLayout()
        self._composer_row.addWidget(self.composer)
        layout.addLayout(self._composer_row)
        layout.addLayout(self._build_privacy())

        self._connect()
        self._refresh_state()
        self._show_last_exchange()
        self.composer.set_busy(responder.is_busy)
        self._set_dense(False)
        self.resize(self.DEFAULT_SIZE)
        self.composer.edit.setFocus()
        self._watch_screens()

    # API untuk pemilik window

    def set_mode(self, *, ai: bool, can_go_back: bool) -> None:
        """AI: Sudah kuklik dan Periksa lagi. Demo: Lanjut, Kembali, Ulangi."""
        self._ai = ai
        self._can_go_back = can_go_back
        # Mode AI: jawaban Tanya Kaelo dari Gemini, jadi tidak lagi berlabel simulasi.
        self.conversation.speaker = AI_NAME if ai else SIMULATED_NAME
        self.usage_label.setVisible(False)
        self._refresh_privacy()
        self._refresh_state()

    def set_watching(self, app: str) -> None:
        """Nama aplikasi yang sedang dipandu. Kosong saat tidak ada sesi."""
        if app == self._watching:
            return
        self._watching = app
        self._refresh_privacy()

    def set_auto_watch(self, app: str) -> None:
        """CP7: Kaelo mengawasi perubahan di `app` dan akan lanjut sendiri. Kosong: tidak."""
        if app == self._auto_app:
            return
        self._auto_app = app
        # Hanya bagian otomatis: pemberitahuan di baris status tidak boleh ikut terhapus.
        self._refresh_auto()

    def set_verify(self, verify: bool) -> None:
        """CP8: tombol menjadi Ya, berhasil dan Belum."""
        if verify == self._verify:
            return
        self._verify = verify
        self._refresh_state()

    def set_answering(self, answering: bool) -> None:
        """Tanya Kaelo: AI sedang melihat jendela untuk menjawab pertanyaanmu."""
        if answering == self._answering:
            return
        self._answering = answering
        self.composer.set_busy(answering or self.responder.is_busy)
        if answering:
            self.answer_thinking.start(ANSWER_STAGE)
            self.orb.set_mood(Mood.THINKING)
        else:
            self.answer_thinking.stop()
            self.orb.set_mood(Mood.HAPPY)

    def set_thinking_stage(self, stage: str) -> None:
        """Tahap yang sedang terjadi saat Kaelo berpikir, misalnya "Melihat jendela Spotify"."""
        self.thinking.set_stage(stage)

    def set_step(
        self, number: int, total: int | None, instruction: str, detail: str = ""
    ) -> None:
        number = max(1, number)
        if total is not None:
            total = max(1, total)
            number = min(number, total)
        changed = (number, total) != (self._number, self._total) or self._completed
        if changed:
            self._detail_open = False  # alasan langkah lama tidak ikut terbuka
        self._has_step = True
        self._completed = False
        self._error = ""
        self._number, self._total = number, total
        if total is None:
            self.progress_label.setText(f"Langkah {number}{self._demo_tag()}")
            self.progress.hide()  # AI tidak tahu berapa langkah lagi
        else:
            self.progress_label.setText(f"Langkah {number} dari {total}{self._demo_tag()}")
            self.progress.set_step(number, total)
            self.progress.show()
        self.step_title.setText(instruction)
        self.step_detail.setText(detail)
        self._refresh_state()
        self.conversation.scroll_to_top()
        if changed and number > 1:
            self.orb.set_mood(Mood.HAPPY)  # lompatan kecil: langkah sebelumnya beres
        self._announce(f"{self.progress_label.text()}: {instruction}")

    def set_paused(self, paused: bool) -> None:
        if paused == self._paused:
            return
        self._paused = paused
        self._refresh_state()
        self._announce(self.status_label.text())

    def show_notice(self, text: str) -> None:
        """Pesan sementara di bawah langkah, sampai keadaan berikutnya berubah."""
        self.status_label.setText(text)
        self.status_label.show()
        self._announce(text)

    def show_completed(
        self, *, verified: bool = False, evidence: str = "", confirmed: bool = False
    ) -> None:
        """`verified`: AI melihat buktinya. `confirmed`: pengguna yang memastikan (CP8).
        Tanpa keduanya (demo) Kaelo tidak mengaku berhasil."""
        if confirmed:
            verified, evidence = True, COMPLETED_CONFIRMED_DETAIL
        self._verify = False
        self._completed = True
        self._paused = False
        self._error = ""
        title = COMPLETED_AI if verified else COMPLETED
        detail = (evidence or COMPLETED_AI_DETAIL) if verified else COMPLETED_DETAIL
        self.progress_label.setText(title)
        if self._total:
            self.progress.set_step(self._total, self._total)
        self.step_title.setText(title)
        self.step_detail.setText(detail)
        self._refresh_state()
        self.conversation.scroll_to_top()
        self.orb.set_mood(Mood.HAPPY)
        self._announce(f"{title}. {detail}")
        self.next_button.setFocus()

    def set_analyzing(self, analyzing: bool) -> None:
        if analyzing == self._analyzing:
            return
        self._analyzing = analyzing
        if analyzing:
            self._error = ""
            self.orb.set_mood(Mood.THINKING)
            if not self._has_step:
                self.progress_label.setText(f"Langkah 1{self._demo_tag()}")
            self.thinking.start()
        else:
            self.thinking.stop()
        self._refresh_state()

    def show_error(self, text: str, limit: bool = False) -> None:
        """Gagal mendapat langkah. Satu tombol pemulihan, tanpa coba ulang otomatis."""
        self._error = text
        self._error_is_limit = limit
        self._analyzing = False
        self.orb.set_mood(Mood.IDLE)
        self._refresh_state()
        self._announce(text)
        self.next_button.setFocus()

    def set_usage(self, used: int, allowed: int) -> None:
        self.usage_label.setText(f"Permintaan AI: {used} dari {allowed} untuk sesi ini")
        self.usage_label.setVisible(self._ai and allowed - used <= USAGE_WARN)

    def set_capture_available(self, available: bool) -> None:
        """Hanya saat ada jendela target yang diizinkan. Mode DEBUG tidak punya target.

        Mode AI tidak menampilkannya: Kaelo sudah melihat jendelanya setiap langkah.
        """
        self.snapshot.setVisible(available and not self._ai)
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
        # DEBUG tidak punya controller langkah, jadi navigasi disembunyikan.
        self._nav.hide()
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
            self.expand_button,
            self.end_button,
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

    def show_passive(self) -> None:
        """Tampil lagi tanpa merebut fokus dari aplikasi yang sedang dipakai pengguna."""
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.showNormal()
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        self.keep_on_screen()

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
        self._header_layout.setSpacing(Space.XS)

        self.pause_button = create_button("Jeda", ButtonVariant.GHOST)
        self.expand_button = create_button("Perbesar", ButtonVariant.GHOST)
        self.expand_button.setAccessibleDescription("Buka percakapan penuh di jendela utama.")
        self.end_button = create_button("Akhiri", ButtonVariant.GHOST)
        self.end_button.setAccessibleName("Akhiri panduan")
        self.end_button.setAccessibleDescription(END_HELP)
        for button in (self.pause_button, self.expand_button, self.end_button):
            button.setCursor(Qt.CursorShape.ArrowCursor)

        self._header_layout.addWidget(self.pause_button)
        self._header_layout.addStretch()
        self._header_layout.addWidget(self.expand_button)
        self._header_layout.addWidget(self.end_button)
        return self.header

    def _build_progress(self) -> QWidget:
        row = QWidget()
        self._progress_layout = QHBoxLayout(row)
        self._progress_layout.setSpacing(Space.S)
        self.progress_label = TextLabel(NOT_STARTED, "eyebrow", wrap=False)
        self.progress = StepDots()
        self.progress.hide()
        self._progress_layout.addWidget(self.progress_label)
        self._progress_layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._progress_layout.addStretch()
        return row

    def _build_lead(self) -> QWidget:
        lead = QWidget()
        column = QVBoxLayout(lead)
        column.setContentsMargins(Space.XS, 0, 0, 0)
        column.setSpacing(Space.XS)
        self._lead_column = column

        self.thinking = ThinkingIndicator()
        self.thinking.stage_changed.connect(self._on_thinking_stage)
        self.step_title = TextLabel(NO_STEP, "guide")
        self.why_button = create_button(WHY, ButtonVariant.GHOST)
        self.why_button.setAccessibleDescription("Tampilkan alasan langkah ini.")
        self.why_button.hide()
        self.step_detail = TextLabel(NO_STEP_DETAIL, "muted")
        self.step_detail.hide()
        self.auto_hint = TextLabel("", "caption")
        self.auto_hint.hide()

        self._nav = QWidget()
        nav = QHBoxLayout(self._nav)
        nav.setContentsMargins(0, Space.S, 0, 0)
        nav.setSpacing(Space.XS)
        self.back_button = create_button("Kembali", ButtonVariant.GHOST)
        self.restart_button = create_button("Ulangi", ButtonVariant.GHOST)
        self.not_found_button = create_button(NOT_FOUND, ButtonVariant.GHOST)
        self.not_found_button.setAccessibleDescription(NOT_FOUND_HELP)
        self.not_found_button.hide()
        self.restart_button.setAccessibleDescription("Mulai lagi dari langkah 1.")
        self.next_button = create_button("Lanjut", ButtonVariant.PRIMARY)
        nav.addWidget(self.back_button)
        nav.addWidget(self.restart_button)
        nav.addWidget(self.not_found_button)
        nav.addStretch()
        nav.addWidget(self.next_button)
        self._nav.hide()

        self.status_label = TextLabel(NO_STEP_DETAIL, "caption")
        self.status_label.hide()
        self.usage_label = TextLabel("", "caption")
        self.usage_label.hide()

        self.answer_thinking = ThinkingIndicator()
        self.snapshot = SnapshotPanel()
        self.snapshot.capture_requested.connect(self.capture_requested)
        self.snapshot.hide()

        column.addWidget(self.thinking)
        column.addWidget(self.step_title)
        column.addWidget(self.why_button, alignment=Qt.AlignmentFlag.AlignLeft)
        column.addWidget(self.step_detail)
        column.addWidget(self.auto_hint)
        column.addWidget(self._nav)
        column.addWidget(self.status_label)
        column.addWidget(self.usage_label)
        column.addWidget(self.answer_thinking)
        column.addWidget(self.snapshot)
        return lead

    def _build_privacy(self) -> QHBoxLayout:
        # Boleh dua baris: font Mac lebih lebar, dan teks privasi tidak boleh terpotong.
        self.privacy_status = TextLabel(PRIVACY, "privacy")
        self.privacy_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        row.setContentsMargins(Space.L, Space.XS, Space.L, 0)
        row.setSpacing(Space.S)
        row.addStretch()
        row.addWidget(ShieldMark(), alignment=Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.privacy_status)
        row.addStretch()
        return row

    def _connect(self) -> None:
        self.composer.submitted.connect(self._send)
        self.pause_button.clicked.connect(self._request_pause_or_resume)
        self.expand_button.clicked.connect(self.expand_requested)
        # Satu jalur keluar dengan tombol X, lewat closeEvent. Selesai juga lewat sini.
        self.end_button.clicked.connect(self.close)
        self.next_button.clicked.connect(self._next_or_finish)
        self.back_button.clicked.connect(self.back_requested)
        self.restart_button.clicked.connect(self.restart_requested)
        self.why_button.clicked.connect(self._toggle_detail)
        self.not_found_button.clicked.connect(self.not_found_requested)

        self.session.current_changed.connect(self._show_last_exchange)
        self.session.message_added.connect(self._on_message_added)
        self.responder.busy_changed.connect(self.composer.set_busy)
        self.responder.busy_changed.connect(self._on_busy)
        # Wajah Kaelo mengikuti composer, yang bisa pindah setelah layout selesai.
        self.composer.installEventFilter(self)

        # Hanya berlaku saat window fokus. Kaelo tidak memakai hook keyboard global.
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self.pause_requested)

    # Aksi dan state

    def _send(self, text: str) -> None:
        if self.responder.is_busy or self._answering:
            return
        self._sending = True
        try:
            conversation = self.session.send(text)
        finally:
            self._sending = False
        if conversation is None:
            return
        self.composer.clear()
        if self._ai:
            self.question_asked.emit(text)  # coordinator bertanya ke AI lalu menjawab di sini
        else:
            self.responder.respond(conversation, STEP_QUESTION_REPLY)
        self.composer.edit.setFocus()

    def _request_pause_or_resume(self) -> None:
        if self._paused:
            self.resume_requested.emit()
        else:
            self.pause_requested.emit()

    def _next_or_finish(self) -> None:
        if self._error:
            self.retry_requested.emit()
        elif self._completed:
            self.close()
        else:
            self.next_requested.emit()

    def _refresh_state(self) -> None:
        failed = bool(self._error)
        busy = self._analyzing
        stepping = self._has_step and not self._completed and not failed
        paused = stepping and self._paused and not busy
        last = stepping and self._total is not None and self._number >= self._total
        verify = self._verify and stepping

        self.pause_button.setText("Lanjutkan" if paused else "Jeda")
        self.pause_button.setEnabled(stepping and not busy)
        self.pause_button.setAccessibleDescription(RESUME_HELP if paused else PAUSE_HELP)
        # Satu PRIMARY per layar: saat terjeda, Lanjutkan yang paling penting.
        set_variant(self.pause_button, ButtonVariant.PRIMARY if paused else ButtonVariant.GHOST)
        auto = self._refresh_auto()

        if failed:
            self.next_button.setText(ALLOW_MORE if self._error_is_limit else RETRY)
            self.next_button.setAccessibleDescription(self._error)
        elif self._completed:
            self.next_button.setText("Selesai")
            self.next_button.setAccessibleDescription(FINISH_HELP)
        elif self._ai and verify:
            self.next_button.setText(CONFIRM_YES)
            self.next_button.setAccessibleDescription(CONFIRM_YES_HELP)
        elif self._ai:
            self.next_button.setText(CLICKED)
            self.next_button.setAccessibleDescription(CLICKED_HELP_AUTO if auto else CLICKED_HELP)
        else:
            self.next_button.setText("Selesai" if last else "Lanjut")
            self.next_button.setAccessibleDescription(LAST_HELP if last else NEXT_HELP)
        self.next_button.setEnabled(not busy)

        if verify:
            self.restart_button.setText(CONFIRM_NO)
            self.restart_button.setAccessibleDescription(CONFIRM_NO_HELP)
        else:
            self.restart_button.setText(RECHECK if self._ai else "Ulangi")
            self.restart_button.setAccessibleDescription(
                RECHECK_HELP if self._ai else "Mulai lagi dari langkah 1."
            )
        self.not_found_button.setVisible(self._ai and stepping and not verify)
        self.not_found_button.setEnabled(not busy)
        self.restart_button.setVisible(not failed)
        self.restart_button.setEnabled(not busy)
        self.back_button.setVisible(self._can_go_back and not failed)
        self.back_button.setEnabled(not busy and (self._completed or self._number > 1))
        self.back_button.setAccessibleDescription(
            "Kembali ke langkah sebelumnya." if self.back_button.isEnabled() else "Ini langkah pertama."
        )
        # Sebelum langkah pertama tidak ada yang bisa ditekan selain Coba lagi.
        showing = self._has_step or failed
        self._nav.setVisible(showing and self.demo_button is None)

        # Hanya yang perlu dibaca sekarang. Menunggu klik sudah dikatakan tombolnya.
        if failed:
            status = self._error
        elif paused:
            status = PAUSED
        else:
            status = ""
        self.status_label.setProperty("role", "error" if failed else "caption")
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.setText(status)
        self.status_label.setVisible(bool(status))

        # Saat berpikir, instruksi lama tidak boleh terbaca seolah masih berlaku.
        detail = self.step_detail.text() if (self._has_step or self._completed) else ""
        self.step_title.setVisible(not busy)
        if self._completed:
            self.why_button.hide()
            self.step_detail.setVisible(bool(detail))
        else:
            can_open = bool(detail) and stepping and not busy
            self.why_button.setVisible(can_open)
            self.why_button.setText(WHY_HIDE if self._detail_open else WHY)
            self.step_detail.setVisible(can_open and self._detail_open)

    def _show_last_exchange(self) -> None:
        """Hanya tanya-jawab dari compact. Tujuan dari jendela utama sudah jadi langkahnya."""
        if not self._sending:
            self._own_exchange = False
        conversation = self.session.current
        own = self._own_exchange and conversation is not None
        messages = last_exchange(conversation.messages) if own else []
        self.conversation.show_messages(messages)
        self.conversation.scroll_to_top()

    def _on_message_added(self, conversation: Conversation, message: Message) -> None:
        if conversation is not self.session.current:
            return
        if message.role is Role.USER:
            self._own_exchange = self._sending
            self.conversation.show_messages([])
        if not self._own_exchange:
            return
        self.conversation.add_message(message)
        if message.role is Role.KAELO:
            self._announce(f"{self.conversation.speaker}: {message.text}")

    def _refresh_auto(self) -> bool:
        """CP7: saat Kaelo lanjut sendiri, Sudah kuklik hanya cadangan, bukan aksi utama."""
        failed = bool(self._error)
        busy = self._analyzing
        stepping = self._has_step and not self._completed and not failed
        paused = stepping and self._paused and not busy
        auto = (
            bool(self._auto_app) and self._ai and stepping and not busy and not paused
            and not self._verify
        )
        set_variant(
            self.next_button,
            ButtonVariant.SECONDARY if paused or auto else ButtonVariant.PRIMARY,
        )
        self.auto_hint.setText(AUTO_HINT.format(app=self._auto_app) if auto else "")
        self.auto_hint.setVisible(auto)
        if self._ai and stepping and not self._verify:
            self.next_button.setAccessibleDescription(CLICKED_HELP_AUTO if auto else CLICKED_HELP)
        return auto

    def _toggle_detail(self) -> None:
        self._detail_open = not self._detail_open
        self._refresh_state()
        if self._detail_open:
            self._announce(self.step_detail.text())

    def _on_thinking_stage(self, stage: str) -> None:
        if stage:
            self._announce(f"Kaelo sedang berpikir. {stage}")

    def _demo_tag(self) -> str:
        return "" if self._ai else DEMO_TAG

    def _refresh_privacy(self) -> None:
        if self._watching:
            text = WATCHING.format(app=self._watching)
            help_text = (WATCHING_HELP_AI if self._ai else WATCHING_HELP).format(
                app=self._watching
            )
        else:
            text = PRIVACY_AI if self._ai else PRIVACY
            help_text = text
        self.privacy_status.setText(text)
        self.privacy_status.setToolTip(help_text)
        self.privacy_status.setAccessibleDescription(help_text)

    def _on_busy(self, busy: bool) -> None:
        self.orb.set_mood(Mood.THINKING if busy else Mood.HAPPY)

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

    def _face(self) -> int:
        return FACE_DENSE if self._dense else FACE

    def _arrange_orb(self, *_: object) -> None:
        """Wajah Kaelo di atas composer, teks berhenti sebelum halonya terlalu terang."""
        radius = max(self.width() * ORB_RADIUS_RATIO, 1.0)
        face = self._face()
        self._face_space.setFixedHeight(face + ceil(radius * MESSAGE_CLEARANCE))
        self.orb.setGeometry(self.rect())
        self.orb.lower()
        composer_top = self.composer.mapTo(self, QPoint(0, 0)).y()
        top = composer_top - face
        self.orb.set_shape(OrbShape(self.width() / 2, top, radius, face + Space.S), immediate=True)

    def _set_dense(self, dense: bool) -> None:
        if dense == self._dense:
            return
        self._dense = dense
        edge = Space.XS if dense else Space.S
        self._header_layout.setContentsMargins(Space.S, edge, Space.S, 0)
        self._progress_layout.setContentsMargins(Space.L + Space.XS, edge, Space.L, edge)
        self._composer_row.setContentsMargins(Space.S, 0, Space.S, 0)
        self.step_title.setProperty("role", "step" if dense else "guide")
        self.step_title.style().unpolish(self.step_title)
        self.step_title.style().polish(self.step_title)
        self.step_title.updateGeometry()
        self._arrange_orb()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.composer and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self._arrange_orb()
        return False

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        style_title_bar(self)
        self._arrange_orb()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._set_dense(event.size().height() < DENSE_HEIGHT)
        self._arrange_orb()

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
