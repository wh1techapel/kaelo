# CP2-R: UI/UX Redesign & Window Transition

**Status 22 November 2026:** CP2-R.1 sampai R.6 dan prasyarat CP2 selesai. Tinggal cek manual pemilik di `docs/CHECKPOINTS.md`, setelah itu CP3.

Target: satu proses, satu conversation state, satu session controller, dengan dua mode: **Main → Compact Guidance → Main**. Sampai CP3 dan CP5 selesai, sesi panduan memakai mock berlabel demo, tanpa capture dan tanpa API.

![Render main window R.3](design/ember-home.png)

Arah cream di `design/cp2r-direction.png` dan tabel kontras di bawah adalah catatan audit. Keduanya sudah digantikan D-010.

## CP2-R.1: hasil audit

### Asumsi prompt dibanding isi repo

| Asumsi | Fakta | Bukti |
|---|---|---|
| CP2 Visual Overlay sudah dikerjakan | **Tidak ada** | Semua branch, commit, reflog, stash, worktree, dan folder PROJEK diperiksa. Tidak ada `overlay_window.py` atau `show_highlight` |
| Ada Kaelo Harness | **Tidak ada** | Tidak ada kode harness, controller, model, atau provider |
| Referensi `Pasted text(6).txt` terlampir | **Tidak ditemukan** | Project, PROJEK, Downloads, dan Desktop diperiksa |
| Posisi terakhir CP2 | **CP1 PARTIAL** | `cfb0ca1`, ditambah revisi desain CP1 yang belum di-commit |

### Yang tersedia

- **CP0:** Python 3.14, dependensi ter-pin, pytest. PASS.
- **CP1:** satu panel `AssistantWindow`, tema, logo, startup dan exit aman. 115 test lulus saat audit. Cek manual pemilik belum dilakukan.
- **CP2 ke atas:** belum ada.

### Dipertahankan dan direvisi

| Bagian | Tindakan |
|---|---|
| `main.py`: startup, error aman, Ctrl+C | Pertahankan, tambah lifecycle dua window |
| `theme.py`: token, pemilihan tema, High Contrast | Pertahankan mekanisme, ganti token ke palette baru |
| `TextLabel` plain text | Pertahankan, perbaiki wrap kata panjang |
| `BrandMark`, `StepPanel`, `ShieldMark`, `StatusBadge` | Pakai ulang, ganti warna, perbaiki aksesibilitas status |
| `fit_to_screen`, `right_edge_position` | Pakai ulang untuk compact, perbaiki layar sangat kecil |
| `AssistantWindow` | Bagian langkah dan kontrol menjadi dasar compact window. Main window dibuat baru |
| Test CP1 | Pertahankan, sesuaikan hanya yang berubah karena requirement |

### Bug pada kode CP1 (B1 dan B2 diperbaiki di R.2, B3 di R.4)

| ID | Bug | Dampak | Diperbaiki di |
|---|---|---|---|
| B1 | `StatusBadge.setText()` tidak memperbarui accessible name | Screen reader membaca "Belum mulai" saat layar menulis "Terjeda" | R.2 |
| B2 | Kata panjang tanpa spasi (URL) tidak di-wrap: butuh 1200 px di area 316 px | Teks chat atau AI terpotong tanpa bisa di-scroll | R.2 |
| B3 | `fit_to_screen` memaksa ukuran minimum pada area 700x350 | Jendela setinggi 392 px keluar layar | R.4 |

### Hasil uji lifecycle (PySide6 6.12, Windows 11)

| Percobaan | Hasil |
|---|---|
| Main di-hide, compact tampil | Aman, aplikasi tetap jalan |
| Compact `Qt.Window` ditutup saat main tersembunyi | **Seluruh aplikasi keluar diam-diam** |
| Compact `Qt.Tool` ditutup saat main tersembunyi | **Proses tetap hidup tanpa UI sama sekali** |

Aturan yang dipakai:

- `quitOnLastWindowClosed` dimatikan. Coordinator yang menentukan kapan keluar.
- X pada compact berarti Akhiri panduan: bersihkan highlight, lalu tampilkan main.
- X pada main berarti bersihkan sesi, lalu keluar.
- Compact memakai `Qt.Window` supaya tetap ada di taskbar dan Alt+Tab.
- Window tujuan ditampilkan dulu, baru window asal di-hide.
- Semua window baru ikut dihancurkan eksplisit di `main()` (D-008).

### Kelayakan overlay CP2 (prototype sekali pakai, bukan implementasi)

