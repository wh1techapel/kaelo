"""CP7: deteksi perubahan lokal dan lanjut sendiri setelah klik. Gambar sintetis, tanpa layar."""

from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from kaelo.ai.provider import Feedback
from kaelo.screen.change_detector import (
    FOCUS,
    GRID_COLUMNS,
    GRID_ROWS,
    SAMPLE_WIDTH,
    ChangeDetector,
    Verdict,
    cells_in,
    changed_cells,
    make_frame,
)
from kaelo.screen.change_watcher import ChangeWatcher, SampleRequest
from kaelo.tutor.controller import AUTO_PER_STEP, GuidanceController, State
from screen_fakes import OBS, FakeWindows
from test_ai_flow import Kaelo, ScriptedAI, guide, kaelo, settle, start, wait_for  # noqa: F401
from waiting import wait_until

WINDOW = QRect(0, 0, 1600, 900)
DARK = QColor("#121212")


def screen(*paint: tuple[QRect, str], size: QRect = WINDOW) -> QImage:
    image = QImage(size.width(), size.height(), QImage.Format.Format_RGB32)
    image.fill(DARK)
    painter = QPainter(image)
    for rect, color in paint:
        painter.fillRect(rect, QColor(color))
    painter.end()
    return image


MENU = (QRect(200, 150, 360, 420), "#3a3a3a")  # menu yang terbuka setelah klik
ICON = QRect(790, 830, 20, 20)  # ikon kecil, misalnya play


# Bagian murni


def test_cells_cover_the_box() -> None:
    width, height = SAMPLE_WIDTH, 180
    assert cells_in(QRectF(0, 0, 1, 1), width, height) == {0}
    last = GRID_COLUMNS * GRID_ROWS - 1
    assert cells_in(QRectF(width - 1, height - 1, 1, 1), width, height) == {last}
    assert cells_in(QRectF(), width, height) == set()


def test_same_picture_has_no_change() -> None:
    assert changed_cells(make_frame(screen()), make_frame(screen())) == set()


def test_hover_tint_is_not_a_change() -> None:
    hover = screen((QRect(700, 400, 200, 60), "#262626"))  # sedikit lebih terang

    assert changed_cells(make_frame(screen()), make_frame(hover)) == set()


def test_menu_is_a_change() -> None:
    assert len(changed_cells(make_frame(screen()), make_frame(screen(MENU)))) > 10


def test_small_icon_needs_the_focus_area() -> None:
    before = screen((ICON, "#ffffff"))
    after = screen((ICON, "#ffffff"), (QRect(796, 834, 3, 12), "#000000"),
                   (QRect(802, 834, 3, 12), "#000000"))

    assert changed_cells(make_frame(before), make_frame(after)) == set()
    assert changed_cells(make_frame(before, focus=ICON), make_frame(after, focus=ICON)) == {FOCUS}


def feed(detector: ChangeDetector, image: QImage, had_input: bool = True, **kwargs) -> Verdict:
    return detector.feed(make_frame(image, **kwargs), recent_input=had_input)


def test_change_must_settle_and_follow_input() -> None:
    detector = ChangeDetector()

    assert feed(detector, screen()) is Verdict.BASELINE
    assert feed(detector, screen()) is Verdict.QUIET
    assert feed(detector, screen(MENU)) is Verdict.SETTLING  # baru berubah, belum stabil
    assert feed(detector, screen(MENU)) is Verdict.SETTLING  # sama sekali
    assert feed(detector, screen(MENU)) is Verdict.CHANGED  # sama dua kali
    assert feed(detector, screen()) is Verdict.DONE  # satu kejadian per langkah


def test_change_without_input_is_background() -> None:
    detector = ChangeDetector()
    feed(detector, screen())

    # Muncul tanpa input (notifikasi, animasi): diabaikan, juga setelah ada input.
    assert feed(detector, screen(MENU), had_input=False) is Verdict.QUIET
    assert feed(detector, screen(MENU), had_input=True) is Verdict.QUIET

    # Perubahan lain yang mulai tepat setelah input tetap terlihat.
    clicked = screen(MENU, (QRect(1000, 500, 300, 200), "#ffffff"))
    assert feed(detector, clicked, had_input=True) is Verdict.SETTLING
    assert feed(detector, clicked, had_input=False) is Verdict.SETTLING
    assert feed(detector, clicked, had_input=False) is Verdict.CHANGED


def test_aliased_blink_never_fires_without_input() -> None:
    # Video berkedip tiap 500 ms, sampel tiap 1 detik: sesekali terambil di fase lain.
    detector = ChangeDetector()
    video = QRect(900, 100, 500, 300)
    phases = ["#505050"] * 4 + ["#ffffff"] * 3 + ["#505050"] * 2
    verdicts = [feed(detector, screen((video, color)), had_input=False) for color in phases]

    assert Verdict.CHANGED not in verdicts


def test_animation_alone_never_fires() -> None:
    detector = ChangeDetector()
    feed(detector, screen())
    video = QRect(900, 100, 500, 300)
    verdicts = [
        feed(detector, screen((video, "#ffffff" if step % 2 else "#505050")))
        for step in range(8)
    ]

    assert Verdict.CHANGED not in verdicts
    assert verdicts[-1] is Verdict.QUIET  # sel video sudah dikenali hidup


