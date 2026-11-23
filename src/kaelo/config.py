"""Pengaturan dari `.env` dan environment (FR-19, PRD CP5).

Key API tidak pernah masuk log atau repr. Kalau Gemini diminta tapi key kosong, Kaelo
memakai mock dan mengatakannya terang-terangan, bukan diam-diam (catatan CP0).
"""

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from dotenv import dotenv_values

logger = logging.getLogger("kaelo")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
# Bawaan flash-lite "minimal". Uji R.1: "low" sama tepat, lebih stabil cepat (sekitar 2 detik).
DEFAULT_THINKING = "low"
THINKING_LEVELS = ("minimal", "low", "medium", "high")
DEFAULT_MAX_REQUESTS = 20
LARGEST_MAX_REQUESTS = 100
REQUEST_TIMEOUT_S = 30


class Provider(StrEnum):
    MOCK = "mock"
    GEMINI = "gemini"


@dataclass(frozen=True)
class Settings:
    provider: Provider = Provider.MOCK
    gemini_api_key: str = field(default="", repr=False)
    gemini_model: str = DEFAULT_MODEL
    max_requests: int = DEFAULT_MAX_REQUESTS
    # Dinyatakan pemilik di .env. Paket gratis: Google boleh memakai gambar untuk melatih AI.
    gemini_paid: bool = False
    gemini_thinking: str = DEFAULT_THINKING
    # Kenapa AI tidak dipakai padahal diminta. Kosong berarti tidak ada masalah.
    problem: str = ""

    @property
    def uses_ai(self) -> bool:
        return self.provider is Provider.GEMINI and not self.problem


def load_settings(
    env_file: Path | None = ENV_FILE, environ: Mapping[str, str] | None = None
) -> Settings:
    """`.env` dibaca dulu, lalu environment menimpanya. Nilai salah tidak membuat crash."""
    values: dict[str, str] = {}
    if env_file is not None and env_file.is_file():
        values.update({key: value or "" for key, value in dotenv_values(env_file).items()})
    values.update(os.environ if environ is None else environ)

    raw_provider = values.get("KAELO_PROVIDER", "").strip().lower() or Provider.MOCK
    key = values.get("GEMINI_API_KEY", "").strip()
    model = values.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    max_requests = _bounded_int(values.get("KAELO_MAX_AI_REQUESTS", ""))
    paid = values.get("GEMINI_PAID", "").strip().lower() in ("1", "true", "ya", "yes")
    thinking = values.get("GEMINI_THINKING", "").strip().lower() or DEFAULT_THINKING
    if thinking not in THINKING_LEVELS:
        logger.warning("GEMINI_THINKING tidak dikenal, memakai %s", DEFAULT_THINKING)
        thinking = DEFAULT_THINKING

    if raw_provider not in tuple(Provider):
        logger.warning("KAELO_PROVIDER tidak dikenal, memakai mock")
        return Settings(max_requests=max_requests, problem="KAELO_PROVIDER di .env tidak dikenal.")
    provider = Provider(raw_provider)
    problem = ""
    if provider is Provider.GEMINI and not key:
        problem = "GEMINI_API_KEY di .env masih kosong."
    return Settings(provider, key, model, max_requests, paid, thinking, problem)


def _bounded_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        return DEFAULT_MAX_REQUESTS
    return min(max(1, value), LARGEST_MAX_REQUESTS)
