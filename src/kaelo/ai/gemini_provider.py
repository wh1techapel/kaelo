"""Gemini Vision (CP5): satu gambar jendela masuk, satu langkah terstruktur keluar.

- Gemini menunjuk dengan `box_2d` = [atas, kiri, bawah, kanan], 0..1000, format bawaannya.
  Di sini diubah ke format Kaelo [kiri, atas, kanan, bawah] (PRD §8.2).
- Jawaban yang tidak lolos pemeriksaan ditolak. Kotak yang tidak masuk akal dibuang dan
  langkahnya menjadi `uncertain`, supaya overlay tidak pernah menyorot tempat yang salah.
- Tanpa coba ulang otomatis (PRD §9.3). Key, gambar, dan tujuan tidak pernah di-log.
"""

import logging
import time
from collections.abc import Callable
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage

from kaelo.ai.guidance import MAX_INSTRUCTION, GuidanceResult, Status, Target
from kaelo.ai.prompts import (
    QUESTION_INSTRUCTION,
    SYSTEM_INSTRUCTION,
    build_context,
    build_question_context,
)
from kaelo.ai.provider import AIError, Answer, ErrorKind, GuidanceRequest, QuestionRequest

logger = logging.getLogger("kaelo")

MAX_IMAGE_SIDE = 1600  # cukup untuk membaca label menu, tanpa mengirim gambar 2K/4K
JPEG_QUALITY = 85
# Termasuk token berpikir. Terlalu kecil membuat jawaban terpotong dan ditolak skema.
MAX_OUTPUT_TOKENS = 4096
TEMPERATURE = 0.2
THINKING_LEVELS = ("minimal", "low", "medium", "high")
# Uji R.1: sekitar 3 dari 10 permintaan ditolak server sibuk (503) lalu berhasil saat diulang.
# Hanya error server yang diulang, sekali, supaya biaya dan waktu tunggu tetap terbatas.
SERVER_RETRY_DELAY_S = 1.5

Coordinate = Annotated[int, Field(ge=0, le=1000)]


class GeminiStep(BaseModel):
    """Skema jawaban yang diminta dari Gemini. Datar supaya tidak melewati batas skema."""

    model_config = ConfigDict(extra="ignore")

    status: Literal["guide", "wait", "verify", "complete", "blocked", "uncertain"]
    step_title: str
    instruction: str
    why: str = ""
    target_label: str = ""
    box_2d: list[Coordinate] = Field(default_factory=list, max_length=4)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    expected_observation: str = ""
    verification: str = ""


RESPONSE_SCHEMA = GeminiStep.model_json_schema()
MAX_ANSWER = 300


class GeminiAnswer(BaseModel):
    """Skema jawaban Tanya Kaelo."""

    model_config = ConfigDict(extra="ignore")

    answer: str
    target_label: str = ""
    box_2d: list[Coordinate] = Field(default_factory=list, max_length=4)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


ANSWER_SCHEMA = GeminiAnswer.model_json_schema()


def encode_for_ai(image: QImage) -> tuple[bytes, tuple[int, int]]:
    """Perkecil gambar jendela dan simpan sebagai JPEG di memori, tidak ke disk."""
    if image.width() > MAX_IMAGE_SIDE or image.height() > MAX_IMAGE_SIDE:
        image = image.scaled(
            MAX_IMAGE_SIDE,
            MAX_IMAGE_SIDE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "JPEG", JPEG_QUALITY)
    buffer.close()
    return bytes(data.data()), (image.width(), image.height())


def to_guidance(step: GeminiStep, number: int) -> GuidanceResult:
    """Jawaban Gemini menjadi kontrak Kaelo. Kotak yang buruk dibuang, bukan ditebak."""
    target = _target(step)
    status = Status(step.status)
    if status is Status.GUIDE and target is None:
        status = Status.UNCERTAIN
    if status is Status.COMPLETE and not step.verification.strip():
        status = Status.VERIFY  # selesai tanpa bukti yang terlihat bukan selesai
    try:
        return GuidanceResult(
            status=status,
            step_id=f"ai_{number}",
            step_title=_clip(step.step_title, 80) or "Langkah",
            instruction=_clip(step.instruction, MAX_INSTRUCTION) or "Lihat jendela pilihanmu.",
            why=_clip(step.why, 240),
            target=target,
            expected_observation=_clip(step.expected_observation, 240) or "-",
            verification=_clip(step.verification, 240),
            needs_user_confirmation=status is Status.VERIFY,
        )
    except ValidationError as error:
        raise AIError(ErrorKind.INVALID) from error


def to_answer(reply: GeminiAnswer) -> Answer:
    text = _clip(reply.answer, MAX_ANSWER)
    if not text:
        raise AIError(ErrorKind.INVALID)
    return Answer(text, _target(reply))


def _target(step: "GeminiStep | GeminiAnswer") -> Target | None:
    if len(step.box_2d) != 4:
        return None
    top, left, bottom, right = step.box_2d
    try:
        return Target(
            method="vision_bbox",
            label=_clip(step.target_label, 60) or "Tombol yang dimaksud",
            bbox=(left, top, right, bottom),
            confidence=step.confidence,
        )
    except ValidationError:
        return None


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0]
    return f"{cut}…"


