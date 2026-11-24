"""Izin sekali (R.4, D-016): persetujuan disimpan sampai dicabut di Pengaturan.

Yang disimpan hanya jenis izinnya dan tanggal, tidak ada tujuan, judul jendela, atau gambar.
Izin dikunci ke jenis AI dan paketnya. Pindah dari paket berbayar ke gratis meminta izin
lagi, karena paket gratis boleh dipakai Google untuk melatih AI. Begitu juga bila
`CONSENT_VERSION` dinaikkan saat isi dialog izin berubah.

`MemoryConsent` tidak menyimpan apa pun: setiap sesi bertanya lagi. Dipakai test dan
alat uji supaya file pengguna tidak pernah tersentuh.
"""

import json
import logging
import os
import sys
from datetime import date
from pathlib import Path
from typing import Protocol

logger = logging.getLogger("kaelo")

# 2: CP7 mengirim gambar sendiri saat tampilan berubah, jadi izin lama ditanyakan lagi.
CONSENT_VERSION = 2
FILE_NAME = "consent.json"


class ConsentStore(Protocol):
    remembers: bool

    def granted(self, scope: str) -> bool: ...

    def grant(self, scope: str) -> None: ...

    def revoke(self) -> None: ...


def consent_scope(ai_label: str, paid: bool) -> str:
    """'demo', 'ai:free', atau 'ai:paid'. Model tidak ikut: ganti model tidak mengubah risiko."""
    if not ai_label:
        return "demo"
    return "ai:paid" if paid else "ai:free"


def default_path() -> Path:
    """Windows: folder Kaelo di %APPDATA%. macOS: ~/Library/Application Support/Kaelo (M4)."""
    # KAELO_STATE_DIR dipakai test supaya file izin pengguna tidak pernah tersentuh.
    override = os.environ.get("KAELO_STATE_DIR")
    if override:
        return Path(override) / FILE_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Kaelo" / FILE_NAME
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(base) / "Kaelo" / FILE_NAME


class MemoryConsent:
    """Tidak mengingat apa pun di antara sesi. Perilaku lama: izin per sesi."""

    remembers = False

    def granted(self, scope: str) -> bool:
        return False

    def grant(self, scope: str) -> None:
        return None

    def revoke(self) -> None:
        return None


class FileConsent:
    remembers = True

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()

    def granted(self, scope: str) -> bool:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return (
            isinstance(data, dict)
            and data.get("version") == CONSENT_VERSION
            and data.get("scope") == scope
        )

    def grant(self, scope: str) -> None:
        record = {"version": CONSENT_VERSION, "scope": scope, "date": date.today().isoformat()}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(record), encoding="utf-8")
            temporary.replace(self.path)  # utuh atau tidak sama sekali
        except OSError as error:
            # Tidak fatal: Kaelo hanya akan bertanya lagi di sesi berikutnya.
            logger.warning("Izin tidak bisa disimpan: %s", type(error).__name__)

    def revoke(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError as error:
            logger.warning("Izin tidak bisa dihapus: %s", type(error).__name__)
