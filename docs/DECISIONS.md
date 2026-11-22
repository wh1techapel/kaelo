# Keputusan proyek

`PRD.md` disimpan sama dengan dokumen asli. Perubahan yang disetujui pemilik produk dicatat di sini dan **menggantikan bagian PRD yang disebut**.

## D-001: Python 3.14, bukan 3.12

- **Tanggal:** 22 November 2026
- **Menggantikan:** PRD §4.2 dan CP0, semua penyebutan Python 3.12.
- **Alasan:** installer Windows resmi 3.12 berhenti di 3.12.10. Python 3.14 masih menerima bugfix dan didukung sampai Oktober 2030.
- **Dampak:** gunakan `py -3.14`. Kompatibilitas `pywinauto` dan PyInstaller dengan 3.14 perlu diuji di CP6 dan CP10.
- **Sumber:** [Python 3.12.10](https://www.python.org/downloads/release/python-31210/), [status versi Python](https://devguide.python.org/versions/).

## D-002: PySide6-Essentials, bukan PySide6 penuh

- **Tanggal:** 22 November 2026
- **Menggantikan:** perintah instalasi `PySide6` di PRD §4.2.
- **Alasan:** MVP hanya butuh QtCore, QtGui, dan QtWidgets. Paket penuh menambah sekitar 168 MB unduhan (WebEngine, PDF, Addons).
- **Dampak:** import tetap `from PySide6...`. Modul Addons tidak tersedia.

## D-003: Gemini, khusus 18+

- **Tanggal:** 22 November 2026
- **Menggantikan:** target pengguna di PRD §2 dan kriteria penguji di §3.3 serta §16.
- **Keputusan:** provider cloud tetap Gemini. Developer, pengguna, dan penguji harus berusia 18+. "Pelajar" hanya mencakup yang sudah 18+.
- **Alasan:** Gemini API Additional Terms (efektif 23 Maret 2026) mewajibkan usia 18+ dan melarang aplikasi yang ditujukan atau kemungkinan diakses pengguna di bawah 18.
- **Sebelum CP5:** baca ulang terms, tentukan cara membatasi akses 18+, dan gunakan paket berbayar bila memungkinkan.
- **Sebelum CP10:** jangan bagikan build Gemini ke kelas atau lab yang berisi pengguna di bawah 18.
- **Sumber:** [Gemini API Additional Terms](https://aistudio.google.com/docs/terms).

## D-004: Aturan pin dependensi

- **Tanggal:** 22 November 2026
- **Keputusan:** semua dependensi, termasuk turunannya, di-pin setelah diuji. Pilih rilis yang berumur minimal 7 hari, kecuali untuk perbaikan security mendesak.
- **Alasan:** setup bisa diulang dan risiko rilis baru yang bermasalah lebih kecil.

## D-005: Desain panel CP1

- **Tanggal:** 22 November 2026
- **Dasar persetujuan:** dialog pilihan ditutup tanpa jawaban, lalu pemilik meminta "lanjutkan". Opsi rekomendasi dipakai dan masih bisa direvisi saat review.
- **Susunan:** langkah sekarang di atas, form di bawahnya. Kontrol sesi dan status privasi tidak ikut scroll.
- **Jendela:** selalu di atas, dibuka di tepi kanan, tetap jendela biasa yang bisa diklik.
- **Tema:** ikut Windows. Satu aksen teal, font Segoe UI. Oranye disimpan untuk highlight CP2. Pada High Contrast, warna sistem dipakai apa adanya.
- **Copy:** "Mulai panduan", "Jeda", "Hentikan", menggantikan label Pause dan Stop di PRD §6.2 supaya sesuai FR-18.
- **Keamanan UI:** semua teks memakai `TextLabel` (plain text), karena teks AI dan judul jendela tidak tepercaya.
- **Ditunda:** `config.py`, sampai ada konfigurasi yang benar-benar dibaca.
