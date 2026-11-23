"""Indikator berpikir (R.2), bola kecil yang ikut berpikir, dan compact yang lebih ringkas (R.3)."""

from collections.abc import Iterator

import pytest
from PySide6.QtWidgets import QApplication, QWidget

from kaelo.screen.apps import app_display_name, app_key
from kaelo.tutor.demo_replies import DemoResponder
from kaelo.tutor.session import ConversationSession
from kaelo.ui.compact_window import USAGE_WARN, CompactWindow
from kaelo.ui.kaelo_bubble import KaeloBubble
from kaelo.ui.orb_motion import Mood
from kaelo.ui.theme import EMBER, apply_theme
from kaelo.ui.thinking_indicator import (
    SLOW_NOTE,
    STILL_VERB,
    VERB_SECONDS,
    VERBS,
    ThinkingIndicator,
    elapsed_text,
    spark_reach,
    verb_at,
)


def settle(qapp: QApplication) -> None:
    for _ in range(3):
        qapp.processEvents()


# Bagian murni


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0, ""), (2.9, ""), (3, "3 dtk"), (59.9, "59 dtk"), (65, "1 mnt 5 dtk")],
)
def test_elapsed_time_appears_only_after_a_short_wait(seconds: float, text: str) -> None:
    assert elapsed_text(seconds) == text


def test_verbs_rotate_and_fade_between_words() -> None:
    order = list(VERBS)

    first, start_opacity = verb_at(order, 0.0)
    middle, middle_opacity = verb_at(order, VERB_SECONDS / 2)
    second, _ = verb_at(order, VERB_SECONDS + VERB_SECONDS / 2)

    assert first == middle == order[0]
    assert second == order[1]
    assert start_opacity == 1.0  # kata pertama langsung terlihat
    assert verb_at(order, VERB_SECONDS)[1] == 0.0  # kata berikutnya memudar masuk
    assert middle_opacity == 1.0
    assert verb_at(order, VERB_SECONDS * len(order) + 0.5)[0] == order[0]  # berputar


def test_verbs_are_short_indonesian_words() -> None:
    assert len(VERBS) >= 8
    assert all(len(verb) <= 20 for verb in VERBS)
    assert len(set(VERBS)) == len(VERBS)


def test_spark_breathes_between_small_and_full() -> None:
    values = [spark_reach(step / 20) for step in range(21)]

    assert min(values) == pytest.approx(0.35)
    assert max(values) == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("process", "name"),
    [
        ("Spotify.exe", "Spotify"),
        ("obs64.exe", "OBS Studio"),
        ("Discord.exe", "Discord"),
        ("msedge.exe", "Edge"),
        ("myapp.exe", "Myapp"),
        ("", "aplikasi pilihanmu"),
    ],
)
def test_process_names_become_friendly_app_names(process: str, name: str) -> None:
    assert app_display_name(process) == name


def test_app_key_ignores_case_and_extension() -> None:
    assert app_key("SPOTIFY.EXE") == app_key("spotify") == "spotify"


# Widget indikator


@pytest.fixture
def indicator(qapp: QApplication) -> Iterator[ThinkingIndicator]:
    apply_theme(qapp, EMBER)
    host = QWidget()
    widget = ThinkingIndicator(host, seed=1)
    host.resize(320, 120)
    host.show()
    settle(qapp)
    yield widget
    widget.stop()
    host.close()
    host.deleteLater()


def test_indicator_is_hidden_until_started(indicator: ThinkingIndicator) -> None:
    assert not indicator.isVisible()
    assert not indicator.is_running


def test_start_shows_the_stage_and_animates(qapp: QApplication, indicator: ThinkingIndicator) -> None:
    indicator.start("Melihat jendela Spotify")
    settle(qapp)

    assert indicator.isVisible()
    assert indicator.is_running
    assert indicator.is_animating
    assert indicator.stage_label.text() == "Melihat jendela Spotify"
    assert "Melihat jendela Spotify" in indicator.accessibleName()
    assert indicator.verb in VERBS


def test_stop_hides_and_stops_every_timer(qapp: QApplication, indicator: ThinkingIndicator) -> None:
    indicator.start("Menunggu jawaban Gemini")
    indicator.stop()
    settle(qapp)

    assert not indicator.isVisible()
    assert not indicator.is_running
    assert not indicator.is_animating
    assert indicator.stage == ""


def test_stage_change_is_announced_once(qapp: QApplication, indicator: ThinkingIndicator) -> None:
    heard: list[str] = []
    indicator.stage_changed.connect(heard.append)

    indicator.start("Membawa Spotify ke depan")
    indicator.set_stage("Membawa Spotify ke depan")
    indicator.set_stage("Melihat jendela Spotify")

    assert heard == ["Membawa Spotify ke depan", "Melihat jendela Spotify"]


def test_animation_off_keeps_a_still_honest_line(
    qapp: QApplication, indicator: ThinkingIndicator
) -> None:
    indicator.set_animation_allowed(False)
    indicator.start("Melihat jendela Spotify")
    settle(qapp)

    assert indicator.is_running  # detik tetap berjalan
    assert not indicator.is_animating
    assert indicator.verb == STILL_VERB
    assert indicator.line.shimmer < 0


def test_high_contrast_has_no_shimmer(qapp: QApplication) -> None:
    apply_theme(qapp, None)
    host = QWidget()
    widget = ThinkingIndicator(host)
    host.show()
    widget.start("Melihat")
    settle(qapp)

    assert not widget.is_animating
    assert widget.verb == STILL_VERB
    widget.stop()
    host.close()
    host.deleteLater()
    apply_theme(qapp, EMBER)


