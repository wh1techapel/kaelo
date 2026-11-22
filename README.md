# Kaelo

AI Visual Tutor untuk Windows. Kaelo menyorot tombol yang perlu diklik, dan pengguna tetap melakukan klik sendiri.

> **Status: Experimental, CP0 (fondasi repo).** Aplikasinya belum bisa dijalankan. Saat ini baru environment dan smoke test.

## Dokumen

- [PRD.md](PRD.md): spesifikasi produk.
- [docs/DECISIONS.md](docs/DECISIONS.md): perubahan terhadap PRD. **Jika berbeda dengan PRD, ikuti dokumen ini.**
- [docs/CHECKPOINTS.md](docs/CHECKPOINTS.md): progres dan bukti validasi.

## Kebutuhan

- Windows 11 64-bit
- Python 3.14 64-bit dari [python.org](https://www.python.org/downloads/windows/), diuji dengan 3.14.7
- Git
- OBS Studio dan webcam, untuk checkpoint berikutnya

## Setup

Buka PowerShell di folder project, lalu jalankan satu per satu:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip==26.3
python -m pip install -r requirements-dev.txt
```

## Test

Pastikan `.venv` aktif (ada tulisan `(.venv)` di awal prompt):

```powershell
python -m pytest
python -m pip check
```

Hasil yang benar: `8 passed` dan `No broken requirements found.`

Test tidak membutuhkan API key atau internet, dan tidak mengambil screenshot.

## Menjalankan aplikasi

Belum tersedia. Perintahnya ditambahkan di CP1.

## Troubleshooting

**`py -3.14` tidak ditemukan.** Jalankan `py -0p` untuk melihat Python yang terpasang. Jika 3.14 tidak ada, install dari python.org.

**`Activate.ps1` diblokir.** Aktivasi tidak wajib dan policy PowerShell tidak perlu diubah. Panggil Python milik venv secara langsung:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

**`python` memakai versi yang salah.** Venv belum aktif. Aktifkan dulu atau pakai perintah langsung di atas.

## Privasi, biaya, dan batasan

- CP0 tidak mengambil screenshot dan tidak memanggil API, jadi tidak ada biaya.
- Provider default adalah `mock`.
- Gemini baru dipasang di CP5 dan **khusus developer serta pengguna 18+**, mengikuti [terms Gemini API](https://aistudio.google.com/docs/terms).
- Pada paket Gemini gratis, gambar yang dikirim dapat dipakai Google untuk pengembangan produk dan dibaca reviewer manusia. Paket berbayar disarankan.
- Simpan API key hanya di `.env`. File itu sudah diabaikan Git.
- Jangan commit screenshot pribadi.
