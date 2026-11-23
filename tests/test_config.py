"""Pengaturan dari .env (FR-19). Key tidak pernah tampil."""

from pathlib import Path

import pytest

from kaelo.config import DEFAULT_MAX_REQUESTS, DEFAULT_MODEL, Provider, load_settings


def write_env(tmp_path: Path, text: str) -> Path:
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_to_mock_without_a_file(tmp_path: Path) -> None:
    settings = load_settings(tmp_path / "tidak-ada.env", environ={})

    assert settings.provider is Provider.MOCK
    assert not settings.uses_ai
    assert settings.gemini_model == DEFAULT_MODEL
    assert settings.max_requests == DEFAULT_MAX_REQUESTS


def test_gemini_with_a_key(tmp_path: Path) -> None:
    env = write_env(tmp_path, "KAELO_PROVIDER=gemini\nGEMINI_API_KEY=rahasia-123\n")

    settings = load_settings(env, environ={})

    assert settings.uses_ai
    assert settings.gemini_api_key == "rahasia-123"
    assert "rahasia" not in repr(settings)


def test_gemini_without_a_key_says_why(tmp_path: Path) -> None:
    env = write_env(tmp_path, "KAELO_PROVIDER=gemini\nGEMINI_API_KEY=\n")

    settings = load_settings(env, environ={})

    assert not settings.uses_ai
    assert "GEMINI_API_KEY" in settings.problem


def test_environment_overrides_the_file(tmp_path: Path) -> None:
    env = write_env(tmp_path, "KAELO_PROVIDER=gemini\nGEMINI_API_KEY=abc\n")

    settings = load_settings(env, environ={"KAELO_PROVIDER": "mock"})

    assert settings.provider is Provider.MOCK


def test_unknown_provider_falls_back_honestly(tmp_path: Path) -> None:
    settings = load_settings(None, environ={"KAELO_PROVIDER": "openai"})

    assert settings.provider is Provider.MOCK
    assert settings.problem


@pytest.mark.parametrize(
    ("text", "expected"), [("5", 5), ("0", 1), ("999", 100), ("banyak", DEFAULT_MAX_REQUESTS)]
)
def test_request_limit_is_bounded(text: str, expected: int) -> None:
    settings = load_settings(None, environ={"KAELO_MAX_AI_REQUESTS": text})

    assert settings.max_requests == expected


def test_model_can_be_changed() -> None:
    settings = load_settings(None, environ={"GEMINI_MODEL": "gemini-4-hydrogen"})

    assert settings.gemini_model == "gemini-4-hydrogen"


def test_tests_never_use_the_owners_env() -> None:
    # conftest memaksa mock. Tanpa ini test bisa memakai kuota Gemini pemilik.
    assert not load_settings().uses_ai


@pytest.mark.parametrize(("text", "paid"), [("true", True), ("ya", True), ("false", False), ("", False)])
def test_paid_tier_is_declared_by_the_owner(text: str, paid: bool) -> None:
    assert load_settings(None, environ={"GEMINI_PAID": text}).gemini_paid is paid


@pytest.mark.parametrize(
    ("text", "level"),
    [("", "low"), ("HIGH", "high"), ("minimal", "minimal"), ("super", "low")],
)
def test_thinking_level_defaults_to_low(text: str, level: str) -> None:
    assert load_settings(None, environ={"GEMINI_THINKING": text}).gemini_thinking == level
