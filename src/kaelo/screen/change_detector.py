"""Deteksi perubahan lokal (CP7, PRD §9.2): apakah tampilan aplikasi berubah karena pengguna?

Semua di memori dan di komputer ini. Gambar diperkecil ke lebar 320 px, dibandingkan per sel
(grid 32 x 18), lalu dibuang. Tidak ada yang dikirim atau disimpan.

Aturan:
- Sel berubah bila cukup banyak pikselnya berubah kuat (teks atau ikon muncul), atau hampir
  seluruh sel berubah sedang (panel atau menu gelap terbuka). Warna hover yang tipis dan
  anti-aliasing tidak dihitung.
- Sel yang terus berubah dianggap hidup dan diabaikan sampai langkah berikutnya: berubah di
  antara sampel (progres lagu, jam), atau berkedip di antara dua gambar 200 ms dalam satu
  sampel (video, animasi). Pasangan gambar ini menangkap animasi yang periodenya kebetulan
  pas dengan jeda sampel.
- Sel yang tertutup jendela Kaelo diabaikan.
- Area fokus: kotak target langkah (diperbesar sedikit) dibandingkan dengan resolusi lebih
  tinggi, karena perubahan ikon kecil seperti play menjadi pause terlalu halus untuk grid.
- Perubahan baru dianggap terjadi bila berbeda dari gambar awal langkah, sudah stabil
  (sama dengan sampel sebelumnya), dan mulai tampak sesaat setelah input pengguna. Perubahan
  yang muncul tanpa input (animasi yang kebetulan terambil di fase lain, notifikasi, lingkaran
  Kaelo yang baru tergambar) menjadi gambar awal yang baru.
- Perubahan harus bertahan sama selama dua perbandingan berturut-turut.
- Satu langkah hanya memberi satu kejadian. Sesudahnya detektor diam sampai diatur ulang.
"""

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter

SAMPLE_WIDTH = 320
GRID_COLUMNS = 32
GRID_ROWS = 18
# Beda kecerahan 0..255. Kuat: teks dan ikon. Sedang: permukaan menu atau panel gelap.
# Hover di aplikasi gelap biasanya di bawah sedang (Spotify: sekitar 8 sampai 20).
STRONG_DELTA = 48
MEDIUM_DELTA = 24
# Sel berubah bila piksel kuatnya lebih dari 4%, atau piksel sedangnya lebih dari separuh.
CELL_FRACTION = 0.04
SURFACE_FRACTION = 0.5
MIN_CHANGED_CELLS = 1
# Sel hidup: berubah di antara sampel berurutan sedikitnya 2 kali dari 3 pasangan terakhir.
LIVELY_WINDOW = 3
LIVELY_HITS = 2
STABLE_SAMPLES = 2
# Area fokus tidak diperbesar dan paling banyak sekitar 18 ribu piksel. Kotak lebar seperti
# baris centang tetap cukup tinggi untuk terbaca, ikon kecil tetap di resolusi aslinya.
FOCUS_PIXELS = 18_432
FOCUS_GROW = 0.3  # kotak target diperbesar 30% tiap sisi, supaya ikon yang bergeser ikut
# Centang kotak di baris berlabel hanya sekitar 1,2% area (uji qa_change.py). Kursor teks
# yang berkedip sekitar 0,25%, dan hover tipis tidak melewati beda sedang sama sekali.
FOCUS_FRACTION = 0.008
FOCUS = -1  # nomor "sel" untuk area fokus

# Per piksel beda: 0 diabaikan, 1 sedang, 2 kuat.
_LEVELS = bytes(2 if v > STRONG_DELTA else 1 if v > MEDIUM_DELTA else 0 for v in range(256))


class Verdict(StrEnum):
    BASELINE = "baseline"  # gambar awal langkah baru diambil
    QUIET = "quiet"  # tidak ada perubahan yang berarti
    SETTLING = "settling"  # berubah, tapi belum stabil atau belum ada input
    CHANGED = "changed"  # berubah, stabil, dan ada input: minta langkah berikutnya
    DONE = "done"  # sudah memberi kejadian untuk langkah ini


@dataclass(frozen=True)
class Frame:
    """Gambar kecil RGB32 dan sel yang tertutup jendela Kaelo."""

    image: QImage
    masked: frozenset[int] = frozenset()
    focus: QImage | None = None

    @property
    def size(self) -> tuple[int, int]:
        return self.image.width(), self.image.height()


def make_frame(
    image: QImage, masks: list[QRect] | None = None, focus: QRect | None = None
) -> Frame:
    """Perkecil gambar jendela. `masks` dan `focus` dalam koordinat gambar asli."""
    width = SAMPLE_WIDTH
    height = max(GRID_ROWS, round(image.height() * width / max(1, image.width())))
    small = image.scaled(
        width,
        height,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    ).convertToFormat(QImage.Format.Format_RGB32)
    masked: set[int] = set()
    if masks:
        scale_x = width / max(1, image.width())
        scale_y = height / max(1, image.height())
        for rect in masks:
            box = QRectF(rect.x() * scale_x, rect.y() * scale_y,
                         rect.width() * scale_x, rect.height() * scale_y)
            masked |= cells_in(box, width, height)
    return Frame(small, frozenset(masked), _focus_image(image, focus))


def _focus_image(image: QImage, focus: QRect | None) -> QImage | None:
    if focus is None or focus.isEmpty():
        return None
    grow_x, grow_y = round(focus.width() * FOCUS_GROW), round(focus.height() * FOCUS_GROW)
    area = focus.adjusted(-grow_x, -grow_y, grow_x, grow_y).intersected(image.rect())
    if area.width() < 4 or area.height() < 4:
        return None
    scale = min(1.0, (FOCUS_PIXELS / (area.width() * area.height())) ** 0.5)
    width, height = max(4, round(area.width() * scale)), max(4, round(area.height() * scale))
    return (
        image.copy(area)
        .scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
        .convertToFormat(QImage.Format.Format_RGB32)
    )


