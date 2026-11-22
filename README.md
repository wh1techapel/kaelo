# Kaelo

AI Visual Tutor untuk Windows. Kaelo menyorot tombol yang perlu diklik, dan pengguna tetap melakukan klik sendiri.

> **Status: Experimental, CP1 (kerangka aplikasi).** Panel sudah bisa dibuka dan diisi. Panduan, highlight, screenshot, dan AI belum tersedia.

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

Hasil yang benar: `94 passed` dan `No broken requirements found.`

Test tidak membutuhkan API key atau internet, tidak menampilkan jendela, dan tidak mengambil screenshot layar.

## Menjalankan aplikasi

Dari folder project, dengan `.venv` aktif:

```powershell
$env:PYTHONPATH = "src"
python -m kaelo.main
```

Panel muncul di kanan layar dan tetap di atas jendela lain. Panel bisa dipindah, diperkecil, dan di-minimize. Tutup dengan tombol X atau Ctrl+C di terminal.

Tema mengikuti setting gelap, terang, dan High Contrast Windows.

## Troubleshooting

**`py -3.14` tidak ditemukan.** Jalankan `py -0p` untuk melihat Python yang terpasang. Jika 3.14 tidak ada, install dari python.org.

**`Activate.ps1` diblokir.** Aktivasi tidak wajib dan policy PowerShell tidak perlu diubah. Panggil Python milik venv secara langsung:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

**`No module named kaelo`.** `PYTHONPATH` hanya berlaku di terminal tempat kamu mengesetnya. Jalankan lagi `$env:PYTHONPATH = "src"` dari folder project.

**`python` memakai versi yang salah.** Venv belum aktif. Aktifkan dulu atau pakai perintah langsung di atas.

## Privasi, biaya, dan batasan

- Versi CP1 tidak mengambil screenshot dan tidak memanggil API, jadi tidak ada biaya.
- Teks tujuan yang kamu ketik hanya ada di memori dan hilang saat aplikasi ditutup.
- Provider default adalah `mock`.
- Gemini baru dipasang di CP5 dan **khusus developer serta pengguna 18+**, mengikuti [terms Gemini API](https://aistudio.google.com/docs/terms).
- Pada paket Gemini gratis, gambar yang dikirim dapat dipakai Google untuk pengembangan produk dan dibaca reviewer manusia. Paket berbayar disarankan.
- Simpan API key hanya di `.env`. File itu sudah diabaikan Git.
- Jangan commit screenshot pribadi.
