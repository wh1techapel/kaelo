"""Menunggu kondisi, bukan waktu tetap. PySide6 tidak punya QTest.qWaitFor."""

import time
from collections.abc import Callable

from PySide6.QtTest import QTest


def wait_until(condition: Callable[[], bool], timeout_ms: int = 3000) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000
    while not condition():
        if time.monotonic() > deadline:
            return False
        QTest.qWait(10)
    return True
