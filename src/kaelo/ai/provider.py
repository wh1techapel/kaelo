"""Antarmuka sumber langkah (PRD §8.1). Mock dan Gemini sama-sama memenuhi `AIProvider`."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from kaelo.ai.guidance import GuidanceResult, Target


class Feedback(StrEnum):
    """Kenapa langkah diminta. Dikirim ke AI supaya ia tahu apa yang baru terjadi."""

    START = "start"
    CLICKED = "clicked"  # pengguna bilang sudah klik
    RECHECK = "recheck"  # lihat lagi tanpa klaim sudah klik
    CHANGED = "changed"  # CP7: tampilan berubah setelah ada input, kemungkinan sudah klik
    NOT_DONE = "not_done"  # CP8: pengguna bilang tujuan belum tercapai
    NOT_FOUND = "not_found"  # CP8: pengguna tidak menemukan elemen yang ditunjuk
    BACK = "back"  # hanya mock: kembali ke langkah sebelumnya


@dataclass(frozen=True)
class GuidanceRequest:
    """Hanya yang dibutuhkan AI. Judul jendela tidak dikirim karena bisa berisi data pribadi."""

    goal: str
    app_name: str
    step_number: int
    feedback: Feedback
    previous_instructions: tuple[str, ...] = ()
    last_expected: str = ""
    image: bytes = b""
    image_size: tuple[int, int] = (0, 0)
    image_mime: str = "image/jpeg"


@dataclass(frozen=True)
class QuestionRequest:
    """Tanya Kaelo: pertanyaan pengguna tentang layar, bersama langkah yang sedang dipandu."""

    question: str
    goal: str
    app_name: str
    instruction: str = ""
    recent: tuple[tuple[str, str], ...] = ()  # (pertanyaan, jawaban) sebelumnya, paling 2
    image: bytes = b""
    image_size: tuple[int, int] = (0, 0)
    image_mime: str = "image/jpeg"


@dataclass(frozen=True)
class Answer:
    text: str
    target: Target | None = None  # bila pertanyaannya soal letak: yang ditunjuk


class ErrorKind(StrEnum):
    NO_KEY = "no_key"
    BAD_KEY = "bad_key"
    QUOTA = "quota"
    MODEL = "model"
    NETWORK = "network"
    TIMEOUT = "timeout"
    SERVER = "server"
    BLOCKED = "blocked"
    INVALID = "invalid"
    CAPTURE = "capture"  # gambar jendela tidak bisa diambil
    LIMIT = "limit"  # batas permintaan per sesi tercapai


class AIError(Exception):
    """Kegagalan yang bisa dijelaskan ke pengguna. Pesan aslinya tidak ditampilkan."""

    def __init__(self, kind: ErrorKind, detail: str = "") -> None:
        super().__init__(kind.value)
        self.kind = kind
        self.detail = detail  # untuk pesan, misalnya alasan capture. Bukan isi respons API.


class AIProvider(Protocol):
    is_demo: bool
    needs_image: bool
    supports_back: bool
    label: str

    def analyze(self, request: GuidanceRequest) -> GuidanceResult: ...


class QuestionProvider(Protocol):
    """Provider yang bisa menjawab pertanyaan (Gemini). Mock tidak."""

    def answer(self, request: QuestionRequest) -> Answer: ...
