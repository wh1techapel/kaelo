"""Perintah diagnosis `python -m kaelo.doctor` (M2). Pemeriksaan Mac diuji dengan nilai tiruan."""

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

from kaelo import doctor
from kaelo.config import Provider, Settings
from kaelo.doctor import (
    Check,
    Status,
    check_ai,
    check_idle,
    check_packages,
    check_permission,
    check_python,
    check_system,
    check_venv,
    check_windows,
    exit_code,
    parse_requirements,
    report,
)
from kaelo.screen.capture import CaptureFailure, CaptureService, ScreenPermissionDenied
from kaelo.screen.mac import permission_host
from screen_fakes import OBS, FakeShield, FakeWindows


@pytest.mark.parametrize(
    ("system", "version", "status"),
    [
        ("Darwin", "13.6.1", Status.OK),
        ("Darwin", "14.4", Status.OK),
        ("Darwin", "12.7.4", Status.FAIL),
        ("Darwin", "", Status.FAIL),
        ("Windows", "11", Status.OK),
        ("Linux", "6.8", Status.FAIL),
    ],
)
def test_system_needs_windows_or_macos_13(system: str, version: str, status: Status) -> None:
    assert check_system(system, version, "arm64").status is status


@pytest.mark.parametrize(
    ("version", "bits", "status"),
    [((3, 14, 7), 64, Status.OK), ((3, 13, 9), 64, Status.FAIL), ((3, 14, 7), 32, Status.FAIL)],
)
def test_python_must_be_314_64_bit(version: tuple[int, ...], bits: int, status: Status) -> None:
    assert check_python(version, bits).status is status


def test_outside_the_venv_tells_how_to_activate_on_each_system() -> None:
    assert "source .venv/bin/activate" in check_venv(False, "Darwin").fix
    assert "Activate.ps1" in check_venv(False, "Windows").fix
    assert check_venv(True, "Darwin").status is Status.OK


REQUIREMENTS = """\
# komentar
-r base.txt
google-genai==3.3.0
PySide6-Essentials==6.12.0; sys_platform != "darwin"
PySide6-Essentials==6.11.3; sys_platform == "darwin"
pyobjc-core==12.2.2; sys_platform == "darwin"
"""


def test_requirements_follow_the_platform_marker() -> None:
    assert parse_requirements(REQUIREMENTS, "darwin") == [
        ("google-genai", "3.3.0"),
        ("PySide6-Essentials", "6.11.3"),
        ("pyobjc-core", "12.2.2"),
    ]
    assert parse_requirements(REQUIREMENTS, "win32") == [
        ("google-genai", "3.3.0"),
        ("PySide6-Essentials", "6.12.0"),
    ]


def test_real_requirements_give_one_pin_per_package() -> None:
    for platform_name in ("win32", "darwin"):
        pins = parse_requirements(doctor.REQUIREMENTS.read_text(encoding="utf-8"), platform_name)
        names = [name.lower() for name, _ in pins]
        assert len(names) == len(set(names)), platform_name


def test_packages_missing_or_different() -> None:
    pins = [("a", "1.0"), ("b", "2.0")]

    assert check_packages(pins, {"a": "1.0", "b": "2.0"}.get).status is Status.OK
    different = check_packages(pins, {"a": "1.0", "b": "2.1"}.get)
    assert different.status is Status.CHECK
    assert "b 2.1 (seharusnya 2.0)" in different.summary
    missing = check_packages(pins, {"a": "1.0"}.get)
    assert missing.status is Status.FAIL
    assert "b" in missing.summary
    assert "pip install -r requirements.txt" in missing.fix


def test_ai_check_never_shows_the_key() -> None:
    secret = "AIza-rahasia-sekali-123"
    ready = check_ai(Settings(Provider.GEMINI, secret, gemini_paid=True))
    empty = check_ai(Settings(Provider.GEMINI, "", problem="GEMINI_API_KEY di .env masih kosong."))

    assert ready.status is Status.OK
    assert empty.status is Status.CHECK
    assert check_ai(Settings()).summary == "Mode demo, tanpa Gemini"
    for check in (ready, empty):
        assert secret not in check.summary + check.fix
        assert "AIza" not in check.summary + check.fix