`Tool | Frameless | StaysOnTop | TransparentForInput | DoesNotAcceptFocus`, ditambah `WA_TranslucentBackground` dan `WA_ShowWithoutActivating`, menghasilkan jendela layered, transparent, topmost, dan no-activate. Hit test di bawah area yang dilukis mengenai jendela target dan compact, dan fokus tidak berpindah. **Klik fisik dan OBS asli belum diuji.**

### Kontras palette

| Pasangan | Rasio | Aturan |
|---|---|---|
| Brown / Cream | 8.56 | Teks utama |
| Orange / Cream | 2.40 | Tidak untuk teks, border, atau fokus |
| Putih / Orange | 3.14 | Tidak untuk teks tombol |
| Brown / Orange | 3.57 | Tidak untuk teks tombol |
| Olive / Cream | 3.73 | Progress boleh, teks kecil tidak |
| Orange / gelap OBS | 5.23 | Highlight overlay, dengan garis luar brown untuk latar terang |

Turunan yang lolos:

| Token | Hex | Rasio |
|---|---|---|
| `on_primary` | `#2B1A0B` | 5.32 di orange |
| `text_muted` | `#6B4A2B` | 6.07 di cream |
| `secondary_text` | `#4B602B` | 5.33 di cream |
| `border` | `#8A6A48` | 3.78 di cream |
| `focus` | `#A35F0E` | 3.81 di cream |
| `surface` | `#FAF4EA` | Brown tetap di atas 8.5 |

### Referensi desain

