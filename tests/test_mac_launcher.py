"""Peluncur Mac `Kaelo.command`: diklik dua kali di Finder, tanpa mengetik perintah."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "Kaelo.command"


def test_launcher_runs_kaelo_from_the_project_venv() -> None:
    text = LAUNCHER.read_bytes()

    assert b"\r\n" not in text  # bash di Mac gagal membaca baris CRLF
    assert text.startswith(b"#!/bin/bash\n")
    assert b'cd "$(dirname "$0")"' in text  # jalan dari folder mana pun
    assert b"PYTHONPATH=src exec .venv/bin/python -m kaelo.main" in text


def test_launcher_is_executable_after_clone() -> None:
    result = subprocess.run(
        ["git", "ls-files", "--stage", "Kaelo.command"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if not result.stdout:
        pytest.skip("Kaelo.command belum di-commit")

    assert result.stdout.startswith("100755")  # Finder hanya menjalankan file yang executable


@pytest.mark.mac
def test_launcher_syntax_is_valid() -> None:
    subprocess.run(["bash", "-n", str(LAUNCHER)], check=True)


@pytest.mark.mac
def test_launcher_explains_a_missing_venv(tmp_path: Path) -> None:
    copy = tmp_path / "Kaelo.command"
    shutil.copy(LAUNCHER, copy)

    result = subprocess.run(
        ["bash", str(copy)], input="\n", capture_output=True, text=True, timeout=30
    )

    assert result.returncode == 1
    assert "MAC.md" in result.stdout
