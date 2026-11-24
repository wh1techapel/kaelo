"""Lapisan layar macOS (M1) dengan data tiruan. Tidak memanggil pyobjc, jadi jalan di Windows.

Kamus jendela meniru keluaran CGWindowListCopyWindowInfo. Panggilan Quartz yang asli
diuji di Mac (M3).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest
from PySide6.QtCore import QPoint, QRect

from kaelo.screen.apps import app_display_name, app_key, is_private_app, looks_sensitive
from kaelo.screen.mac import MacWindows, NoShield
from kaelo.screen.platform import UnsupportedPlatform, create_screen_platform
from kaelo.screen.windows import Problem, TargetWindow
from kaelo.tutor.app_match import MatchKind, match_target

OWN_PID = 99
SCREEN = QRect(0, 0, 1440, 900)


def window(
    number: int,
    pid: int,
    bounds: tuple[int, int, int, int],
    name: str = "",
    owner: str = "App",
    layer: int = 0,
    alpha: float = 1.0,
    onscreen: bool = True,
) -> dict[str, Any]:
    x, y, width, height = bounds
    info: dict[str, Any] = {
        "kCGWindowNumber": number,
        "kCGWindowOwnerPID": pid,
        "kCGWindowOwnerName": owner,
        "kCGWindowBounds": {"X": x, "Y": y, "Width": width, "Height": height},
        "kCGWindowLayer": layer,
        "kCGWindowAlpha": alpha,
    }
    if name:
        info["kCGWindowName"] = name
    if onscreen:
        info["kCGWindowIsOnscreen"] = True
    return info


SAFARI = window(10, 1, (100, 80, 900, 700), "Gmail - Kotak Masuk", "Safari")
SPOTIFY = window(20, 2, (200, 120, 800, 600), "", "Spotify")  # tanpa izin: judul kosong


@dataclass
class FakeMac:
    front: list[dict[str, Any]] = field(default_factory=lambda: [SAFARI, SPOTIFY])
    above: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    identities: dict[int, str] = field(
        default_factory=lambda: {1: "com.apple.safari", 2: "com.spotify.client"}
    )
    frontmost: int = 1
    idle: float = 2.5
    idle_fails: bool = False
    activated: list[int] = field(default_factory=list)
    screen_rects: list[QRect] = field(default_factory=lambda: [QRect(SCREEN)])

    def windows_front_to_back(self) -> Sequence[dict[str, Any]]:
        return list(self.front)

    def window_info(self, number: int) -> dict[str, Any] | None:
        return next((info for info in self.front if info["kCGWindowNumber"] == number), None)

    def windows_above(self, number: int) -> Sequence[dict[str, Any]]:
        return self.above.get(number, [])

    def app_identity(self, process_id: int) -> str:
        return self.identities.get(process_id, "")

    def frontmost_process_id(self) -> int:
        return self.frontmost

    def idle_seconds(self) -> float:
        if self.idle_fails:
            raise OSError("CGEventSource gagal")
        return self.idle

    def activate(self, process_id: int) -> bool:
        self.activated.append(process_id)
        return True

    def screens(self) -> Sequence[QRect]:
        return list(self.screen_rects)


def mac(system: FakeMac | None = None, **kwargs: Any) -> tuple[MacWindows, FakeMac]:
    system = system or FakeMac()
    return MacWindows(system, own_process=OWN_PID, **kwargs), system


# Daftar jendela


def test_targets_keep_front_to_back_order_and_use_bundle_ids() -> None:
    windows, _ = mac()

    targets = windows.find_targets()

    assert [t.handle for t in targets] == [10, 20]
    assert [t.process_name for t in targets] == ["com.apple.safari", "com.spotify.client"]
    assert targets[0].title == "Gmail - Kotak Masuk"


def test_title_falls_back_to_app_name_without_screen_recording() -> None:
    windows, _ = mac()

    assert windows.find_targets()[1].title == "Spotify"


@pytest.mark.parametrize(
    "info",
    [
        window(30, OWN_PID, (0, 0, 400, 300), "Kaelo", "Python"),  # Kaelo sendiri
        window(31, 3, (0, 0, 20, 300), "Helper"),  # terlalu sempit
        window(32, 3, (0, 0, 400, 300), "Menu", layer=25),  # bukan lapisan normal
        window(33, 3, (0, 0, 400, 300), "Hantu", alpha=0.0),  # tidak terlihat
        window(34, 4, (0, 0, 400, 300), "", owner="Dock"),  # proses sistem
        window(35, 5, (0, 0, 400, 300), "Tanpa identitas"),  # aplikasi sudah keluar
    ],
)
def test_non_app_windows_are_skipped(info: dict[str, Any]) -> None:
    system = FakeMac(front=[info])
    system.identities.update({3: "com.example.tool", 4: "com.apple.dock"})
    windows, _ = mac(system)

    assert windows.find_targets() == []


def test_app_filter_for_test_tools() -> None:
    windows, _ = mac(app_ids=["com.spotify.client"])

    assert [t.handle for t in windows.find_targets()] == [20]


# Keadaan jendela


def target(info: dict[str, Any], identity: str) -> TargetWindow:
    return TargetWindow(info["kCGWindowNumber"], info["kCGWindowOwnerPID"], "x", identity)


SAFARI_TARGET = target(SAFARI, "com.apple.safari")


def test_usable_window_is_in_points_with_scale_one() -> None:
    windows, _ = mac()

    state = windows.inspect(SAFARI_TARGET)

    assert state.usable
    assert state.rect == QRect(100, 80, 900, 700)
    assert state.screen_origin == QPoint(0, 0)
    assert state.scale == 1.0


@pytest.mark.parametrize(
    "change",
    ["closed", "pid_reused", "app_replaced"],
)
def test_closed_or_reused_window_is_gone(change: str) -> None:
    system = FakeMac()
    if change == "closed":
        system.front = [SPOTIFY]
    elif change == "pid_reused":
        system.front = [window(10, 7, (100, 80, 900, 700), "Lain"), SPOTIFY]
    else:
        system.identities[1] = "com.example.other"
    windows, _ = mac(system)

    assert windows.inspect(SAFARI_TARGET).problem is Problem.GONE


def test_offscreen_window_is_hidden() -> None:
    hidden = window(10, 1, (100, 80, 900, 700), "Gmail", onscreen=False)
    windows, _ = mac(FakeMac(front=[hidden]))

    assert windows.inspect(SAFARI_TARGET).problem is Problem.HIDDEN


def test_window_outside_every_screen_is_off_screen() -> None:
    far = window(10, 1, (3000, 80, 900, 700), "Gmail")
    windows, _ = mac(FakeMac(front=[far]))

    assert windows.inspect(SAFARI_TARGET).problem is Problem.OFF_SCREEN


def test_window_slightly_past_the_edge_is_trimmed() -> None:
    wide = window(10, 1, (0, 25, 1442, 875), "Gmail")
    windows, _ = mac(FakeMac(front=[wide]))

    state = windows.inspect(SAFARI_TARGET)

    assert state.usable
    assert state.rect == QRect(0, 25, 1440, 875)


def test_second_screen_gives_its_origin() -> None:
    right = window(10, 1, (1600, 100, 800, 600), "Gmail")
    system = FakeMac(front=[right], screen_rects=[QRect(SCREEN), QRect(1440, 0, 1920, 1080)])
    windows, _ = mac(system)

    state = windows.inspect(SAFARI_TARGET)

    assert state.usable
    assert state.screen_origin == QPoint(1440, 0)


def test_other_app_on_top_covers_the_target() -> None:
    system = FakeMac()
    system.above[10] = [
        window(40, OWN_PID, (100, 80, 400, 400), "Kaelo"),  # Kaelo sendiri
        window(41, 1, (150, 150, 300, 200), "Dialog Safari"),  # dialog aplikasinya sendiri
        window(42, 6, (0, 0, 1440, 25), "", owner="Menu", layer=24),  # menu bar
        window(43, 6, (150, 150, 300, 200), "Overlay", alpha=0.0),
        window(44, 6, (500, 300, 400, 300), "Catatan", owner="Notes"),
    ]
    windows, _ = mac(system)

    state = windows.inspect(SAFARI_TARGET)

    assert state.problem is Problem.COVERED
    assert state.covering == 1


# Lain-lain


def test_idle_time_is_milliseconds_and_failure_means_recent_input() -> None:
    windows, system = mac()
    assert windows.idle_ms() == 2500

    system.idle_fails = True
    assert windows.idle_ms() == 0


def test_title_and_rect_come_from_the_window() -> None:
    windows, _ = mac()

    assert windows.window_title(SAFARI_TARGET) == "Gmail - Kotak Masuk"
    assert windows.window_title(target(SPOTIFY, "com.spotify.client")) == ""
    assert windows.window_rect(20) == QRect(200, 120, 800, 600)
    assert windows.window_rect(123456) == QRect()  # handle Qt milik Kaelo


def test_activate_brings_the_app_forward_only_while_it_exists() -> None:
    windows, system = mac()

    assert windows.activate(SAFARI_TARGET)
    assert system.activated == [1]

    system.front = [SPOTIFY]
    assert not windows.activate(SAFARI_TARGET)
    assert system.activated == [1]


def test_foreground_comes_from_the_frontmost_app() -> None:
    windows, system = mac()
    system.frontmost = 2

    assert windows.foreground_process_id() == 2


def test_per_window_capture_needs_no_shield() -> None:
    shield = NoShield()

    assert shield.exclude([1, 2])
    shield.restore([1, 2])


def test_platform_factory_refuses_unknown_systems() -> None:
    with pytest.raises(UnsupportedPlatform):
        create_screen_platform("linux")


# Identitas aplikasi


@pytest.mark.parametrize(
    ("bundle", "key", "name"),
    [
        ("com.apple.Safari", "safari", "Safari"),
        ("com.apple.finder", "finder", "Finder"),
        ("com.spotify.client", "spotify", "Spotify"),
        ("com.microsoft.Word", "winword", "Word"),
        ("com.obsproject.obs-studio", "obs64", "OBS Studio"),
        ("com.contoh.editor", "com.contoh.editor", "Editor"),
    ],
)
def test_bundle_ids_share_keys_with_windows(bundle: str, key: str, name: str) -> None:
    assert app_key(bundle) == key
    assert app_display_name(bundle) == name


@pytest.mark.parametrize(
    "bundle",
    [
        "com.apple.keychainaccess",
        "com.apple.Passwords",
        "com.apple.SecurityAgent",
        "com.apple.loginwindow",
        "com.1password.1password",
        "com.bitwarden.desktop",
    ],
)
def test_mac_password_apps_are_private(bundle: str) -> None:
    assert is_private_app(bundle)


def test_mac_password_screens_look_sensitive() -> None:
    assert looks_sensitive("Passwords")
    assert looks_sensitive("Keychain Access")


MAC_TARGETS = [
    TargetWindow(10, 1, "Gmail - Kotak Masuk", "com.apple.safari"),
    TargetWindow(20, 2, "Spotify", "com.spotify.client"),
]


def test_goal_finds_mac_apps_by_name_and_site() -> None:
    assert match_target("pause lagu di spotify", MAC_TARGETS).target == MAC_TARGETS[1]
    found = match_target("cara arsip email di gmail", MAC_TARGETS)
    assert found.kind is MatchKind.FOUND
    assert found.target == MAC_TARGETS[0]


def test_keychain_requests_are_refused() -> None:
    assert match_target("buka keychain", MAC_TARGETS).kind is MatchKind.PRIVATE
