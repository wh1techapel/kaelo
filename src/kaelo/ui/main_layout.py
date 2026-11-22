"""Hitungan tata letak main window, tanpa widget.

Tata letaknya manual karena semua bagian mengikuti bola: wajah Kaelo harus selalu
punya ruang di antara sapaan dan composer, seperti gambar referensi.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import ceil

from PySide6.QtCore import QRect, QSize

from kaelo.ui.orb_painter import OrbShape
from kaelo.ui.theme import Space

DENSE_HEIGHT = 560
DENSE_WIDTH = 760
COMPOSER_MAX_WIDTH = 780
CHIPS_MAX_WIDTH = 900
ORB_WIDTH_RATIO = 0.578  # radius dibagi lebar, diukur dari gambar referensi
IDEAL_FACE = 120
LARGEST_FACE = 150
SMALLEST_FACE = 36
CONVERSATION_FACE = 64
CONVERSATION_FACE_DENSE = 44
# Jarak teks dari tepi bola, dalam radius. Lebih dekat dari ini halo terlalu terang.
TEXT_CLEARANCE = 0.023
MESSAGE_CLEARANCE = 0.036


class Scene(StrEnum):
    HOME = "home"
    CONVERSATION = "conversation"
    PAGE = "page"


@dataclass(frozen=True)
class Measures:
    """Tinggi tiap bagian pada lebar tertentu, ditanyakan ke widget aslinya."""

    title: Callable[[int], int]
    subtitle: Callable[[int], int]
    composer: Callable[[int], int]
    chips: Callable[[int], int]
    note: Callable[[int], int]
    privacy: Callable[[int], int]


@dataclass(frozen=True)
class Arrangement:
    header: QRect
    content: QRect
    composer: QRect
    chips: QRect | None
    note: QRect | None
    privacy: QRect
    orb: OrbShape
    show_subtitle: bool


def is_dense(size: QSize) -> bool:
    return size.height() < DENSE_HEIGHT or size.width() < DENSE_WIDTH


def arrange(scene: Scene, size: QSize, measure: Measures) -> Arrangement:
    if scene is Scene.HOME:
        return _home(size, measure)
    return _below_header(scene, size, measure)


def _composer_width(width: int) -> int:
    return min(COMPOSER_MAX_WIDTH, width - Space.XL, max(640, round(width * 0.7)))


def _centered(width: int, inner: int, y: float, height: int) -> QRect:
    return QRect(round((width - inner) / 2), round(y), inner, height)


def _header(size: QSize) -> QRect:
    return QRect(0, 0, size.width(), Space.XXL if is_dense(size) else Space.XXXL)


def _privacy(size: QSize, measure: Measures) -> QRect:
    height = measure.privacy(size.width())
    bottom = Space.XS if is_dense(size) else Space.S
    return QRect(0, size.height() - bottom - height, size.width(), height)


def _home(size: QSize, measure: Measures) -> Arrangement:
    width, dense = size.width(), is_dense(size)
    header, privacy = _header(size), _privacy(size, measure)

    text_width = width - Space.XXL
    composer_width = _composer_width(width)
    chips_width = min(CHIPS_MAX_WIDTH, text_width)
    title = measure.title(text_width)
    subtitle = measure.subtitle(text_width) + Space.XS
    composer = measure.composer(composer_width)
    chips = measure.chips(chips_width)
    note = measure.note(text_width)

    halo = ceil(width * ORB_WIDTH_RATIO * TEXT_CLEARANCE)
    above_orb = max(halo, Space.M if dense else Space.XXL)
    below_composer = Space.XS if dense else Space.L
    below_chips = Space.XS if dense else Space.M
    room = privacy.y() - header.height() - Space.XS
    fixed = title + above_orb + composer

    # Kalau sempit, korbankan berurutan: subtitle, lalu chip. Wajah dan composer terakhir.
    show_subtitle, show_actions = True, True
    actions = below_composer + chips + below_chips + note
    free = room - fixed - subtitle - actions
    if free < SMALLEST_FACE:
        show_subtitle = False
        free += subtitle
    if free < 0:
        show_actions = False
        free += actions

    if free <= IDEAL_FACE:
        face = float(max(0, free))
    else:
        face = min(LARGEST_FACE, IDEAL_FACE + (free - IDEAL_FACE) * 0.3)

    y = header.height() + max(0.0, free - face) * 0.4
    hero_height = title + (subtitle if show_subtitle else 0)
    content = QRect(Space.L, round(y), text_width, hero_height)
    orb_top = y + hero_height + above_orb
    composer_rect = _centered(width, composer_width, orb_top + face, composer)
    chips_rect = note_rect = None
    if show_actions:
        y = composer_rect.y() + composer + below_composer
        chips_rect = _centered(width, chips_width, y, chips)
        note_rect = _centered(width, text_width, y + chips + below_chips, note)

    # Composer punya margin pendar, jadi wajah dihitung sampai badan kacanya.
    visible_face = face + Space.S
    radius = max(width * ORB_WIDTH_RATIO, (size.height() - orb_top) * 1.05)
    return Arrangement(
        header=header,
        content=content,
        composer=composer_rect,
        chips=chips_rect,
        note=note_rect,
        privacy=privacy,
        orb=OrbShape(width / 2, orb_top, radius, visible_face),
        show_subtitle=show_subtitle,
    )


def _below_header(scene: Scene, size: QSize, measure: Measures) -> Arrangement:
    width, dense = size.width(), is_dense(size)
    header, privacy = _header(size), _privacy(size, measure)
    composer_width = _composer_width(width)
    height = measure.composer(composer_width)
    composer = _centered(width, composer_width, privacy.y() - height, height)

    if scene is Scene.CONVERSATION:
        face = CONVERSATION_FACE_DENSE if dense else CONVERSATION_FACE
        top = composer.y() - face
        radius = max(width * 0.85, size.height())
        content_bottom = top - ceil(radius * MESSAGE_CLEARANCE)
        orb = OrbShape(width / 2, top, radius, face + Space.S)
    else:
        # Halaman lain: Kaelo tenggelam di bawah jendela, tersisa pendar tipis.
        radius = max(width * 0.85, size.height())
        content_bottom = privacy.y()
        orb = OrbShape(width / 2, size.height() + radius * 0.04, radius, 0)

    content_height = max(0, content_bottom - header.height())
    return Arrangement(
        header=header,
        content=QRect(0, header.height(), width, content_height),
        composer=composer,
        chips=None,
        note=None,
        privacy=privacy,
        orb=orb,
        show_subtitle=True,
    )
