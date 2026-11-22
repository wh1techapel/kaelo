"""Kontrak satu langkah panduan (PRD §8.2). Dipakai mock sekarang dan AI di CP5.

Validasi di sini menolak keluaran yang tidak masuk akal sebelum sampai ke layar, supaya
UI tidak pernah menyorot kotak terbalik atau di luar gambar.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_INSTRUCTION = 160
NORMALIZED = 1000


class Status(StrEnum):
    GUIDE = "guide"
    WAIT = "wait"
    VERIFY = "verify"
    COMPLETE = "complete"
    BLOCKED = "blocked"
    UNCERTAIN = "uncertain"


class Target(BaseModel):
    """Kotak di gambar jendela: [kiri, atas, kanan, bawah], 0..1000 relatif terhadap jendela."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    method: Literal["mock", "vision_bbox", "uia"]
    label: str = Field(min_length=1, max_length=60)
    bbox: tuple[int, int, int, int]
    coordinate_system: Literal["normalized_1000"] = "normalized_1000"
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("bbox")
    @classmethod
    def _inside_and_ordered(cls, bbox: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        left, top, right, bottom = bbox
        if not all(0 <= value <= NORMALIZED for value in bbox):
            raise ValueError("bbox harus di dalam 0..1000")
        if left >= right or top >= bottom:
            raise ValueError("bbox harus kiri < kanan dan atas < bawah")
        return bbox


class GuidanceResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Status
    step_id: str = Field(min_length=1, max_length=60)
    step_title: str = Field(min_length=1, max_length=80)
    instruction: str = Field(min_length=1, max_length=MAX_INSTRUCTION)
    why: str = Field(default="", max_length=240)
    target: Target | None = None
    expected_observation: str = Field(min_length=1, max_length=240)
    verification: str = Field(default="", max_length=240)
    needs_user_confirmation: bool = False

    @model_validator(mode="after")
    def _complete_needs_evidence(self) -> "GuidanceResult":
        # PRD §8.2: selesai tanpa bukti yang diamati harus menjadi verify.
        if self.status is Status.COMPLETE and not self.verification:
            raise ValueError("status complete wajib punya verification")
        if self.status in (Status.GUIDE, Status.VERIFY) and self.target is None:
            raise ValueError("langkah yang menyorot wajib punya target")
        return self
