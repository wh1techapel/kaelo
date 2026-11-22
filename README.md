# Kaelo

AI Visual Tutor untuk Windows. Kaelo menyorot tombol yang perlu diklik, dan pengguna tetap melakukan klik sendiri.

> **Status: Experimental, CP4.** Kaelo bisa memandu di jendela aplikasi apa pun dengan 6 langkah demo, compact window bergaya beranda, dan contoh layar lokal. AI belum tersambung, jadi langkahnya masih contoh.

## Dokumen

- [PRD.md](PRD.md): spesifikasi produk.
- [docs/DECISIONS.md](docs/DECISIONS.md): perubahan terhadap PRD. **Jika berbeda dengan PRD, ikuti dokumen ini.**
- [docs/DESIGN.md](docs/DESIGN.md): design system, dibaca sebelum mengubah UI.
- [docs/CHECKPOINTS.md](docs/CHECKPOINTS.md): progres dan bukti validasi.
- [docs/TESTING.md](docs/TESTING.md): cara menguji dan batas tiap jenis uji.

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

Hasil yang benar: `963 passed` dan `No broken requirements found.`

Uji jendela asli dan matriks resolusi dijelaskan di [docs/TESTING.md](docs/TESTING.md).

Test tidak membutuhkan API key atau internet, tidak menampilkan jendela, dan tidak mengambil screenshot layar.

## Menjalankan aplikasi

Dari folder project, dengan `.venv` aktif:

```powershell
$env:PYTHONPATH = "src"
python -m kaelo.main
```

Jendela Kaelo muncul di tengah layar. Enter mengirim, Shift+Enter membuat baris baru, Esc kembali dari Riwayat atau Pengaturan. Jawaban masih simulasi. Tutup dengan tombol X atau Ctrl+C di terminal.

Animasi bola berhenti sendiri saat Kaelo tidak aktif, dan bisa dimatikan di Pengaturan. Tampilan selalu gelap (Ember), kecuali High Contrast Windows aktif.

### Simulasi panduan

Tulis dulu apa yang membuatmu bingung, lalu klik **Pandu aku di layar**. Pilih jendela aplikasi yang ingin dibantu, centang izin, lalu **Mulai panduan**. Kalau aplikasinya baru dibuka setelah dialog muncul, klik **Muat ulang**.

| Aksi di compact window | Hasil |
|---|---|
| **Lanjut**, **Kembali**, **Ulangi** | Pindah langkah. Ulangi mulai lagi dari langkah 1 tanpa izin ulang |
| **Jeda**, Esc, atau minimize | Kotak DEMO hilang |
| **Perbesar** | Panduan terjeda dan jendela utama kembali. Lanjutkan lewat **Kembali ke panduan** |
| **Ambil contoh layar** | Preview jendela OBS, hanya di memori. Ditolak bila OBS diperkecil, di luar layar, atau tertutup jendela lain |
| **Selesai** setelah langkah 6, **Akhiri**, atau X | Jendela utama kembali dengan ringkasan, izin sesi hangus, dan gambar dibuang |

X pada jendela utama menutup Kaelo. Langkahnya contoh menambahkan webcam di OBS, dan kotak DEMO hanya perkiraan letak, bukan hasil membaca layar.

### Menguji klik tembus (DEBUG)

Mode ini hanya membuka compact window, tanpa jendela utama dan izin.

```powershell
$env:PYTHONPATH = "src"
python -m kaelo.main --debug-overlay
```

Klik **DEBUG: tampilkan highlight contoh**. Klik dan scroll di area highlight harus mengenai aplikasi di bawahnya.

| Aksi | Hasil |
|---|---|
| **Jeda**, Esc saat jendela fokus, atau minimize | Highlight disembunyikan |
| **Lanjutkan** | Highlight tampil lagi |
| **Akhiri panduan** atau X | Highlight dihapus, Kaelo keluar |
| **Perbesar** | Nonaktif di mode DEBUG |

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

- Versi ini tidak mengambil screenshot dan tidak memanggil API, jadi tidak ada biaya.
- Overlay tidak membaca layar, mouse, atau keyboard. Kaelo tidak memakai hook global.
- Teks tujuan yang kamu ketik hanya ada di memori dan hilang saat aplikasi ditutup.
- Provider default adalah `mock`.
- Gemini baru dipasang di CP5 dan **khusus developer serta pengguna 18+**, mengikuti [terms Gemini API](https://aistudio.google.com/docs/terms).
- Pada paket Gemini gratis, gambar yang dikirim dapat dipakai Google untuk pengembangan produk dan dibaca reviewer manusia. Paket berbayar disarankan.
- Simpan API key hanya di `.env`. File itu sudah diabaikan Git.
- Jangan commit screenshot pribadi.