class GeminiProvider:
    is_demo = False
    needs_image = True
    supports_back = False

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_s: int,
        client: object | None = None,
        *,
        paid: bool = False,
        thinking_level: str = "",
        ultra_image: bool = False,
    ):
        if not api_key and client is None:
            raise AIError(ErrorKind.NO_KEY)
        self.model = model
        self.paid = paid
        # Kosong: bawaan model. flash-lite bawaannya "minimal", terlalu dangkal untuk memilih
        # tombol yang benar di antara ikon yang mirip (R.1).
        self.thinking_level = thinking_level if thinking_level in THINKING_LEVELS else ""
        # Gambar 2240 token, bukan 1120: ikon kecil di bilah bawah lebih terbaca.
        self.ultra_image = ultra_image
        self.sleep = time.sleep  # diganti di test supaya tidak benar-benar menunggu
        # Dipanggil dari thread latar sebelum mengulang. Worker meneruskannya ke UI.
        self.on_retry: Callable[[], None] | None = None
        self.label = f"Gemini ({model})"
        if client is None:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=timeout_s * 1000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        self._client = client

    def analyze(self, request: GuidanceRequest) -> GuidanceResult:
        text, elapsed = self._generate(
            request, build_context(request), SYSTEM_INSTRUCTION, RESPONSE_SCHEMA
        )
        try:
            step = GeminiStep.model_validate_json(text)
        except ValidationError as error:
            logger.warning("Gemini: jawaban tidak sesuai skema setelah %.0f ms", elapsed)
            raise AIError(ErrorKind.INVALID) from error
        result = to_guidance(step, request.step_number)
        # Hanya status dan durasi. Instruksi dan isi gambar tidak masuk log (NFR-02).
        logger.info("Gemini: %s dalam %.0f ms", result.status, elapsed)
        return result

    def answer(self, request: QuestionRequest) -> Answer:
        """Tanya Kaelo. Pertanyaan dan jawabannya tidak masuk log."""
        text, elapsed = self._generate(
            request, build_question_context(request), QUESTION_INSTRUCTION, ANSWER_SCHEMA
        )
        try:
            reply = GeminiAnswer.model_validate_json(text)
        except ValidationError as error:
            raise AIError(ErrorKind.INVALID) from error
        result = to_answer(reply)
        logger.info("Gemini: jawaban dalam %.0f ms", elapsed)
        return result

    def _generate(
        self, request: object, context: str, system: str, schema: dict
    ) -> tuple[str, float]:
        from google.genai import types

        thinking = (
            types.ThinkingConfig(thinking_level=self.thinking_level) if self.thinking_level else None
        )
        contents = [self._image_part(request), types.Part.from_text(text=context)]
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=TEMPERATURE,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            thinking_config=thinking,
        )
        started = time.perf_counter()
        for attempt in (1, 2):
            try:
                response = self._client.models.generate_content(
                    model=self.model, contents=contents, config=config
                )
                break
            except Exception as error:
                kind = classify(error)
                logger.warning("Gemini gagal: %s (%s)", kind, type(error).__name__)
                if kind is ErrorKind.SERVER and attempt == 1 and _is_api_error(error):
                    if self.on_retry is not None:
                        self.on_retry()
                    self.sleep(SERVER_RETRY_DELAY_S)
                    continue
                raise AIError(kind) from error

        elapsed = (time.perf_counter() - started) * 1000
        return _response_text(response), elapsed

    def _image_part(self, request: "GuidanceRequest | QuestionRequest") -> object:
        from google.genai import types

        part = types.Part.from_bytes(data=request.image, mime_type=request.image_mime)
        if self.ultra_image:
            part.media_resolution = types.PartMediaResolution(
                level=types.PartMediaResolutionLevel.MEDIA_RESOLUTION_ULTRA_HIGH
            )
        return part


def classify(error: Exception) -> ErrorKind:
    """Jenis kegagalan dari exception SDK atau jaringan, tanpa membaca isi respons."""
    from google.genai import errors

    if isinstance(error, errors.ClientError):
        message = (getattr(error, "message", "") or "").lower()
        code = getattr(error, "code", 0)
        if code in (401, 403) or (code == 400 and "api key" in message):
            return ErrorKind.BAD_KEY
        if code == 429:
            return ErrorKind.QUOTA
        if code == 404:
            return ErrorKind.MODEL
        return ErrorKind.INVALID
    if isinstance(error, errors.ServerError):
        return ErrorKind.SERVER
    name = type(error).__name__
    if "Timeout" in name:
        return ErrorKind.TIMEOUT
    if isinstance(error, OSError) or any(
        part in name for part in ("Connect", "Network", "Proxy", "SSL", "Transport")
    ):
        return ErrorKind.NETWORK
    return ErrorKind.SERVER


def _is_api_error(error: Exception) -> bool:
    """Jawaban error dari server Gemini, bukan timeout atau jaringan yang putus."""
    from google.genai import errors

    return isinstance(error, errors.ServerError)


def _response_text(response: object) -> str:
    feedback = getattr(response, "prompt_feedback", None)
    if feedback is not None and getattr(feedback, "block_reason", None):
        raise AIError(ErrorKind.BLOCKED)
    candidates = getattr(response, "candidates", None) or []
    reason = str(getattr(candidates[0], "finish_reason", "") or "") if candidates else ""
    if "SAFETY" in reason or "PROHIBITED" in reason:
        raise AIError(ErrorKind.BLOCKED)
    try:
        text = response.text  # type: ignore[attr-defined]
    except Exception as error:  # SDK melempar jika tidak ada teks
        raise AIError(ErrorKind.INVALID) from error
    if not text:
        raise AIError(ErrorKind.INVALID)
    return text
