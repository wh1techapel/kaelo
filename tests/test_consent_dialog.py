"""Test dialog izin sesi demo (FR-03)."""

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QStyle, QStyleOptionButton, QWidget

from screen_fakes import OBS, FakeWindows

from kaelo.ui.consent_dialog import NO_GOAL, NO_TARGET, TARGET_MISSING, ConsentDialog, dialog_geometry
from kaelo.ui.theme import EMBER, apply_theme, install_theme


@pytest.fixture(params=[EMBER, None], ids=["ember", "high_contrast"])
def dialog(qapp: QApplication, request: pytest.FixtureRequest) -> Iterator[ConsentDialog]:
    original = qapp.font()
    install_theme(qapp)
    apply_theme(qapp, request.param)
    owner = QWidget()
    owner.resize(700, 600)
    owner.show()
    consent = ConsentDialog(owner, FakeWindows().find_targets)
    consent.ask()
    settle(qapp)
    yield consent
    consent.hide()
    owner.close()
    owner.deleteLater()
    qapp.setFont(original)


def settle(qapp: QApplication) -> None:
    for _ in range(6):
        qapp.processEvents()


def outcomes(dialog: ConsentDialog) -> list[str]:
    results: list[str] = []
    dialog.accepted.connect(lambda: results.append("accepted"))
    dialog.rejected.connect(lambda: results.append("rejected"))
    return results


def all_text(dialog: ConsentDialog) -> str:
    return " ".join(label.text() for label in dialog.findChildren(QLabel))


def test_dialog_is_window_modal_without_a_nested_loop(dialog: ConsentDialog) -> None:
    assert dialog.isVisible()
    assert dialog.windowModality() == Qt.WindowModality.WindowModal


def test_dialog_is_honest_about_the_demo(dialog: ConsentDialog) -> None:
    text = all_text(dialog)

    assert "demo" in text.lower()
    assert "hanya diambil saat kamu menekan" in text
    assert "tidak disimpan dan tidak dikirim" in text
    assert "bukan posisi tombol" in text
    # PRD §6.1: pengguna diberi tahu apa yang terjadi saat AI sungguhan dipakai.
    assert "izin akan diminta lagi" in text


def test_screen_reader_hears_the_terms_on_open(dialog: ConsentDialog) -> None:
    assert "tidak dikirim" in dialog.accessibleDescription()
    assert "bukan posisi tombol" in dialog.accessibleDescription()


def test_open_windows_are_offered(dialog: ConsentDialog) -> None:
    options = [dialog.target_select.itemText(i) for i in range(dialog.target_select.count())]

    assert options == [OBS.title]
    assert dialog.target_select.isEnabled()
    assert "hanya dibaca di komputer ini" in all_text(dialog)


def test_sensitive_windows_are_warned_about(dialog: ConsentDialog) -> None:
    text = all_text(dialog)

    assert "aplikasi bank" in text
    assert "tidak pernah meminta password atau kode OTP" in text


def test_goal_comes_from_the_user(qapp: QApplication, dialog: ConsentDialog) -> None:
    assert dialog.goal.text() == NO_GOAL

    dialog.ask("Ganti wallpaper di Settings")
    settle(qapp)

    assert dialog.goal.text() == "Ganti wallpaper di Settings"


@pytest.fixture
def make_dialog(qapp: QApplication) -> Iterator[Callable[[FakeWindows], ConsentDialog]]:
    owners: list[QWidget] = []

    def make(windows: FakeWindows) -> ConsentDialog:
        owner = QWidget()
        owner.resize(700, 600)
        owner.show()
        owners.append(owner)
        consent = ConsentDialog(owner, windows.find_targets)
        consent.ask()
        settle(qapp)
        return consent

    yield make
    # Dihapus lewat Qt. Kalau diserahkan ke garbage collector, widget setengah terhapus
    # membuat setFont berikutnya crash (access violation).
    for owner in owners:
        owner.close()
        owner.deleteLater()
    settle(qapp)