def test_click_is_seen_even_while_something_animates() -> None:
    detector = ChangeDetector()
    clock = QRect(100, 860, 60, 20)
    for step in range(4):
        feed(detector, screen((clock, "#ffffff" if step % 2 else "#808080")))

    first = feed(detector, screen((clock, "#ffffff"), MENU))
    second = feed(detector, screen((clock, "#808080"), MENU))
    third = feed(detector, screen((clock, "#ffffff"), MENU))

    assert first is Verdict.SETTLING
    assert second is Verdict.SETTLING
    assert third is Verdict.CHANGED


def test_kaelo_windows_are_ignored() -> None:
    detector = ChangeDetector()
    compact = QRect(1250, 100, 340, 560)
    feed(detector, screen(), masks=[compact])
    feed(detector, screen((compact, "#ff8800")), masks=[compact])

    assert feed(detector, screen((compact, "#ff8800")), masks=[compact]) is Verdict.QUIET


def test_resized_window_starts_again() -> None:
    detector = ChangeDetector()
    feed(detector, screen())

    assert feed(detector, screen(size=QRect(0, 0, 1200, 900))) is Verdict.BASELINE


# Pengawas


@dataclass
class ScriptedGrabber:
    """Satu gambar per sampel. Pasangan gambar dalam satu sampel selalu sama."""

    images: list[QImage] = field(default_factory=list)
    grabbed: list[QRect] = field(default_factory=list)

    def grab(self, rect: QRect, window: int = 0) -> QImage:
        self.grabbed.append(QRect(rect))
        image = self.images[0]
        if len(self.grabbed) % 2 == 0 and len(self.images) > 1:
            self.images.pop(0)
        return image


def make_watcher(images: list[QImage], idle: int = 0) -> tuple[ChangeWatcher, ScriptedGrabber]:
    grabber = ScriptedGrabber(list(images))
    watcher = ChangeWatcher(FakeWindows(idle=idle), grabber, threaded=False, pair_gap_s=0)
    return watcher, grabber


def test_watcher_reports_one_change(qapp: QApplication) -> None:
    watcher, _ = make_watcher([screen(), screen(MENU), screen(MENU), screen(MENU), screen(MENU)])
    events: list[bool] = []
    watcher.changed.connect(lambda: events.append(True))
    watcher.arm(lambda: SampleRequest(WINDOW))

    for _ in range(5):
        watcher._tick()

    assert events == [True]
    assert not watcher.armed  # berhenti setelah satu kejadian


def test_watcher_does_not_look_while_the_user_is_elsewhere(qapp: QApplication) -> None:
    watcher, grabber = make_watcher([screen()])
    watcher.arm(lambda: None)

    for _ in range(3):
        watcher._tick()

    assert grabber.grabbed == []


def test_quiet_user_never_triggers(qapp: QApplication) -> None:
    watcher, _ = make_watcher([screen(), screen(MENU), screen(MENU), screen(MENU)], idle=10**9)
    events: list[bool] = []
    watcher.changed.connect(lambda: events.append(True))
    watcher.arm(lambda: SampleRequest(WINDOW))

    for _ in range(4):
        watcher._tick()

    assert events == []


def test_disarm_stops_sampling(qapp: QApplication) -> None:
    watcher, grabber = make_watcher([screen()])
    watcher.arm(lambda: SampleRequest(WINDOW))
    watcher.disarm()

    watcher._tick()

    assert grabber.grabbed == []
    assert not watcher._timer.isActive()


def test_late_sample_from_an_old_step_is_dropped(qapp: QApplication) -> None:
    watcher, _ = make_watcher([screen()])
    events: list[bool] = []
    watcher.changed.connect(lambda: events.append(True))
    watcher.arm(lambda: SampleRequest(WINDOW))
    old = watcher._generation
    watcher.arm(lambda: SampleRequest(WINDOW))

    watcher._on_sampled(old, str(Verdict.CHANGED))

    assert events == []
    assert watcher.armed


def test_broken_capture_is_quiet(qapp: QApplication) -> None:
    class Broken:
        def grab(self, rect: QRect, window: int = 0) -> QImage:
            raise OSError("layar terkunci")

    watcher = ChangeWatcher(FakeWindows(idle=0), Broken(), threaded=False, pair_gap_s=0)
    watcher.arm(lambda: SampleRequest(WINDOW))
    watcher._tick()

    assert watcher.last_verdict == Verdict.QUIET
    assert watcher.armed


# Controller


def test_auto_next_is_limited_per_instruction(qapp: QApplication) -> None:
    controller = GuidanceController(ScriptedAI(), max_requests=10)
    controller.request_guidance("Jeda lagu")
    controller.grant_consent(OBS)
    controller.receive(guide("Klik Pause."))

    assert controller.auto_available
    assert controller.auto_next()
    assert controller.pending == (Feedback.CHANGED, 2)
    controller.receive(guide("Klik Pause."))  # Gemini mengulang langkah yang sama

    assert AUTO_PER_STEP == 1
    assert not controller.auto_available
    assert not controller.auto_next()

    assert controller.next_step()  # tombol tetap bisa
    controller.receive(guide("Klik Next."))
    assert controller.auto_available  # instruksi baru, jatah pulih