def test_long_wait_says_so(
    qapp: QApplication, indicator: ThinkingIndicator, monkeypatch: pytest.MonkeyPatch
) -> None:
    indicator.start("Menunggu jawaban Gemini")
    monkeypatch.setattr(indicator, "elapsed_seconds", lambda: 16.0)
    indicator._tick()

    assert SLOW_NOTE in indicator.stage_label.text()
    assert indicator.line.elapsed == "16 dtk"


def test_indicator_keeps_animating_when_its_window_is_not_active(
    qapp: QApplication, indicator: ThinkingIndicator
) -> None:
    # Saat berpikir Kaelo membawa aplikasi lain ke depan. Indikator harus tetap hidup.
    other = QWidget()
    other.show()
    other.activateWindow()
    indicator.start("Melihat")
    settle(qapp)

    assert not indicator.window().isActiveWindow()
    assert indicator.can_animate()
    assert indicator.is_animating
    other.close()
    other.deleteLater()


# Bola kecil


def test_bubble_spins_while_thinking(qapp: QApplication) -> None:
    apply_theme(qapp, EMBER)
    bubble = KaeloBubble()
    bubble.show()
    bubble.set_thinking(True)
    settle(qapp)

    assert bubble.is_thinking
    assert bubble.is_animating
    assert "berpikir" in bubble.accessibleName()
    image = bubble.grab().toImage()
    assert not image.isNull()

    bubble.set_thinking(False)
    assert not bubble.is_animating
    assert "berpikir" not in bubble.accessibleName()
    bubble.close()
    bubble.deleteLater()


def test_bubble_does_not_spin_while_hidden(qapp: QApplication) -> None:
    bubble = KaeloBubble()
    bubble.set_thinking(True)

    assert not bubble.is_animating
    bubble.deleteLater()


# Compact


@pytest.fixture
def compact(qapp: QApplication) -> Iterator[CompactWindow]:
    apply_theme(qapp, EMBER)
    session = ConversationSession()
    window = CompactWindow(session, DemoResponder(session))
    window.show_at_right_edge()
    settle(qapp)
    yield window
    window.hide()
    window.deleteLater()
    settle(qapp)


def test_thinking_replaces_the_old_instruction(qapp: QApplication, compact: CompactWindow) -> None:
    compact.set_step(1, None, "Klik tombol Pause.", "Supaya lagunya berhenti.")
    compact.set_analyzing(True)
    compact.set_thinking_stage("Melihat jendela Spotify")
    settle(qapp)

    assert compact.thinking.isVisible()
    assert not compact.step_title.isVisible()
    assert not compact.why_button.isVisible()
    assert not compact.next_button.isEnabled()

    compact.set_analyzing(False)
    compact.set_step(2, None, "Klik Next.")
    settle(qapp)
    assert not compact.thinking.isVisible()
    assert compact.step_title.isVisible()
    assert compact.step_title.text() == "Klik Next."


def test_orb_keeps_moving_while_thinking_even_when_inactive(
    qapp: QApplication, compact: CompactWindow
) -> None:
    other = QWidget()
    other.show()
    other.activateWindow()
    settle(qapp)
    assert not compact.isActiveWindow()
    assert not compact.orb.can_animate()

    compact.orb.set_mood(Mood.THINKING)

    assert compact.orb.can_animate()
    assert compact.orb.is_animating
    other.close()
    other.deleteLater()


def test_footer_names_the_app_being_watched(qapp: QApplication, compact: CompactWindow) -> None:
    compact.set_mode(ai=True, can_go_back=False)
    compact.set_watching("Spotify")

    assert compact.privacy_status.text() == "Kaelo melihat Spotify"
    assert "dikirim ke Gemini" in compact.privacy_status.accessibleDescription()
    assert "dikirim ke Gemini" in compact.privacy_status.toolTip()

    compact.set_watching("")
    assert "dikirim ke Gemini" in compact.privacy_status.text()


def test_ai_request_count_shows_only_near_the_limit(
    qapp: QApplication, compact: CompactWindow
) -> None:
    compact.set_mode(ai=True, can_go_back=False)
    compact.set_usage(2, 20)
    settle(qapp)
    assert not compact.usage_label.isVisible()

    compact.set_usage(20 - USAGE_WARN, 20)
    settle(qapp)
    assert compact.usage_label.isVisible()
    assert "15 dari 20" in compact.usage_label.text()


def test_window_sample_button_is_only_for_demo(qapp: QApplication, compact: CompactWindow) -> None:
    compact.set_capture_available(True)
    settle(qapp)
    assert compact.snapshot.isVisible()

    compact.set_mode(ai=True, can_go_back=False)
    compact.set_capture_available(True)
    settle(qapp)
    assert not compact.snapshot.isVisible()


def test_why_closes_again_on_the_next_step(qapp: QApplication, compact: CompactWindow) -> None:
    compact.set_step(1, 6, "Klik +.", "Membuka daftar sumber.")
    compact.why_button.click()
    assert compact.step_detail.isVisible()

    compact.set_step(2, 6, "Pilih Video Capture Device.", "Sumber untuk webcam.")
    settle(qapp)
    assert not compact.step_detail.isVisible()
    assert compact.why_button.text() == "Kenapa?"
