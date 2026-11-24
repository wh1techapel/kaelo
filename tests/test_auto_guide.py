"""Mode otomatis (R.4): tebak aplikasi dari tujuan, izin sekali, chat langsung memandu."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from kaelo.screen.windows import TargetWindow
from kaelo.tutor.app_match import MatchKind, match_target
from kaelo.tutor.consent_store import (
    CONSENT_VERSION,
    FileConsent,
    MemoryConsent,
    consent_scope,
    default_path,
)
from kaelo.tutor.controller import GuidanceController, State
from kaelo.tutor.demo_replies import DemoResponder
from kaelo.tutor.session import ConversationSession, Role
from kaelo.ui.compact_window import CompactWindow
from kaelo.ui.main_window import MainWindow
from kaelo.ui.overlay_window import OverlayWindow
from kaelo.ui.theme import EMBER, apply_theme
from kaelo.ui.window_coordinator import (
    APP_WAIT_TICKS,
    AUTO_NOT_OPEN,
    AUTO_PRIVATE,
    AUTO_START,
    AUTO_STILL_CLOSED,
    CONSENT_GIVEN,
    CONSENT_MISSING,
    WindowCoordinator,
)
from screen_fakes import FakeScreen
from test_ai_flow import ScriptedAI, guide
from waiting import wait_until

SPOTIFY = TargetWindow(handle=201, process_id=21, title="Spotify Premium", process_name="Spotify.exe")
DISCORD = TargetWindow(handle=202, process_id=22, title="#umum - Discord", process_name="Discord.exe")
CHROME_YT = TargetWindow(
    handle=203, process_id=23, title="Lofi - YouTube - Google Chrome", process_name="chrome.exe"
)
CHROME_DOCS = TargetWindow(
    handle=204, process_id=23, title="Tugas - Google Docs - Google Chrome", process_name="chrome.exe"
)
SETTINGS = TargetWindow(
    handle=205, process_id=24, title="Settings", process_name="SystemSettings.exe"
)
VAULT = TargetWindow(handle=206, process_id=25, title="My vault", process_name="Bitwarden.exe")
SPOTIFY_2 = TargetWindow(handle=207, process_id=21, title="Spotify mini", process_name="Spotify.exe")


# Tebak aplikasi


@pytest.mark.parametrize(
    ("goal", "targets", "kind", "target"),
    [
        ("Gimana cara pause lagu di Spotify?", [DISCORD, SPOTIFY], MatchKind.FOUND, SPOTIFY),
        ("cara mute temen di dc", [SPOTIFY, DISCORD], MatchKind.FOUND, DISCORD),
        ("putar video youtube lebih cepat", [CHROME_DOCS, CHROME_YT, SPOTIFY],
         MatchKind.FOUND, CHROME_YT),
        ("ubah setting notifikasi discord", [SETTINGS, DISCORD], MatchKind.FOUND, DISCORD),
        ("pause lagunya", [SPOTIFY], MatchKind.FOUND, SPOTIFY),  # satu-satunya aplikasi
        ("pause lagunya", [DISCORD, SPOTIFY], MatchKind.CHOOSE, DISCORD),  # paling atas disarankan
        ("cara ubah setting", [DISCORD, SETTINGS], MatchKind.CHOOSE, SETTINGS),  # kata umum saja
        ("pause spotify", [SPOTIFY, SPOTIFY_2], MatchKind.FOUND, SPOTIFY),  # yang paling atas
        ("pause lagunya", [VAULT, SPOTIFY], MatchKind.FOUND, SPOTIFY),  # privat tidak dihitung
    ],
)
def test_the_app_is_guessed_from_the_goal(
    goal: str, targets: list[TargetWindow], kind: MatchKind, target: TargetWindow
) -> None:
    match = match_target(goal, targets)

    assert match.kind is kind
    assert match.target == target


def test_named_app_that_is_closed_is_asked_to_open() -> None:
    match = match_target("cara search lagu di Spotify", [DISCORD])

    assert match.kind is MatchKind.NOT_OPEN
    assert match.app_name == "Spotify"
    assert match.target is None


def test_password_managers_are_refused() -> None:
    assert match_target("buka bitwarden", [VAULT, SPOTIFY]).kind is MatchKind.PRIVATE
    assert match_target("cara pakai password manager", [SPOTIFY]).kind is MatchKind.PRIVATE


def test_nothing_open_is_reported() -> None:
    assert match_target("pause lagunya", []).kind is MatchKind.NOTHING_OPEN
    assert match_target("pause lagunya", [VAULT]).kind is MatchKind.NOTHING_OPEN


def test_words_inside_other_words_do_not_count() -> None:
    # "dc" di dalam "adc" dan "obs" di dalam "obsesi" bukan nama aplikasi.
    match = match_target("obsesi adc", [DISCORD, SPOTIFY])

    assert match.kind is MatchKind.CHOOSE


# Izin tersimpan


def test_file_consent_is_remembered_and_revoked(tmp_path: Path) -> None:
    store = FileConsent(tmp_path / "Kaelo" / "consent.json")
    assert not store.granted("ai:free")

    store.grant("ai:free")

    assert store.granted("ai:free")
    assert not store.granted("ai:paid")  # paket lain meminta izin lagi
    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert set(data) == {"version", "scope", "date"}  # tidak ada tujuan atau judul
    store.revoke()
    assert not store.granted("ai:free")
    store.revoke()  # aman dipanggil lagi


@pytest.mark.parametrize(
    "content",
    ["bukan json", "[]", json.dumps({"version": CONSENT_VERSION + 1, "scope": "ai:free"})],
)
def test_broken_or_old_consent_asks_again(tmp_path: Path, content: str) -> None:
    path = tmp_path / "consent.json"
    path.write_text(content, encoding="utf-8")

    assert not FileConsent(path).granted("ai:free")


def test_scope_depends_on_the_paid_tier_not_the_model() -> None:
    assert consent_scope("", False) == "demo"
    assert consent_scope("Gemini (a)", False) == consent_scope("Gemini (b)", False) == "ai:free"
    assert consent_scope("Gemini (a)", True) == "ai:paid"


def test_tests_never_touch_the_owners_appdata() -> None:
    assert "kaelo-test-" in str(default_path())


def test_memory_consent_never_remembers() -> None:
    store = MemoryConsent()
    store.grant("ai:free")

    assert not store.remembers
    assert not store.granted("ai:free")


# Alur otomatis lewat coordinator


@dataclass
class Auto:
    session: ConversationSession
    controller: GuidanceController
    main: MainWindow
    compact: CompactWindow
    coordinator: WindowCoordinator
    screen: FakeScreen
    ai: ScriptedAI
    store: FileConsent


def settle(qapp: QApplication) -> None:
    for _ in range(5):
        qapp.processEvents()


@pytest.fixture
def auto(qapp: QApplication, tmp_path: Path) -> Iterator[Auto]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    responder = DemoResponder(session, delay_ms=0)
    ai = ScriptedAI()
    controller = GuidanceController(ai, max_requests=5)
    main = MainWindow(session, responder)
    main.set_ai(ai.label)
    main.set_auto_guide(True)
    compact = CompactWindow(session, responder)
    overlay = OverlayWindow()
    screen = FakeScreen()
    screen.windows.targets = [DISCORD, SPOTIFY]
    store = FileConsent(tmp_path / "consent.json")
    coordinator = WindowCoordinator(
        main, compact, overlay, controller,
        windows=screen.windows, capture=screen.service(), leave=lambda: None,
        consent_store=store,
    )
    main.show()
    settle(qapp)
    yield Auto(session, controller, main, compact, coordinator, screen, ai, store)
    coordinator.shutdown()
    coordinator.worker.cancel()
    for item in (coordinator, overlay, compact, main, controller, session):
        item.deleteLater()
    settle(qapp)


def say(qapp: QApplication, auto: Auto, text: str, *replies: object) -> None:
    auto.ai.replies.extend(replies)
    auto.main.composer.prefill(text)
    auto.main.composer.send_button.click()
    QTest.qWait(10)
    settle(qapp)


def kaelo_replies(auto: Auto) -> list[str]:
    conversation = auto.session.current
    assert conversation is not None
    return [m.text for m in conversation.messages if m.role is Role.KAELO]


def end(qapp: QApplication, auto: Auto) -> None:
    auto.controller.stop()
    settle(qapp)


def test_first_goal_asks_consent_once_with_the_app_chosen(qapp: QApplication, auto: Auto) -> None:
    assert CONSENT_MISSING in auto.main.settings.values["Izin panduan"].text()

    say(qapp, auto, "Gimana cara pause lagu di Spotify?", guide("Klik Pause."))

    dialog = auto.coordinator.consent
    assert auto.controller.state is State.CONSENT_REQUIRED
    assert dialog.isVisible()
    assert dialog.needs_consent
    assert dialog.selected_target() == SPOTIFY  # sudah terpilih dari tujuan
    assert "jangan tanya lagi" in dialog.agree.text()

    dialog.agree.setChecked(True)
    dialog.start_button.click()
    assert wait_until(lambda: auto.controller.state is State.WAITING_FOR_USER)

    assert auto.store.granted("ai:free")
    assert auto.controller.target == SPOTIFY
    assert AUTO_START.format(app="Spotify") in kaelo_replies(auto)
    assert auto.compact.privacy_status.text() == "Kaelo melihat Spotify"
    assert CONSENT_GIVEN in auto.main.settings.values["Izin panduan"].text()
    assert auto.main.settings.revoke_button.isVisibleTo(auto.main.settings)


def test_after_consent_a_goal_starts_without_any_dialog(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")

    say(qapp, auto, "cara mute temen di dc", guide("Klik ikon mikrofon."))
    assert wait_until(lambda: auto.controller.state is State.WAITING_FOR_USER)

    assert not auto.coordinator.consent.isVisible()
    assert auto.controller.target == DISCORD
    assert auto.ai.requests[0].goal == "cara mute temen di dc"
    assert AUTO_START.format(app="Discord") in kaelo_replies(auto)
    assert auto.compact.isVisible() and not auto.main.isVisible()


def test_unsure_app_opens_a_picker_without_consent_again(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")

    say(qapp, auto, "pause lagunya", guide("Klik Pause."))

    dialog = auto.coordinator.consent
    assert dialog.isVisible()
    assert not dialog.needs_consent
    assert not dialog.consent_part.isVisibleTo(dialog)
    assert dialog.selected_target() == DISCORD  # jendela paling atas disarankan
    dialog.target_select.setCurrentIndex(1)
    dialog.start_button.click()  # tanpa centang, izin sudah ada
    assert wait_until(lambda: auto.controller.state is State.WAITING_FOR_USER)
    assert auto.controller.target == SPOTIFY


def test_closed_app_is_waited_for_then_guided(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")
    auto.screen.windows.targets = [DISCORD]

    say(qapp, auto, "cara search lagu di Spotify", guide("Klik kolom cari."))
    assert kaelo_replies(auto) == [AUTO_NOT_OPEN.format(app="Spotify")]
    assert auto.controller.state is State.IDLE

    auto.screen.windows.targets = [SPOTIFY, DISCORD]
    auto.coordinator._check_waited_app()
    assert wait_until(lambda: auto.controller.state is State.WAITING_FOR_USER)
    assert auto.controller.target == SPOTIFY


def test_waiting_for_an_app_gives_up_politely(qapp: QApplication, auto: Auto) -> None:
    auto.screen.windows.targets = [DISCORD]
    say(qapp, auto, "cara search lagu di Spotify")

    for _ in range(APP_WAIT_TICKS):
        auto.coordinator._check_waited_app()

    assert kaelo_replies(auto)[-1] == AUTO_STILL_CLOSED.format(app="Spotify")
    assert not auto.coordinator._wait_timer.isActive()


def test_private_apps_are_refused_in_chat(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")
    say(qapp, auto, "buka bitwarden dan salin passwordnya")

    assert kaelo_replies(auto) == [AUTO_PRIVATE]
    assert auto.controller.state is State.IDLE
    assert not auto.coordinator.consent.isVisible()


def test_private_windows_are_never_offered(qapp: QApplication, auto: Auto) -> None:
    auto.screen.windows.targets = [VAULT, SPOTIFY]
    say(qapp, auto, "pause lagunya")

    dialog = auto.coordinator.consent
    titles = [dialog.target_select.itemText(i) for i in range(dialog.target_select.count())]
    assert titles == [SPOTIFY.title]


def test_revoking_asks_again_next_time(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")
    auto.coordinator._refresh_consent_status()

    auto.main.settings.revoke_button.click()

    assert not auto.store.granted("ai:free")
    assert CONSENT_MISSING in auto.main.settings.values["Izin panduan"].text()
    say(qapp, auto, "pause spotify", guide("Klik Pause."))
    assert auto.coordinator.consent.isVisible()
    assert auto.coordinator.consent.needs_consent


def test_new_goal_replaces_a_paused_session(qapp: QApplication, auto: Auto) -> None:
    auto.store.grant("ai:free")
    say(qapp, auto, "pause spotify", guide("Klik Pause."))
    assert wait_until(lambda: auto.controller.state is State.WAITING_FOR_USER)
    auto.compact.expand_button.click()
    settle(qapp)
    assert auto.main.isVisible()

    say(qapp, auto, "cara mute di discord", guide("Klik mikrofon."))
    assert wait_until(lambda: auto.controller.target == DISCORD)


def test_without_auto_mode_chat_still_replies(qapp: QApplication, auto: Auto) -> None:
    auto.main.set_auto_guide(False)
    say(qapp, auto, "pause spotify")
    QTest.qWait(20)
    settle(qapp)

    assert auto.controller.state is State.IDLE
    assert len(kaelo_replies(auto)) == 1  # balasan biasa, bukan panduan


@pytest.mark.parametrize(
    ("platform", "parts"),
    [
        ("darwin", ("Library", "Application Support", "Kaelo", "consent.json")),
        ("win32", ("Kaelo", "consent.json")),
    ],
)
def test_consent_file_lives_in_the_usual_folder_of_each_system(
    monkeypatch: pytest.MonkeyPatch, platform: str, parts: tuple[str, ...]
) -> None:
    from kaelo.tutor import consent_store

    monkeypatch.delenv("KAELO_STATE_DIR", raising=False)
    monkeypatch.setattr(consent_store.sys, "platform", platform)

    assert consent_store.default_path().parts[-len(parts):] == parts