Halaman publik [Ruixen Moon Chat](https://21st.dev/@ruixen.ui/components/ruixen-moon-chat.md) hanya berisi ringkasan dengan lisensi "unknown", dan belum tentu sama dengan file milik pemilik. Yang dipakai hanya pola umumnya: greeting tengah, composer auto-resize di bawah tengah, chip di bawahnya. Kode dan gambar bulannya tidak disalin. Depth memakai cincin datar dari bentuk logo Kaelo.

### Konflik dengan PRD

| Permintaan | PRD | Rekomendasi |
|---|---|---|
| Copy Inggris | FR-18: antarmuka Indonesia | Indonesia |
| "Ask anything", dokumen, attachment | §3.2, §8.4: hanya OBS, tanpa dokumen pribadi | Tampilkan nonaktif dengan alasan, copy tidak overclaim |
| Bagikan satu layar penuh | §5, §11: hanya jendela pilihan | Jendela saja |
| History | §3.2 tanpa database, §11 tanpa simpan default | Di memori selama aplikasi terbuka |
| Light theme dan palette final | D-005: ikut Windows, aksen teal | Prompt terbaru menang. High Contrast dipertahankan |
| Dialog pilih jendela | Enumerasi jendela adalah CP3 | Pilihan simulasi berlabel demo |

### Fungsi quick action di CP2-R

| Aksi | Fungsi |
|---|---|
| Guide me on screen | Consent demo, lalu Compact Guidance |
| Learn something new | Isi contoh tujuan OBS ke composer, fokus ke composer |
| Fix a problem | Isi kerangka pesan masalah OBS ke composer |
| Explore a workflow | Tampilkan alur "Tambah webcam ke OBS" di percakapan |
| Understand a document | Nonaktif: di luar scope MVP |
| Explain what I'm seeing | Nonaktif sampai CP3 dan CP5 |

## Keputusan

| ID | Pertanyaan | Rekomendasi | Jawaban |
|---|---|---|---|
| K1 | CP2 tidak ada | Bangun CP2 minimal sesuai PRD sebelum R.2, kecuali pemilik punya kodenya di tempat lain | Disetujui |
| K2 | File referensi tidak ada | Pakai arah mockup, sesuaikan jika file dikirim | Disetujui |
| K3 | Bahasa | Indonesia | Disetujui |
| K4 | Scope yang bentrok dengan PRD | Ikuti kolom rekomendasi tabel konflik | Disetujui |
| K5 | Expand saat panduan berjalan | Otomatis Jeda dan bersihkan highlight, karena main menutupi OBS. "Kembali ke panduan" melanjutkan | Disetujui |

## Rencana bertahap

Setiap tahap diuji, dilaporkan, dan dicatat di sini sebelum tahap berikutnya.

### CP2-R.1: Audit

- **Tujuan:** tahu kondisi nyata sebelum redesign.
- **File:** dokumen ini, `docs/design/cp2r-direction.png`, `docs/CHECKPOINTS.md`.
- **Implementasi:** audit Git dan file, probe lifecycle, overlay, kontras, dan mockup.
- **Pengujian:** 115 test lulus, probe dijalankan di Windows 11 skala 150%.
- **Acceptance:** yang ada, yang hilang, risiko, dan rencana terdokumentasi.
- **Hasil:** selesai. K1 sampai K5 terbuka.

### CP2: Visual Overlay (prasyarat yang belum ada)

- **Tujuan:** fondasi highlight click-through.
- **File:** `ui/overlay_window.py`, `ui/overlay_demo.py`, `main.py`, `ui/assistant_window.py`, `ui/widgets.py`, `ui/theme.py`, test terkait.
- **Implementasi:** `show_highlight(rect, label)`, `clear_highlight()`, area contoh berlabel DEBUG, Esc di panel membersihkan.
- **Pengujian:** style Win32, hit test, fokus, klik fisik oleh pemilik.
- **Acceptance:** klik dan scroll tembus, panel tetap bisa diklik, tidak ada di taskbar.
- **Hasil:** PARTIAL. Uji otomatis selesai, klik fisik menunggu pemilik. Bukti di `docs/CHECKPOINTS.md`.

### CP2-R.2: Design System

- **Tujuan:** satu sumber token untuk kedua mode.
- **File:** `ui/theme.py`, `ui/widgets.py`, `docs/DESIGN.md`, test terkait.
- **Implementasi:** warna, tipografi, jarak, radius, shadow, state komponen, perbaikan B1 dan B2.
- **Pengujian:** kontras tiap pasangan, hover, fokus, disabled, regression B1 dan B2.
- **Acceptance:** palette benar, tidak ada hex di komponen.
- **File tambahan:** `main.py`, `ui/assistant_window.py`, `assets/icons/chevron-down.svg`.
- **Hasil:** selesai, 225 test lulus.
  - Token, lima variant tombol dengan lima state, style composer, bubble, progress, dan error.
  - B1 (status screen reader) dan B2 (wrap kata panjang) diperbaiki.
  - B4 dari screenshot CP2 (ikon taskbar Python) diperbaiki.
  - QA visual menemukan placeholder pucat dan garis High Contrast hilang. Keduanya diperbaiki.
- **Belum selesai:** tampilan di jendela asli, ikon di taskbar asli, High Contrast Windows asli, dan screen reader belum dicek manual. Teks dropdown nonaktif di High Contrast hanya dibedakan dengan garis putus-putus.

### CP2-R.3: Main Window

- **Tujuan:** home dan percakapan dalam satu jendela.
- **File:** `ui/main_window.py`, `ui/composer.py`, `ui/conversation_view.py`, `tutor/session.py`, test terkait.
- **Implementasi:** greeting, composer auto-resize, chip reflow, History, Settings, state percakapan.
- **Pengujian:** Enter, Shift+Enter, IME, empty, loading, disabled, teks panjang, 911x432.
- **Acceptance:** greeting berganti percakapan tanpa window baru, balasan jelas simulasi.
- **File tambahan:** `ui/orb_motion.py`, `ui/orb_painter.py`, `ui/orb_view.py`, `ui/main_layout.py`, `ui/quick_actions.py`, `ui/info_pages.py`, `ui/icons.py`, `ui/title_bar.py`, `tutor/demo_replies.py`, `assets/icons/check.svg`.
- **Perubahan di tengah tahap:** pemilik mengirim gambar referensi baru. Tema menjadi Ember dan bola menjadi Kaelo (D-010).
- **Hasil:** selesai, 461 test lulus.
  - Home, percakapan, Riwayat, Pengaturan, empat ekspresi, dan transisi bola.
  - QA menemukan dan memperbaiki teks di halo terang, checkbox tak terlihat, dan animasi 72% satu core (menjadi 26,5%).
- **Belum selesai:** Pandu aku di layar masih nonaktif sampai R.5. Jendela asli, kehalusan di layar asli, IME asli, screen reader, dan beban GPU komposisi belum dicek. Teks pesan belum bisa diseleksi atau disalin. Menu klik kanan composer masih Inggris dari Qt.

### CP2-R.4: Compact Window

- **Tujuan:** mini-chat 340 px di kanan layar.
- **File:** `ui/compact_window.py` (dari `AssistantWindow`), test terkait.
- **Implementasi:** instruksi, progress simulasi, input singkat, Jeda/Lanjutkan, Perbesar, Akhiri, drag, perbaikan B3.
- **Pengujian:** ukuran, drag, keyboard, topmost, layar kecil.
- **Acceptance:** bisa dioperasikan penuh dan tidak click-through.
- **File tambahan:** `main.py`, `ui/overlay_demo.py`, `ui/composer.py`, `ui/conversation_view.py`, `ui/widgets.py`, `ui/theme.py`, `tutor/demo_replies.py`.
- **Hasil:** selesai, 592 test lulus. Keputusan ada di D-011, bukti di `docs/CHECKPOINTS.md`.
  - `AssistantWindow` digantikan `CompactWindow`. `--debug-overlay` sekarang membuka compact window.
  - B3 diperbaiki: ukuran layar menang atas ukuran minimum.
  - QA menemukan dan memperbaiki track progress High Contrast, bentuk badge, error di sudut composer, tombol bertindihan di layar sangat pendek, dan satu regresi composer main window.
- **Belum selesai:** Perbesar baru mengirim signal, tersambung di R.5. Drag, topmost, fokus, dan taskbar di jendela yang tampil belum dicek manual.

### CP2-R.5: Window State Integration

- **Tujuan:** Main → Guidance → Main tanpa kehilangan state.
- **File:** `main.py`, `tutor/controller.py`, `ui/window_coordinator.py`, `ui/consent_dialog.py`, test terkait.
- **Implementasi:** state machine mock, consent demo, sambungan overlay, aturan lifecycle di atas.
- **Pengujian:** tolak izin, Jeda, Expand, End, kedua tombol X, 100 kali pindah mode.
- **Acceptance:** tidak pernah nol atau dua window utama, highlight selalu bersih saat berhenti, percakapan utuh.
- **Titipan R.4:**
  - Compact hanya meminta lewat `pause_requested`, `resume_requested`, `expand_requested`, `end_requested`. Controller menjawab lewat `set_step` dan `set_paused`.
  - `end_requested` juga terkirim saat `app.quit()`. Coordinator jangan memunculkan main ketika aplikasi sedang keluar.
  - Main window mengumumkan balasan ke screen reader walau tersembunyi. Batasi supaya tidak terbaca dua kali.
  - `OverlayDemo` adalah pengganti controller khusus DEBUG, jangan dipakai jalur utama.
- **File tambahan:** `ui/main_window.py`, `ui/compact_window.py`, `ui/quick_actions.py`, `ui/theme.py`, `ui/overlay_demo.py`.
- **Hasil:** selesai, 809 test lulus. Keputusan ada di D-012, bukti di `docs/CHECKPOINTS.md`.
  - Pandu aku di layar aktif: consent demo, compact, Jeda, Perbesar, Kembali ke panduan, Akhiri.
  - Semua titipan R.4 selesai.
  - QA menemukan dan memperbaiki: centang izin tak terlihat di High Contrast, Enter menekan Batal, fokus tersembunyi di dialog pendek, label DEMO tertutup compact di layar 683 px, dan langkah pertama tidak diumumkan ke screen reader.
- **Belum selesai:** panduan berhenti di langkah 1 dari 6 sampai CP4. Perpindahan fokus, topmost, dan logoff Windows di jendela asli belum dicek manual.

### CP2-R.6: Testing & Visual QA

- **Tujuan:** bukti siap lanjut CP3.
- **File:** `docs/TESTING.md`, dokumen ini.
- **Implementasi:** hanya perbaikan hasil QA.
- **Pengujian:** seluruh daftar CP2-R.6, 1366x768 dan 1920x1080, skala 125% dan 150%, screenshot jendela Kaelo saja.
- **Acceptance:** tiap hasil berlabel PASS, FAIL, BLOCKED, atau NOT TESTED. Cek manual pemilik selesai.
- **File tambahan:** `ui/compact_window.py`, `ui/orb_painter.py`, `ui/widgets.py`, `ui/theme.py`, `tools/qa/`, test terkait.
- **Hasil:** uji otomatis selesai, 839 test lulus. Bukti di `docs/TESTING.md`.
  - Uji jendela asli lewat `SendInput`: 88 dari 88, termasuk klik tembus ke proses lain dan 10 siklus pindah mode.
  - Matriks tiga resolusi, tiga skala, dua tema: 252 dari 252.
  - Tiga isu R.4 diperbaiki: gelembung dan avatar di High Contrast, compact keluar layar saat resolusi berubah.
- **Belum selesai:** cek manual pemilik, termasuk mouse fisik di atas OBS dan High Contrast Windows asli. Resolusi dan skala 125% asli, screen reader, logoff, dan monitor kedua belum diuji.

Setelah itu roadmap kembali ke **CP3: Screen Capture**.