def test_auto_next_only_while_waiting(qapp: QApplication) -> None:
    controller = GuidanceController(ScriptedAI(), max_requests=10)
    controller.request_guidance("x")
    controller.grant_consent(OBS)

    assert controller.state is State.ANALYZING
    assert not controller.auto_next()


def test_demo_never_advances_by_itself(qapp: QApplication) -> None:
    controller = GuidanceController()
    assert not controller.auto_available


# Alur lewat coordinator


@pytest.fixture
def watching(qapp: QApplication, kaelo: Kaelo) -> Iterator[Kaelo]:  # noqa: F811
    kaelo.coordinator.changes._threaded = False
    kaelo.coordinator.changes._pair_gap_s = 0
    start(qapp, kaelo, guide("Klik Pause."))
    wait_for(qapp, kaelo, State.WAITING_FOR_USER)
    yield kaelo


def tick(qapp: QApplication, kaelo: Kaelo, color: str) -> None:
    kaelo.screen.grabber.color = color
    kaelo.coordinator.changes._tick()
    settle(qapp)


def test_step_is_watched_and_the_button_becomes_a_fallback(
    qapp: QApplication, watching: Kaelo
) -> None:
    compact = watching.compact

    assert watching.coordinator.changes.armed
    assert compact.auto_hint.isVisible()
    assert "lanjut sendiri" in compact.auto_hint.text()
    assert compact.next_button.property("variant") == "secondary"
    assert "Cadangan" in compact.next_button.accessibleDescription()


def test_click_change_asks_for_the_next_step_once(qapp: QApplication, watching: Kaelo) -> None:
    watching.screen.windows.idle = 0  # pengguna baru saja memakai mouse
    watching.ai.replies.append(guide("Klik Pause."))
    tick(qapp, watching, "#123456")  # gambar awal
    tick(qapp, watching, "#ffffff")  # berubah
    tick(qapp, watching, "#ffffff")  # sama sekali
    tick(qapp, watching, "#ffffff")  # sama dua kali

    assert wait_until(lambda: len(watching.ai.requests) == 2)
    assert watching.ai.requests[-1].feedback is Feedback.CHANGED
    wait_for(qapp, watching, State.WAITING_FOR_USER)
    # Gemini mengulang langkah yang sama: tidak diawasi lagi, tombol kembali utama.
    assert not watching.coordinator.changes.armed
    assert not watching.compact.auto_hint.isVisible()
    assert watching.compact.next_button.property("variant") == "primary"


def test_idle_user_is_not_guessed(qapp: QApplication, watching: Kaelo) -> None:
    watching.screen.windows.idle = 10**9
    for color in ("#123456", "#ffffff", "#ffffff", "#ffffff"):
        tick(qapp, watching, color)

    assert len(watching.ai.requests) == 1
    assert watching.controller.state is State.WAITING_FOR_USER


def test_nothing_is_sampled_while_the_user_is_elsewhere(qapp: QApplication, watching: Kaelo) -> None:
    watching.screen.windows.foreground = 999
    watching.coordinator.watcher.check()
    watching.coordinator.watcher.check()
    before = len(watching.screen.grabber.grabbed)

    tick(qapp, watching, "#ffffff")

    assert len(watching.screen.grabber.grabbed) == before


def test_turning_it_off_in_settings_stops_watching(qapp: QApplication, watching: Kaelo) -> None:
    watching.main.settings.auto_switch.setChecked(False)

    assert not watching.coordinator.changes.armed
    assert not watching.compact.auto_hint.isVisible()
    assert watching.compact.next_button.property("variant") == "primary"

    watching.main.settings.auto_switch.setChecked(True)
    assert watching.coordinator.changes.armed


def test_pause_and_end_stop_watching(qapp: QApplication, watching: Kaelo) -> None:
    watching.compact.pause_button.click()
    settle(qapp)
    assert not watching.coordinator.changes.armed

    watching.compact.pause_button.click()
    settle(qapp)
    assert watching.coordinator.changes.armed

    watching.compact.end_button.click()
    settle(qapp)
    assert not watching.coordinator.changes.armed


def test_flicker_inside_one_sample_marks_animation() -> None:
    detector = ChangeDetector()
    video = QRect(900, 100, 500, 300)
    video_cells = changed_cells(make_frame(screen()), make_frame(screen((video, "#ffffff"))))
    feed(detector, screen())
    detector.feed(make_frame(screen()), True, video_cells)
    detector.feed(make_frame(screen()), True, video_cells)

    # Video sudah dikenali hidup: perubahan fasenya tidak pernah dihitung sebagai klik.
    verdicts = [detector.feed(make_frame(screen((video, "#ffffff"))), True) for _ in range(3)]
    assert Verdict.CHANGED not in verdicts