def test_without_obs_the_dialog_says_so_and_refuses_to_start(
    qapp: QApplication, make_dialog: Callable[[FakeWindows], ConsentDialog]
) -> None:
    windows = FakeWindows(targets=[])
    dialog = make_dialog(windows)
    results = outcomes(dialog)
    dialog.agree.setChecked(True)

    dialog.start_button.click()
    settle(qapp)

    assert dialog.target_select.currentText() == NO_TARGET
    assert not dialog.target_select.isEnabled()
    assert dialog.selected_target() is None
    assert dialog.target_error.isVisible()
    assert dialog.target_error.text() == TARGET_MISSING
    assert results == []
    assert qapp.focusWidget() is dialog.reload_button


def test_reload_finds_obs_after_it_is_opened(
    qapp: QApplication, make_dialog: Callable[[FakeWindows], ConsentDialog]
) -> None:
    windows = FakeWindows(targets=[])
    dialog = make_dialog(windows)
    dialog.start_button.click()
    windows.targets = [OBS]

    dialog.reload_button.click()
    settle(qapp)

    assert dialog.selected_target() == OBS
    assert not dialog.target_error.isVisible()


def test_every_open_reads_the_window_list_again(
    qapp: QApplication, make_dialog: Callable[[FakeWindows], ConsentDialog]
) -> None:
    windows = FakeWindows()
    dialog = make_dialog(windows)
    dialog.reject()
    second = OBS.__class__(handle=202, process_id=8, title="OBS 32.1.2 - Kedua")
    windows.targets = [OBS, second]

    dialog.ask()
    settle(qapp)
    dialog.target_select.setCurrentIndex(1)

    assert dialog.selected_target() == second


def test_long_window_title_does_not_widen_the_dialog(
    qapp: QApplication, make_dialog: Callable[[FakeWindows], ConsentDialog]
) -> None:
    long_title = OBS.__class__(handle=303, process_id=9, title="OBS " + "Profil panjang " * 30)
    dialog = make_dialog(FakeWindows(targets=[long_title]))

    assert dialog.width() <= 440
    assert dialog.target_select.width() < dialog.width()


def test_consent_starts_unchecked_and_focused(qapp: QApplication, dialog: ConsentDialog) -> None:
    assert not dialog.agree.isChecked()
    assert qapp.focusWidget() is dialog.agree


def test_start_without_consent_is_refused_with_an_error(
    qapp: QApplication, dialog: ConsentDialog
) -> None:
    results = outcomes(dialog)
    # Tidak dinonaktifkan, supaya alasannya bisa ditampilkan (DESIGN.md).
    assert dialog.start_button.isEnabled()

    dialog.start_button.click()
    settle(qapp)

    assert results == []
    assert dialog.isVisible()
    assert dialog.error.isVisible()
    assert "centang" in dialog.error.text().lower()
    assert dialog.error.text() in dialog.agree.accessibleDescription()
    assert qapp.focusWidget() is dialog.agree


def test_enter_cannot_skip_consent(qapp: QApplication, dialog: ConsentDialog) -> None:
    results = outcomes(dialog)

    QTest.keyClick(dialog.agree, Qt.Key.Key_Return)
    settle(qapp)

    assert results == []
    assert dialog.error.isVisible()


def test_checking_clears_the_error(qapp: QApplication, dialog: ConsentDialog) -> None:
    dialog.start_button.click()

    dialog.agree.setChecked(True)
    settle(qapp)

    assert not dialog.error.isVisible()
    assert "centang" not in dialog.agree.accessibleDescription().lower()


def test_keyboard_can_agree_and_start(qapp: QApplication, dialog: ConsentDialog) -> None:
    results = outcomes(dialog)

    QTest.keyClick(dialog.agree, Qt.Key.Key_Space)
    QTest.keyClick(dialog.agree, Qt.Key.Key_Return)

    assert results == ["accepted"]
    assert dialog.selected_target() == OBS


