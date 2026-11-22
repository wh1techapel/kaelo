"""Smoke test fondasi: tanpa AI, jaringan, GUI, atau screenshot."""

import importlib
import struct
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_runs_on_64bit_python_314() -> None:
    assert sys.version_info[:2] == (3, 14)
    assert struct.calcsize("P") * 8 == 64


@pytest.mark.parametrize(
    "module_name",
    ["PySide6.QtWidgets", "mss", "PIL.Image", "dotenv", "pydantic"],
)
def test_dependency_can_be_imported(module_name: str) -> None:
    # Import sungguhan, karena paket bisa terpasang tetapi DLL-nya gagal dimuat.
    importlib.import_module(module_name)


def test_kaelo_package_loads_from_this_repo() -> None:
    package = importlib.import_module("kaelo")

    # __file__ bernilai None bila folder ada tetapi __init__.py hilang.
    assert package.__file__ is not None
    assert Path(package.__file__).resolve().is_relative_to(PROJECT_ROOT / "src")


def test_env_example_is_safe_by_default() -> None:
    settings = dotenv_values(PROJECT_ROOT / ".env.example")

    assert settings["KAELO_PROVIDER"] == "mock"
    assert settings["GEMINI_API_KEY"] == "", "API key tidak boleh ada di .env.example"
