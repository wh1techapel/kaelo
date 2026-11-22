# Checkpoints

Baca `PRD.md`, `docs/DECISIONS.md`, dan dokumen ini sebelum bekerja. Kerjakan satu checkpoint, laporkan, lalu berhenti sampai ada perintah "Lanjut CP<n>".

Status: `PASS`, `PARTIAL`, `BLOCKED`, atau `NOT STARTED`.

| CP | Nama | Status | Disetujui pemilik |
|---|---|---|---|
| CP0 | Environment & repo foundation | PASS | Menunggu review |
| CP1 | Desktop app shell | NOT STARTED | - |
| CP2 | Overlay click-through | NOT STARTED | - |
| CP3 | Target window & screenshot | NOT STARTED | - |
| CP4 | Mock tutoring demo | NOT STARTED | - |
| CP5 | Gemini Vision provider | NOT STARTED | - |
| CP6 | Grounding & koordinat | NOT STARTED | - |
| CP7 | Adaptive loop | NOT STARTED | - |
| CP8 | Verification & recovery | NOT STARTED | - |
| CP9 | Privacy, reliability, QA | NOT STARTED | - |
| CP10 | Packaging & pilot | NOT STARTED | - |

## CP0: Environment & repo foundation (22 November 2026)

### Environment saat diuji

| Item | Hasil |
|---|---|
| OS | Windows 11 Home Single Language 64-bit, 10.0.26200 |
| Shell | Windows PowerShell 5.1, CurrentUser `RemoteSigned` |
| Python | 3.14.7 64-bit, pip 26.3 di venv |
| Git | 2.56.1 |
| VS Code | 1.147.0 |
| OBS Studio | 32.1.2 terpasang, tidak dijalankan saat CP0 |
| Layar | 1 monitor, 2560x1440, skala 150% |
| Webcam | Tidak ada kamera yang terdeteksi terhubung |

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` sebelum package dibuat | 1 failed, 7 passed (gagal sesuai harapan) |
| `python -m pytest` setelah package dibuat | PASS, 8 passed |
| `python -m pip check` | PASS |
| Pin requirements dibanding `pip freeze` | PASS, sama persis |
| Perintah Setup dan Test README pada salinan bersih | PASS, di PC yang sama |
| 20 kasus aturan `.gitignore` | PASS |
| Scan pola API key dan private key pada file staged | PASS, detektor diuji dengan key palsu |

### Belum diuji

- Setup di PC Windows lain.
- GUI, overlay, screenshot, dan API. Semuanya di luar CP0.
- Scan secret berbasis pola, jadi tidak menjamin semua bentuk secret terdeteksi.

### Catatan untuk checkpoint berikutnya

- **CP2:** PC ini berskala 150%, sedangkan PRD meminta uji awal di 100%. Uji keduanya.
- **CP3:** catat versi dan bahasa OBS sebagai baseline sebelum update.
- **CP5 dan CP6:** CP5 menghasilkan bbox, tetapi transform koordinatnya baru ada di CP6. Jangan gambar highlight dari AI di CP5.
- **CP5:** fallback ke mock harus berlabel DEMO, tidak boleh diam-diam.
- **CP7:** menyembunyikan overlay pada setiap polling 1 detik berisiko berkedip. Uji `SetWindowDisplayAffinity` sebagai alternatif.
- **CP8:** butuh webcam yang terhubung. Mulai [OBS 32.2](https://github.com/obsproject/obs-studio/releases/tag/32.2.0), dropdown Add Source diganti dialog, sehingga alur PRD §10 berubah.