def test_missing_permission_names_the_app_to_switch_on() -> None:
    check = check_permission(False, "iTerm")

    assert check.status is Status.FAIL
    assert "Perekaman Layar, nyalakan iTerm" in check.fix
    assert "--request-permission" in check.fix
    assert check_permission(True, "Terminal").status is Status.OK


@pytest.mark.parametrize(
    ("environ", "host"),
    [
        ({"__CFBundleIdentifier": "com.apple.Terminal"}, "Terminal"),
        ({"__CFBundleIdentifier": "com.microsoft.VSCode"}, "VS Code"),
        ({"TERM_PROGRAM": "iTerm.app"}, "iTerm"),
        ({}, "Terminal"),
    ],
)
def test_permission_host_comes_from_the_terminal(environ: dict[str, str], host: str) -> None:
    assert permission_host(environ) == host


def test_window_check_counts_but_never_shows_titles() -> None:
    ok = check_windows(lambda: [OBS])

    assert ok.status is Status.OK
    assert OBS.title not in ok.summary
    assert check_windows(lambda: []).status is Status.CHECK

    def broken() -> list[object]:
        raise OSError("Quartz")

    assert check_windows(broken).status is Status.FAIL


def test_idle_check_falls_back_to_the_button() -> None:
    assert check_idle(lambda: 3.2).status is Status.OK

    def broken() -> float:
        raise OSError("CGEventSource")

    failed = check_idle(broken)
    assert failed.status is Status.CHECK
    assert "Sudah kuklik" in failed.fix


def test_report_lists_fixes_only_for_problems_and_sets_the_exit_code() -> None:
    checks = [
        Check(Status.OK, "macOS 13.6.1", "tidak tampil"),
        Check(Status.FAIL, "Izin belum ada", "Nyalakan Terminal"),
    ]

    text = report(checks)

    assert "GAGAL  Izin belum ada" in text
    assert "Nyalakan Terminal" in text
    assert "tidak tampil" not in text
    assert "1 gagal, 0 perlu dicek" in text
    assert exit_code(checks) == 1
    assert exit_code(checks[:1]) == 0


def test_blank_image_is_noticed(qapp: object) -> None:
    blank = QImage(40, 30, QImage.Format.Format_RGB32)
    blank.fill(QColor("#202020"))
    busy = blank.copy()
    busy.setPixelColor(0, 0, QColor("#FFFFFF"))

    assert doctor._looks_blank(blank)
    assert not doctor._looks_blank(busy)


def test_doctor_runs_here_without_showing_the_key(
    qapp: object, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("KAELO_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-rahasia-sekali-123")

    code = doctor.main([])

    output = capsys.readouterr().out
    assert code in (0, 1)
    assert output.startswith("Pemeriksaan Kaelo")
    assert "Gemini siap" in output
    assert "rahasia" not in output


# Capture tanpa izin (macOS)


class DeniedGrabber:
    def grab(self, rect: QRect, window: int = 0) -> QImage:
        raise ScreenPermissionDenied("izin Screen Recording belum diberikan")


def test_missing_screen_permission_has_its_own_failure(qapp: object) -> None:
    service = CaptureService(FakeWindows(), DeniedGrabber(), FakeShield())

    assert service.capture(OBS, ()) is CaptureFailure.NO_PERMISSION


def test_permission_message_tells_where_to_switch_it_on(qapp: object) -> None:
    from kaelo.ui.window_coordinator import CAPTURE_PROBLEMS

    message = CAPTURE_PROBLEMS[CaptureFailure.NO_PERMISSION]

    assert "Privasi & Keamanan > Perekaman Layar" in message
    assert "Terminal" in message
    assert set(CAPTURE_PROBLEMS) == set(CaptureFailure)


def test_mac_grabber_asks_for_permission_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from kaelo.screen import mac

    asked: list[bool] = []
    monkeypatch.setattr(mac, "screen_permission_granted", lambda: False)
    monkeypatch.setattr(mac, "request_screen_permission", lambda: asked.append(True))
    grabber = mac.MacWindowGrabber()

    for _ in range(3):
        with pytest.raises(ScreenPermissionDenied):
            grabber.grab(QRect(0, 0, 10, 10), 7)

    assert asked == [True]
