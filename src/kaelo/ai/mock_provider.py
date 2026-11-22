"""Langkah contoh tanpa AI (CP4): menambahkan webcam di OBS, PRD §10.

Ini naskah tetap, bukan hasil membaca layar. Kotaknya perkiraan dari layout bawaan OBS
dan selalu ditampilkan berlabel DEMO. Jalur AI nyata di CP5 tidak boleh memakai file ini.
"""

from kaelo.ai.guidance import GuidanceResult, Status, Target
from kaelo.ai.provider import GuidanceRequest

DEMO_NOTE = "Contoh langkah. AI belum tersambung, jadi Kaelo belum melihat layarmu."


def _step(
    step_id: str,
    title: str,
    instruction: str,
    why: str,
    label: str,
    bbox: tuple[int, int, int, int],
    expected: str,
    *,
    status: Status = Status.GUIDE,
) -> GuidanceResult:
    return GuidanceResult(
        status=status,
        step_id=step_id,
        step_title=title,
        instruction=instruction,
        why=why,
        target=Target(method="mock", label=label, bbox=bbox, confidence=0.0),
        expected_observation=expected,
        needs_user_confirmation=status is Status.VERIFY,
    )


OBS_WEBCAM: tuple[GuidanceResult, ...] = (
    _step(
        "obs_add_source",
        "Tambah sumber",
        "Klik tombol + di bawah panel Sources.",
        "Tombol ini membuka daftar jenis sumber yang bisa ditambahkan.",
        "Tombol + Sources",
        (200, 930, 240, 975),
        "Daftar jenis sumber muncul.",
    ),
    _step(
        "obs_pick_camera_source",
        "Pilih jenis sumber",
        "Pilih Video Capture Device di daftar yang terbuka.",
        "Jenis sumber ini dipakai untuk webcam dan kamera lain.",
        "Video Capture Device",
        (210, 560, 430, 600),
        "Dialog membuat sumber baru muncul.",
    ),
    _step(
        "obs_name_source",
        "Beri nama",
        "Biarkan Create new terpilih, beri nama, lalu klik OK.",
        "Nama membantu kamu mengenali sumber ini nanti.",
        "Tombol OK",
        (560, 610, 640, 650),
        "Jendela Properties muncul.",
    ),
    _step(
        "obs_pick_device",
        "Pilih kamera",
        "Buka pilihan Device, lalu pilih webcam-mu.",
        "OBS perlu tahu kamera mana yang dipakai.",
        "Pilihan Device",
        (360, 290, 760, 335),
        "Nama webcam terpilih dan preview mungkin muncul.",
    ),
    _step(
        "obs_confirm",
        "Simpan",
        "Klik OK di bawah jendela Properties.",
        "Pengaturan kamera disimpan ke sumber baru.",
        "Tombol OK Properties",
        (780, 900, 860, 945),
        "Sumber baru ada di daftar Sources.",
    ),
    _step(
        "obs_check_preview",
        "Periksa hasil",
        "Lihat preview OBS. Apakah gambar kamera sudah muncul?",
        "Kaelo belum bisa memeriksa sendiri, jadi kamu yang menilai.",
        "Area preview",
        (150, 70, 850, 620),
        "Gambar kamera terlihat di preview.",
        status=Status.VERIFY,
    ),
)


DEMO_DONE = GuidanceResult(
    status=Status.COMPLETE,
    step_id="demo_done",
    step_title="Demo selesai",
    instruction="Demo selesai.",
    why="Kaelo belum memeriksa hasilnya karena AI belum tersambung.",
    expected_observation="Pengguna menilai sendiri hasilnya.",
    verification="Tidak ada. Mode demo tidak melihat layar.",
)


class MockProvider:
    """Sumber langkah tetap, tanpa gambar dan tanpa jaringan."""

    is_demo = True
    needs_image = False
    supports_back = True
    label = "Mock (demo)"

    def __init__(self, steps: tuple[GuidanceResult, ...] = OBS_WEBCAM) -> None:
        if not steps:
            raise ValueError("skenario butuh minimal satu langkah")
        self._steps = steps

    @property
    def total(self) -> int:
        return len(self._steps)

    def step(self, number: int) -> GuidanceResult:
        """Langkah ke-`number`, mulai dari 1."""
        return self._steps[number - 1]

    def analyze(self, request: GuidanceRequest) -> GuidanceResult:
        if request.step_number > self.total:
            return DEMO_DONE
        return self.step(max(1, request.step_number))