def _levels(first: QImage, second: QImage) -> tuple[bytes, int]:
    """Tingkat beda per piksel (lihat `_LEVELS`), dan lebar baris dalam byte."""
    difference = first.copy()
    painter = QPainter(difference)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Difference)
    painter.drawImage(0, 0, second)
    painter.end()
    gray = difference.convertToFormat(QImage.Format.Format_Grayscale8)
    stride = gray.bytesPerLine()
    return bytes(gray.constBits())[: stride * gray.height()].translate(_LEVELS), stride


def _changed(data: bytes, stride: int, left: int, right: int, top: int, bottom: int,
             strong_fraction: float) -> bool:
    area = (right - left) * (bottom - top)
    if area <= 0:
        return False
    strong = medium = 0
    for y in range(top, bottom):
        row = data[y * stride + left : y * stride + right]
        high = row.count(2)
        strong += high
        medium += high + row.count(1)
    return strong / area > strong_fraction or medium / area > SURFACE_FRACTION


def focus_changed(first: Frame, second: Frame) -> bool:
    a, b = first.focus, second.focus
    if a is None or b is None or a.size() != b.size():
        return False
    data, stride = _levels(a, b)
    return _changed(data, stride, 0, a.width(), 0, a.height(), FOCUS_FRACTION)


def cells_in(box: QRectF, width: int, height: int) -> set[int]:
    """Sel grid yang tersentuh kotak, dalam koordinat gambar kecil."""
    cell_w, cell_h = width / GRID_COLUMNS, height / GRID_ROWS
    left = max(0, int(box.left() // cell_w))
    right = min(GRID_COLUMNS - 1, int((box.right() - 0.001) // cell_w))
    top = max(0, int(box.top() // cell_h))
    bottom = min(GRID_ROWS - 1, int((box.bottom() - 0.001) // cell_h))
    if box.isEmpty() or right < left or bottom < top:
        return set()
    return {
        row * GRID_COLUMNS + col
        for row in range(top, bottom + 1)
        for col in range(left, right + 1)
    }


def changed_cells(first: Frame, second: Frame) -> set[int]:
    """Sel yang berubah (lihat aturan di atas). Gambar harus sama ukuran."""
    width, height = first.size
    data, stride = _levels(first.image, second.image)

    columns = [round(col * width / GRID_COLUMNS) for col in range(GRID_COLUMNS + 1)]
    rows = [round(row * height / GRID_ROWS) for row in range(GRID_ROWS + 1)]
    changed: set[int] = set()
    for row in range(GRID_ROWS):
        top, bottom = rows[row], rows[row + 1]
        for col in range(GRID_COLUMNS):
            left, right = columns[col], columns[col + 1]
            if _changed(data, stride, left, right, top, bottom, CELL_FRACTION):
                changed.add(row * GRID_COLUMNS + col)
    if focus_changed(first, second):
        changed.add(FOCUS)
    return changed


@dataclass
class ChangeDetector:
    baseline: Frame | None = None
    previous: Frame | None = None
    fired: bool = False
    history: deque = field(default_factory=lambda: deque(maxlen=LIVELY_WINDOW))
    lively: set[int] = field(default_factory=set)
    last_change: frozenset[int] = frozenset()  # untuk diagnosis alat uji, bukan gambar
    stable_for: int = 0

    def reset(self) -> None:
        self.baseline = self.previous = None
        self.fired = False
        self.history.clear()
        self.lively.clear()
        self.last_change = frozenset()
        self.stable_for = 0

    def feed(
        self, frame: Frame, recent_input: bool, flicker: set[int] | frozenset[int] = frozenset()
    ) -> Verdict:
        """`recent_input`: ada input beberapa detik terakhir. `flicker`: sel yang berubah di
        antara dua gambar sampel ini (lihat ChangeWatcher)."""
        if self.fired:
            return Verdict.DONE
        if self.baseline is None or self.baseline.size != frame.size:
            # Sampel pertama, atau jendela diubah ukurannya: mulai lagi dari gambar ini.
            self.reset()
            self.baseline = self.previous = frame
            self.history.append(set(flicker))
            return Verdict.BASELINE

        ignored = self.baseline.masked | frame.masked | self.previous.masked
        moving = changed_cells(self.previous, frame) - ignored
        self.history.append(moving | (set(flicker) - ignored))
        hits: dict[int, int] = {}
        for cells in self.history:
            for cell in cells:
                hits[cell] = hits.get(cell, 0) + 1
        self.lively |= {cell for cell, count in hits.items() if count >= LIVELY_HITS}
        self.previous = frame

        from_start = changed_cells(self.baseline, frame) - ignored - self.lively
        new = from_start - self.last_change
        if new and not recent_input:
            # Muncul tanpa input (lingkaran Kaelo yang baru tergambar, notifikasi, animasi):
            # bukan hasil klik. Tampilan ini menjadi gambar awal yang baru. Animasi yang terus
            # berubah tetap tertangkap sebagai sel hidup lewat riwayat di atas.
            self.baseline = frame
            self.last_change = frozenset()
            self.stable_for = 0
            return Verdict.QUIET
        self.last_change = frozenset(from_start)
        if len(from_start) < MIN_CHANGED_CELLS:
            self.stable_for = 0
            return Verdict.QUIET
        still = not (moving - self.lively) and not (set(flicker) - ignored - self.lively)
        self.stable_for = self.stable_for + 1 if still else 0
        if self.stable_for >= STABLE_SAMPLES:
            self.fired = True
            return Verdict.CHANGED
        return Verdict.SETTLING