def test_empty_checkbox_is_visible(qapp: QApplication, dialog: ConsentDialog) -> None:
    # Ditemukan di QA visual: kotak centang hilang di High Contrast, izin tidak terlihat.
    box = dialog.agree
    dialog.start_button.setFocus()  # tanpa warna fokus
    dialog.body.ensureWidgetVisible(box)
    settle(qapp)
    option = QStyleOptionButton()
    option.initFrom(box)
    square = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, box)
    image = box.grab().toImage()
    ratio = image.devicePixelRatio()
    background = box.palette().window().color().lightness()

    contrast = max(
        abs(image.pixelColor(int(x * ratio), int(y * ratio)).lightness() - background)
        for x in range(max(0, square.left()), square.right() + 1)
        for y in range(max(0, square.top()), square.bottom() + 1)
    )

    assert contrast > 60


def test_focus_is_never_hidden_on_a_short_screen(
    qapp: QApplication, dialog: ConsentDialog, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog.reject()  # bukan hide(), yang tidak mengembalikan aktivasi ke pemiliknya
    monkeypatch.setattr(dialog, "_available_area", lambda: QRect(0, 0, 683, 336))

    dialog.ask()
    settle(qapp)

    assert dialog.body.verticalScrollBar().value() == 0  # penjelasan dibaca dulu
    assert qapp.focusWidget() is dialog.body


def test_error_is_scrolled_fully_into_view(qapp: QApplication, dialog: ConsentDialog) -> None:
    dialog.setMinimumSize(1, 1)
    dialog.resize(440, 272)
    settle(qapp)

    dialog.start_button.click()
    QTest.qWait(5)
    settle(qapp)

    viewport = dialog.body.viewport()
    top = dialog.error.mapTo(dialog, QPoint()).y() - viewport.mapTo(dialog, QPoint()).y()
    assert 0 <= top <= viewport.height() - dialog.error.height()


@pytest.mark.parametrize("way", ["cancel", "escape", "close"])
def test_every_way_of_refusing_is_a_rejection(dialog: ConsentDialog, way: str) -> None:
    results = outcomes(dialog)
    dialog.agree.setChecked(True)

    if way == "cancel":
        dialog.cancel_button.click()
    elif way == "escape":
        QTest.keyClick(dialog.agree, Qt.Key.Key_Escape)
    else:
        dialog.close()

    assert results == ["rejected"]
    assert not dialog.isVisible()


def test_consent_never_carries_over(qapp: QApplication, dialog: ConsentDialog) -> None:
    dialog.agree.setChecked(True)
    dialog.start_button.click()

    dialog.ask()
    settle(qapp)

    assert not dialog.agree.isChecked()
    assert not dialog.error.isVisible()


def test_reopening_after_an_error_is_clean(qapp: QApplication, dialog: ConsentDialog) -> None:
    dialog.start_button.click()
    dialog.reject()

    dialog.ask()
    settle(qapp)

    assert not dialog.error.isVisible()


@pytest.mark.parametrize(
    "area",
    [
        QRect(0, 0, 1707, 960),
        QRect(0, 0, 911, 464),
        QRect(0, 0, 683, 336),
        QRect(0, 0, 420, 260),
        QRect(-1920, 0, 1920, 1032),
    ],
)
def test_dialog_stays_on_screen(area: QRect) -> None:
    frame = QSize(2, 32)
    owner = QRect(area.x() + area.width() - 300, area.y(), 280, 200)  # sengaja di tepi

    position, client = dialog_geometry(area, owner, QSize(440, 520), frame)

    assert area.contains(QRect(position, client + frame))


@pytest.mark.parametrize("size", [(440, 560), (440, 270), (386, 196)])
def test_buttons_stay_visible_when_short(
    qapp: QApplication, dialog: ConsentDialog, size: tuple[int, int]
) -> None:
    dialog.setMinimumSize(1, 1)
    dialog.resize(*size)
    settle(qapp)

    for button in (dialog.cancel_button, dialog.start_button):
        box = QRect(button.mapTo(dialog, QPoint()), button.size())
        assert dialog.rect().contains(box)
        assert button.width() >= button.fontMetrics().horizontalAdvance(button.text())
    assert dialog.body.horizontalScrollBar().maximum() == 0


def test_opens_tall_enough_to_need_no_scrolling(qapp: QApplication, dialog: ConsentDialog) -> None:
    area = dialog.screen().availableGeometry()
    if area.height() < 640:
        pytest.skip("layar uji terlalu pendek")

    assert dialog.body.verticalScrollBar().maximum() == 0
