"""Pengganti Win32 dan MSS untuk test. Tidak ada jendela lain yang dibaca dan layar tidak diambil."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage

from kaelo.screen.capture import CaptureService
from kaelo.screen.windows import Problem, TargetWindow, WindowState

OBS = TargetWindow(handle=101, process_id=7, title="OBS 32.1.2 - Profil: Untitled - Adegan: Untitled")
OBS_RECT = QRect(60, 60, 1080, 1050)


@dataclass
class FakeWindows:
    targets: list[TargetWindow] = field(default_factory=lambda: [OBS])
    problem: Problem | None = None
    rect: QRect = field(default_factory=lambda: QRect(OBS_RECT))
    scale: float = 1.5
    inspected: list[TargetWindow] = field(default_factory=list)
    foreground: int = 0  # proses di depan. 0: tidak diketahui, dianggap bukan target
    activated: list[TargetWindow] = field(default_factory=list)
    idle: int = 10**9  # milidetik sejak input terakhir. Besar: pengguna diam
    rects: dict[int, QRect] = field(default_factory=dict)

    def idle_ms(self) -> int:
        return self.idle

    titles: dict[int, str] = field(default_factory=dict)

    def window_title(self, target: TargetWindow) -> str:
        return self.titles.get(target.handle, target.title)

    def window_rect(self, handle: int) -> QRect:
        return QRect(self.rects.get(handle, QRect()))

    def foreground_process_id(self) -> int:
        return self.foreground

    def activate(self, target: TargetWindow) -> bool:
        self.activated.append(target)
        self.foreground = target.process_id
        return True

    def find_targets(self) -> list[TargetWindow]:
        return list(self.targets)

    def inspect(self, target: TargetWindow) -> WindowState:
        self.inspected.append(target)
        if self.problem is not None:
            return WindowState(self.problem)
        return WindowState(None, self.rect, QPoint(0, 0), self.scale)


@dataclass
class FakeGrabber:
    color: str = "#123456"
    grabbed: list[QRect] = field(default_factory=list)
    windows: list[int] = field(default_factory=list)  # jendela yang diminta (grabber Mac)
    fail: bool = False
    # Urutan panggilan shield dan grab, untuk membuktikan Kaelo dikecualikan saat grab.
    log: list[str] | None = None

    def grab(self, rect: QRect, window: int = 0) -> QImage:
        if self.log is not None:
            self.log.append("grab")
        if self.fail:
            raise OSError("gdi32.GetDIBits() failed")
        self.grabbed.append(QRect(rect))
        self.windows.append(window)
        image = QImage(rect.size(), QImage.Format.Format_RGB32)
        image.fill(QColor(self.color))
        return image


@dataclass
class FakeShield:
    works: bool = True
    excluded: list[list[int]] = field(default_factory=list)
    restored: list[list[int]] = field(default_factory=list)
    log: list[str] | None = None

    def exclude(self, handles: Sequence[int]) -> bool:
        if self.log is not None:
            self.log.append("exclude")
        self.excluded.append(list(handles))
        return self.works

    def restore(self, handles: Sequence[int]) -> None:
        if self.log is not None:
            self.log.append("restore")
        self.restored.append(list(handles))


@dataclass
class FakeScreen:
    windows: FakeWindows = field(default_factory=FakeWindows)
    grabber: FakeGrabber = field(default_factory=FakeGrabber)
    shield: FakeShield = field(default_factory=FakeShield)

    def service(self) -> CaptureService:
        return CaptureService(self.windows, self.grabber, self.shield)
