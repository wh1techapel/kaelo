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

## D-006: Revisi desain CP1 dengan UI UX Pro Max

- **Tanggal:** 22 November 2026
- **Dasar:** permintaan pemilik untuk mendesain aplikasi dengan skill UI UX Pro Max.
- **Keputusan:** susunan dan identitas D-005 dipertahankan. Langkah sekarang diberi motif sudut bidik, hierarki tombol diperjelas, dan ada mode ringkas untuk layar pendek. Aturan lengkap ada di `docs/DESIGN.md`.
- **Tidak diikuti dari hasil skill:** pola landing page, Google Fonts, animasi scroll, dan palet terracotta, karena tidak cocok untuk panel desktop kecil.

## D-007: Keputusan CP2-R

- **Tanggal:** 22 November 2026
- **Dasar:** pemilik menjawab "Gas rekomendasi" untuk K1 sampai K5 di `docs/CP2-R.md`.
- **K1:** CP2 minimal dibangun sebelum R.2, karena ternyata belum ada.
- **K2:** arah mockup dipakai sampai file referensi dikirim.
- **K3:** antarmuka berbahasa Indonesia. Headline dan quick action Inggris dari prompt diterjemahkan.
- **K4:** dokumen dan attachment nonaktif, share hanya jendela, History hanya di memori.
- **K5:** Expand otomatis Jeda dan membersihkan highlight.
- **Menggantikan:** tema D-005 saat R.2 dikerjakan (light dengan palette baru, High Contrast dipertahankan).

## D-008: Teknik overlay dan lifecycle window

- **Tanggal:** 22 November 2026
- **Ukuran overlay:** hanya sebesar highlight. Jendela topmost selayar bisa dianggap fullscreen oleh Windows.
- **Koordinat:** `show_highlight` menerima logical pixel global Qt. Konversi dari piksel fisik hanya di `screen/coordinates.py` (CP6).
- **Teardown:** setiap window top-level dihancurkan eksplisit di `main()` sebelum return. Tanpa ini Kaelo pernah crash `0xC0000005` sekitar 40% saat ditutup.
- **Koneksi signal:** pakai signal ke signal atau bound method. Hindari lambda yang memegang `self`.

## D-009: Design system CP2-R.2

- **Tanggal:** 22 November 2026
- **Tema:** light dengan palette final. Color scheme Qt dipaksa Light supaya title bar ikut terang saat Windows gelap. High Contrast tidak dipaksa.
- **Turunan warna:** ditambah karena orange dan olive asli gagal kontras untuk teks dan fokus. Empat warna utama tidak diubah.
- **Wrap teks:** `TextLabel` menghitung layout sendiri dengan QTextLayout, karena QLabel tidak bisa memecah kata panjang.
- **Shadow:** dilukis sendiri, karena Qt Style Sheets tidak punya box-shadow.
- **Taskbar:** AppUserModelID `Kaelo.VisualTutor`. Packaging CP10 harus memakai ID yang sama di shortcut.

## D-010: Tema Ember dan Kaelo si bola

- **Tanggal:** 22 November 2026
- **Dasar:** gambar referensi dari pemilik saat R.3, dengan pesan bahwa bola orange adalah Kaelo dan harus smooth, fluid, menarik.
- **Menggantikan:** tema light D-009, arah mockup cream K2, larangan glow di design system lama, dan logo cincin.
- **Tetap:** empat warna brand, copy Indonesia (K3), fitur yang belum ada tampil nonaktif (K4).
- **Render:** QPainter murni, bukan OpenGL. Tidak membangunkan GPU diskrit saat OBS bekerja dan bisa diuji offscreen.
- **Title bar:** asli Windows, diwarnai lewat DWM. Beda kecil dari gambar (logo dan nama lebih kecil), ditukar dengan Snap Layouts dan aksesibilitas bawaan.
- **Privasi:** lirikan hanya memakai event mouse milik jendela Kaelo. Tanpa hook dan tanpa membaca posisi kursor global.
- **Main window:** `python -m kaelo.main`. Panel CP1 pindah ke `--debug-overlay` sampai menjadi compact window di R.4.

## D-011: Compact window

- **Tanggal:** 22 November 2026
- **Dasar:** scope CP2-R.4 yang disetujui dan perintah "Lanjutkan R.4". Rincian di bawah dipilih saat implementasi dan masih bisa direvisi saat review.
- **Menggantikan:** panel CP1 (D-005, D-006). Input tujuan ada di main window, pilihan jendela dan consent menyusul di R.5.
- **Jendela:** title bar asli, selalu di atas, lebar 340 (300 sampai 480), tanpa Maximize supaya tidak menutup OBS. Baris status juga bisa dipakai untuk drag.
- **State:** window hanya meminta lewat signal dan tidak mengubah state sendiri. X dan Akhiri panduan satu jalur.
- **Esc dan minimize:** berarti Jeda, bukan Akhiri, supaya bisa dilanjutkan.
- **Mini-chat:** hanya pertanyaan terakhir dan jawabannya, supaya langkah tidak tenggelam. Riwayat tetap utuh di session.

## D-012: State panduan dan perpindahan window

- **Tanggal:** 22 November 2026
- **Dasar:** scope CP2-R.5 yang disetujui (K1 sampai K5) dan perintah "Lanjut R.5". Rincian di bawah disetujui pemilik saat R.6, 22 November 2026.
- **Pembagian:** `tutor/controller.py` satu-satunya pemilik state. `ui/window_coordinator.py` satu-satunya yang menampilkan, menyembunyikan, dan mengakhiri aplikasi. Window hanya meminta lewat signal.
- **State:** lima state PRD §6.3 yang sudah punya perilaku. Sisanya ditambahkan bersama fiturnya di CP3 sampai CP8.
- **Izin:** per sesi, tidak pernah tercentang otomatis, hangus saat Akhiri. Kembali dari Perbesar tidak meminta izin lagi karena sesinya sama.
- **Perbesar:** selalu Jeda (K5). Kembali ke panduan langsung melanjutkan. Akhiri juga tersedia di main.
- **Posisi compact:** sesi baru di tepi kanan layar main. Setelah Perbesar, posisi hasil drag dipertahankan.
- **Keluar:** `quitOnLastWindowClosed` mati. Ctrl+C lewat `shutdown`, dan `lastWindowClosed` menjadi pengaman supaya tidak ada proses tanpa UI.
- **Batas demo:** hanya langkah 1 dengan kotak berlabel DEMO. Perpindahan langkah tetap milik CP4.

## D-013: Jendela target dan capture

- **Tanggal:** 22 November 2026
- **Dasar:** jawaban pemilik saat perencanaan CP3 dan perintah "Lanjut CP3".
- **Menggantikan:** PRD bagian Prinsip teknis ("sembunyikan highlight sesaat selama capture") dan CP3 poin 3, serta pilihan jendela simulasi di D-012.
- **Daftar jendela:** hanya jendela proses `obs64.exe` yang dibaca judulnya. Judul aplikasi lain tidak pernah dibaca. Tanpa OBS, panduan tidak bisa dimulai.
- **Capture:** MSS mengambil wilayah jendela OBS dalam piksel fisik. Jendela Kaelo yang terlihat diberi `WDA_EXCLUDEFROMCAPTURE` hanya selama gambar diambil, lalu dikembalikan. Kaelo tetap terlihat di rekaman layar pengguna dan highlight tidak berkedip. Butuh Windows 10 2004 atau lebih baru; kalau gagal, capture ditolak.
- **Tertutup jendela lain:** MSS mengambil apa yang tampil, jadi capture ditolak bila ada jendela proses lain di atas OBS. Menu dan dialog OBS sendiri boleh. Jendela tembus klik (overlay seperti NVIDIA) dan potongan setipis 4 px (sisa taskbar auto-hide) tidak dihitung.
- **Penyimpanan:** gambar hanya di memori, dibuang saat panduan diakhiri. Tidak ada log judul atau isi gambar.
- **UI:** tombol Ambil contoh layar dan preview ada di compact. Izin kirim ke AI tampil tapi nonaktif sampai CP5.
- **Pengecualian urutan:** CP3 dimulai sebelum cek manual CP2-R atas persetujuan pemilik. Cek itu tetap wajib sebelum CP5.

## D-014: Kaelo untuk aplikasi apa pun

- **Tanggal:** 22 November 2026
- **Dasar:** koreksi arah dari pemilik setelah CP3: Kaelo adalah AI pemandu kebingungan pengguna di aplikasi apa pun, dengan melihat layar dan memberi tanda di sana. Pemilik menyetujui keempat rekomendasi teknis.
- **Menggantikan:** PRD §1 keputusan 3 ("satu use case penuh: OBS") dan §3.2 bagian yang membatasi ke OBS, serta daftar jendela khusus OBS di D-013.
- **Cakupan:** pengguna memilih jendela aplikasi apa pun dan mengetik tujuannya sendiri. OBS tambah webcam tetap dipakai sebagai skenario uji, bukan batas produk.
- **Pilih jendela:** daftar semua jendela aplikasi yang terbuka, seperti memilih layar di aplikasi rapat. Judul hanya dibaca di komputer pengguna, tidak dikirim dan tidak di-log. Jendela Kaelo sendiri tidak ikut.
- **Aplikasi sensitif:** tetap boleh dibantu. Dialog izin memberi peringatan bahwa isi jendela nanti bisa dikirim ke AI. Kaelo tidak pernah meminta password atau kode OTP (PRD §8.4).
- **CP4:** menjadi Kaelo umum: pilih jendela apa pun, tujuan dari ketikan, langkah tiruan berlabel DEMO dengan Lanjut, Kembali, Ulangi, Selesai, dan teks yang tidak lagi menyebut OBS sebagai satu-satunya target. Prioritas pemilik: compact window disamakan karakternya dengan beranda.
- **Prioritas:** aplikasi jadi dulu, API belakangan. Gemini masuk CP5 dan suara ElevenLabs sesudah MVP.
- **Tetap:** pengecualian capture sesaat, penolakan bila jendela tertutup aplikasi lain, gambar hanya di memori (D-013).

## D-015: Gemini Vision (CP5)

- **Tanggal:** 22 November 2026
- **Dasar:** jawaban pemilik sebelum CP5: usia 18+, model `gemini-3.5-flash-lite`, CP5 dikerjakan sebelum cek mouse fisik CP2-R. Pemilik sempat memilih paket berbayar, lalu menyatakan masih memakai paket gratis saat uji.
- **Library:** `google-genai` 3.3.0 (rilis 3.6.1 baru 3 hari, D-004). Panggilan lewat `models.generate_content` dengan `response_json_schema`, satu percobaan tanpa coba ulang otomatis, batas waktu 30 detik.
- **Yang dikirim:** gambar jendela pilihan (diperkecil maksimal 1600 px, JPEG, hanya di memori), tujuan dari chat, nama proses aplikasi, nomor langkah, alasan permintaan, dan maksimal 5 instruksi sebelumnya. Judul jendela tidak dikirim.
- **Kotak:** Gemini menjawab `box_2d` = [atas, kiri, bawah, kanan] 0..1000, diubah ke format Kaelo. Kotak tidak masuk akal dibuang dan langkahnya menjadi `uncertain` tanpa highlight. `complete` tanpa bukti menjadi `verify`.
- **Alur:** controller punya state ANALYZING dan ERROR. Tombol AI: Sudah kuklik, Periksa lagi. Kembali hanya untuk mock. Worker latar membuang jawaban setelah Akhiri.
- **Biaya:** maksimal 20 permintaan per sesi (`KAELO_MAX_AI_REQUESTS`). Setelah itu pengguna yang memutuskan lanjut.
- **Paket gratis:** Kaelo tidak bisa memeriksa paket API. `GEMINI_PAID` di `.env` dinyatakan pemilik, default false. Selama false, dialog izin memperingatkan bahwa Google boleh memakai gambar untuk melatih AI dan petugasnya bisa melihatnya.
- **Mock:** tetap ada untuk test dan bila key kosong, dengan alasan tertulis di Pengaturan. Test dan alat uji jendela selalu memaksa mock, apa pun isi `.env`.
- **Chat:** belum memakai AI. Saat Gemini aktif, chat mengarahkan ke panduan di layar.

## D-016: Mode otomatis dan pelacakan jendela

- **Tanggal:** 22 November 2026
- **Dasar:** uji Gemini pertama oleh pemilik (mute dan deafen di Discord) dan persetujuan "Setuju semua" atas prioritas P0 sampai P3.
- **Menggantikan:** FR-03 "izin per sesi" dan PRD §11.1 setelah CP6.5 selesai: izin diminta sekali saat Kaelo pertama dibuka. Sampai CP6.5, dialog izin per sesi tetap ada.
- **Pengaman izin sekali (CP6.5):** Kaelo hanya melihat aplikasi yang disebut, tidak pernah seluruh layar. Tanda "Kaelo melihat ..." selalu terlihat. Ada daftar aplikasi yang tidak pernah dilihat (pengelola password, bank). Izin bisa dicabut di Pengaturan.
- **Aplikasi belum terbuka:** Kaelo memintamu membukanya. Kaelo tidak membuka aplikasi sendiri.
- **CP6 (sudah dibuat):** Kaelo membawa jendela target ke depan sebelum melihatnya. TargetWatcher memeriksa jendela itu sekitar 7 kali per detik selama sesi, tanpa gambar dan tanpa AI. Highlight ikut bergeser, tersembunyi saat pengguna di aplikasi lain, dan compact mengecil menjadi bola Kaelo. Klik bola untuk kembali. Highlight menjadi elips bercahaya yang melingkari tombol.
- **Batas Windows:** Kaelo hanya boleh memindah fokus tepat setelah pengguna memakai Kaelo. Jika Windows menolak, gambar yang tertutup ditolak dengan pesan seperti sebelumnya.


## D-017: Revisi setelah uji pemilik (R.1 sampai R.4)

- **Tanggal:** 23 November 2026
- **Dasar:** revisi pemilik (bug lingkaran pause Spotify, indikator berpikir, compact terlalu ramai, mode otomatis) dan jawaban atas empat pertanyaan: kata bergilir plus tahap nyata, izin sekali di awal, tombol Sudah kuklik tetap sampai CP7. Pemilik meminta keempatnya dikerjakan langsung dan ditinjau sesudahnya.
- **R.1 lingkaran:** salah pilih tombol tidak bisa diulang dengan tujuan pause yang sama (20 jawaban valid, semua menandai tombol yang benar). Koordinat konsisten, jadi perbaikannya di keputusan model:
  - Aturan prompt: pilih kontrol utama yang paling langsung, jangan tombol sekunder yang mirip (now playing, mini player, antrean), label dan instruksi harus menyebut elemen yang sama beserta letaknya, baca keadaan dari ikon toggle, dan jangan pindah ke kontrol lain bila klik tidak terlihat berhasil.
  - `GEMINI_THINKING`, bawaan `low`. Bawaan model flash-lite adalah `minimal`. Dengan `low` hasilnya sama tepat dan waktunya stabil sekitar 2 detik.
  - **Menggantikan D-015 "tanpa coba ulang otomatis"** khusus untuk error server: diulang sekali setelah 1,5 detik. Saat uji, Gemini sering menjawab 503 "high demand". Kuota, key, timeout, dan jaringan tetap tidak diulang.
  - Jendela yang lebih lebar 1 sampai 4 px dari monitor (Spotify) dipotong ke monitor, bukan ditolak sebagai di luar layar.
  - UI Automation (FR-20) ditunda. Uji tidak menunjukkan masalah posisi kotak, jadi belum sepadan dengan dependensi baru.
- **R.2:** indikator berpikir, aturan lengkap di `docs/DESIGN.md`. Pengecualian aturan gerak D-010: indikator dan bola compact boleh bergerak saat compact tidak aktif, hanya selama berpikir.
- **R.3:** compact hanya menampilkan yang dibaca saat panduan. Aturan di `docs/DESIGN.md`.
- **R.4 (CP6.5 bagian izin dan chat):**
  - Izin sekali, disimpan di `%APPDATA%\Kaelo\consent.json` berisi versi, jenis (`demo`, `ai:free`, `ai:paid`), dan tanggal. Tanpa tujuan, judul, atau gambar. Pindah paket atau versi izin berubah berarti bertanya lagi. Bisa dicabut di Pengaturan. **Ini penulisan disk pertama Kaelo**, hanya untuk izin.
  - Mode AI: pesan di chat adalah tujuan. Aplikasinya ditebak di komputer ini dari nama proses, singkatan (dc, wa), dan judul jendela browser untuk situs (YouTube). Tidak ada yang dikirim ke AI untuk menebak.
  - Yakin satu aplikasi: langsung mulai. Ragu: dialog pemilih dengan tebakan terpilih. Aplikasi disebut tapi tertutup: Kaelo memintamu membukanya dan menunggu sampai 90 detik. Kaelo tetap tidak membuka aplikasi sendiri.
  - Tidak pernah dilihat: pengelola password, dialog UAC, layar kunci. Tidak muncul di daftar dan permintaannya ditolak di chat.
  - Mode demo tetap memakai tombol Pandu aku di layar dan balasan simulasi.
- **Belum:** pertanyaan lanjutan lewat AI dan maju sendiri setelah klik (CP7).


## D-018: Lanjut sendiri setelah klik (CP7)

- **Tanggal:** 23 November 2026
- **Dasar:** jawaban pemilik sebelum CP7: pemicu "layar berubah dan ada input", 1 permintaan otomatis per langkah, pemilik ingin Kaelo mendeteksi klik sendiri. Chat yang dijawab AI ditunda.
- **Cara kerja:** selama menunggu klik, saat pengguna di aplikasi target atau di jendela Kaelo dan jendela target terlihat utuh, Kaelo memotret jendelanya sekitar sekali per detik di thread latar. Gambar diperkecil ke 320 px, dibandingkan per sel grid 32 x 18, lalu dibuang. Tidak ada yang dikirim dari sini.
- **Perubahan yang dihitung:**
  - Sel berubah bila piksel kuatnya (teks, ikon) lebih dari 4%, atau lebih dari separuh pikselnya berubah sedang (menu atau panel gelap). Hover tipis tidak dihitung.
  - Kotak target langkah dibandingkan dengan resolusi lebih tinggi (area fokus), karena ikon kecil seperti play menjadi pause tidak terlihat di grid.
  - Bagian yang beranimasi diabaikan: tiap sampel dua gambar berjarak 200 ms, dan sel yang berubah di antaranya atau di antara sampel dianggap hidup. Jeda sampel diacak 750 sampai 1250 ms supaya animasi berperiode pas tidak lolos.
  - Compact dan bola Kaelo ditutup dari perbandingan. Lingkaran tidak, karena diam selama menunggu dan hasil klik sering muncul di dekatnya. Kaelo tidak dikecualikan dari gambar, jadi tidak ada kedipan.
  - Perubahan harus mulai paling lama 3 detik setelah input pengguna (dihitung sesudah gambar diambil), dan bertahan sama di dua perbandingan. Perubahan tanpa input menjadi gambar awal yang baru.
- **Input:** hanya `GetLastInputInfo`, yaitu waktu input terakhir di sesi Windows ini. Tanpa hook, tanpa isi tombol, tanpa posisi kursor. **Menambah D-010**, yang sebelumnya hanya memakai event mouse milik jendela Kaelo. Tetap memenuhi NFR-05.
- **Batas biaya:** 1 permintaan otomatis per instruksi. Bila Gemini memberi instruksi yang sama (misalnya yang terlihat hanya tooltip), Kaelo menunggu Sudah kuklik atau Periksa lagi. Batas 20 permintaan per sesi tetap berlaku.
- **Tombol:** Sudah kuklik menjadi cadangan (`SECONDARY`) dengan kalimat "Klik saja di Spotify. Kaelo lanjut sendiri." Saat jatah otomatis habis, tombol kembali utama.
- **Izin:** teks izin menyebut pemeriksaan tiap detik dan pengiriman saat tampilan berubah. `CONSENT_VERSION` naik ke 2, jadi izin lama ditanyakan sekali lagi. Pengaturan punya sakelar "Lanjut sendiri setelah kamu klik".
- **Demo:** tidak lanjut sendiri, karena langkah demo tidak membaca layar.
- **Belum:** pertanyaan di Tanya Kaelo dijawab AI (checkpoint sendiri). Tombol "Tidak ketemu" (PRD §6.3) belum ada, Periksa lagi masih dipakai.


## D-019: Tanya Kaelo dan CP8 (verifikasi dan pemulihan)

- **Tanggal:** 23 November 2026
- **Dasar:** jawaban pemilik: jawaban berupa teks dan boleh menunjuk, izin tidak ditanyakan ulang untuk pertanyaan, verifikasi lewat tombol Ya dan Belum, CP7 di-commit dulu.
- **Tanya Kaelo:**
  - Pertanyaan di compact dikirim ke Gemini bersama gambar jendela yang sama, tujuan, instruksi sekarang, dan dua tanya-jawab sebelumnya. Jawaban paling 300 karakter.
  - Bila pertanyaannya soal letak, Gemini memberi kotak. Lingkaran langkah ini pindah ke sana dengan label "Ini: ...", dan pengawas perubahan CP7 mulai lagi dengan area fokus baru.
  - Memakai jatah 20 permintaan per sesi yang sama. Ditolak dengan sopan saat Kaelo sedang berpikir. Bila langkah berikutnya diminta saat jawaban belum datang, jawabannya dibatalkan.
  - Teks pertanyaan tidak masuk log. Izin tidak ditanyakan ulang (pilihan pemilik), teks Pengaturan menyebutnya.
  - Mode demo tetap memakai balasan simulasi. Mode AI berlabel "Kaelo", bukan "Kaelo (simulasi)".
- **CP8 (umum, bukan khusus OBS, sesuai D-014):**
  - Langkah `verify`: tombol menjadi **Ya, berhasil** (`PRIMARY`) dan **Belum**. Ya menyelesaikan panduan dengan tanda "kamu yang memastikan". Belum meminta Gemini mencari yang masih kurang (`Feedback.NOT_DONE`). Tidak ada pengawasan klik selama menunggu jawaban ini.
  - **Tidak ketemu** (PRD §6.3) di langkah AI meminta cara lain atau letak yang lebih jelas (`Feedback.NOT_FOUND`), tanpa pindah nomor langkah.
  - Langkah `blocked`: tanpa lingkaran, pemberitahuan tertahan, tanpa pengawasan klik.
  - Instruksi yang sama 3 kali berturut-turut: saran memakai Tanya Kaelo atau Tidak ketemu.
  - Aturan prompt baru: kembalikan pengguna bila salah membuka menu atau dialog, jelaskan pesan error yang terlihat, dan jangan mengulang langkah yang jelas sudah selesai.
  - Ringkasan di chat menyebut hasil: berhasil (dengan bukti yang terlihat), dipastikan pengguna, tertahan (dengan alasan), atau berhenti.
- **Tidak dikerjakan:** pemulihan khusus webcam OBS dari PRD CP8 (sumber duplikat, preview hitam). Aturan umum di atas yang menanganinya lewat Gemini.


## D-020: Privasi, keandalan, dan biaya (CP9)

- **Tanggal:** 23 November 2026
- **Dasar:** jawaban pemilik: layar sensitif cukup diperingatkan, pemakaian AI hanya di memori, uji manual dijalankan pemilik dari daftar yang disiapkan.
- **Audit permanen (`tests/test_audit.py`):** test gagal bila kode sumber memakai hook atau input global, mengklik atau mengetik, menjalankan proses, `eval`/`exec`, jaringan selain `google-genai`, pickle, menulis file selain `consent_store.py`, menyimpan gambar selain ke memori, memasukkan isi pengguna ke log, atau merender teks sebagai HTML.
- **Layar sensitif (PRD §11.6):** judul jendela target dibaca lokal sekitar 7 kali per detik (tidak dikirim, tidak di-log). Bila tampak login, password, OTP, atau pembayaran, compact memperingatkan sekali. Panduan tetap berjalan. README meminta pengguna menekan Jeda sendiri, karena banyak aplikasi tidak mengubah judulnya.
- **Pemakaian:** ringkasan sesi menyebut jumlah permintaan AI. Pengaturan > Pemakaian AI menghitung sejak Kaelo dibuka, dengan perkiraan Rp25 per permintaan pada paket berbayar, atau catatan batas dan pelatihan pada paket gratis. Tidak ada file baru.
- **Keandalan:** Stop saat berpikir atau menjawab membuang jawaban yang terlambat, Jeda menghentikan pengambilan gambar dan pengiriman, dan setiap jenis error menyisakan Coba lagi. Semua diuji di `tests/test_reliability.py`.

## D-021: macOS untuk iMac (M1)

- **Tanggal:** 24 November 2026
- **Dasar:** rencana M1 sampai M4 dari pemilik dan jawabannya: iMac memakai macOS 13 Ventura, aplikasi dibawa ke depan tanpa izin Accessibility, title bar selalu gelap.
- **Menggantikan:** non-goal "Cross-platform macOS" di PRD §3.2. Windows tetap platform utama.
- **Target:** macOS 13 Ventura atau lebih baru, Python 3.14. Di Mac dipakai PySide6-Essentials 6.11.3, karena Qt 6.12 butuh macOS 14. Windows tetap 6.12.0. pyobjc 12.2.2 (Cocoa, Quartz) hanya terpasang di Mac.
- **Struktur:** tipe bersama di `screen/windows.py`, Win32 di `screen/win32.py`, macOS di `screen/mac.py`, dipilih `screen/platform.py`. Grabber kini menerima ID jendela target.
- **Satuan Mac:** point layar global, `WindowState.scale` = 1, dan gambar diambil pada resolusi nominal (1 piksel per point). Gemini menerima paling besar 1600 px per sisi, jadi detail Retina tidak hilang berarti.
- **Capture Mac:** satu jendela lewat `CGWindowListCreateImage` (masih tersedia di macOS 13). Jendela Kaelo dan overlay tidak ikut, jadi tidak perlu disembunyikan. Tanpa izin Screen Recording capture ditolak, bukan mengirim gambar kosong.
- **Identitas aplikasi:** bundle ID huruf kecil, dipetakan ke kunci yang sama dengan Windows (`com.spotify.client` menjadi `spotify`). Aplikasi privat Mac: Keychain Access, Passwords, SecurityAgent, loginwindow, dan pengelola password versi Mac.
- **Ke depan:** aplikasinya yang diaktifkan, bukan satu jendela (tanpa Accessibility). macOS 14+ memakai aktivasi kooperatif. Jendela diperkecil, disembunyikan, dan di Space lain sama-sama `HIDDEN`.
- **Title bar:** tampilan gelap (darkAqua) untuk seluruh aplikasi, kembali ke sistem saat High Contrast.
- **File izin (M4):** `~/Library/Application Support/Kaelo/consent.json`, lokasi data aplikasi yang lazim di Mac.
- **Qt 6.11:** belum punya preferensi gerak (`motionPreference`, Qt 6.12). `theme.motion_allowed` membacanya bila ada. Di Mac hanya pengaturan animasi Kaelo sendiri yang berlaku. Ditemukan CI pertama (M3).
- **Belum diuji di Mac:** semua panggilan pyobjc. Logikanya diuji di Windows dengan data tiruan (`tests/test_mac_screen.py`). Uji di Mac masuk M3 (CI) dan M4 (iMac).
- **Sumber:** [Qt 6.12 macOS](https://doc.qt.io/qt-6.12/macos.html), [Qt 6.11 macOS](https://doc.qt.io/qt-6.11/macos.html), [PyObjC](https://pyobjc.readthedocs.io/en/latest/supported-platforms.html), [aktivasi kooperatif](https://developer.apple.com/documentation/appkit/passing-control-from-one-app-to-another-with-cooperative-activation), [sharing-none di macOS 15.4](https://developer.apple.com/forums/thread/792152).

## D-022: Izin layar dan perintah diagnosis (M2)

- **Tanggal:** 24 November 2026
- **Dasar:** M2 dari pemilik: pesan jelas saat izin Screen Recording belum ada, dan perintah diagnosis untuk iMac.
- **Kegagalan baru:** `CaptureFailure.NO_PERMISSION`. Grabber Mac melempar `ScreenPermissionDenied`, CaptureService mengubahnya menjadi pesan yang menyebut letak pengaturan (Pengaturan Sistem > Privasi & Keamanan > Perekaman Layar), aplikasi yang dinyalakan (biasanya Terminal), dan bahwa Terminal serta Kaelo harus dibuka ulang. Pesan yang sama dipakai di panduan AI, Tanya Kaelo, dan Ambil contoh layar.
- **Dialog izin:** saat izin belum ada, Kaelo meminta izin lewat dialog macOS sekali per Kaelo dibuka (`CGRequestScreenCaptureAccess`). Kaelo tidak membuka Pengaturan Sistem sendiri, sesuai audit (tidak membuka aplikasi).
- **Kenapa Terminal:** Kaelo dijalankan dengan Python dari terminal, dan macOS memberi izin ke aplikasi terminal itu. Diagnosis membaca `__CFBundleIdentifier` atau `TERM_PROGRAM` untuk menyebut namanya.
- **Diagnosis:** `python -m kaelo.doctor` hanya membaca: sistem, Python, venv, paket dibanding `requirements.txt`, Qt, `.env` (key tidak pernah ditampilkan), dan di Mac izin, jumlah jendela (tanpa judul), serta waktu input terakhir. `--request-permission` memunculkan dialog izin. `--capture` mengambil satu gambar jendela teratas, hanya di memori, lalu melaporkan ukuran dan apakah gambarnya kosong. Kode keluar 1 bila ada yang GAGAL.

## D-023: Test lintas sistem dan CI (M3)

- **Tanggal:** 24 November 2026
- **Dasar:** M3 dari pemilik: test bagian macOS yang bisa jalan di Windows, test khusus Windows ditandai, dan GitHub Actions menjalankan test di macOS.
- **Penanda:** `windows` dan `mac` di `pytest.ini`, dilewati otomatis di sistem lain. Test alur aplikasi di `test_main.py` tidak lagi menambal `Win32Windows`, tapi lapisan layar yang dipilih `platform.py`, jadi jalan di kedua sistem.
- **CI:** `windows-latest` dan `macos-15-intel`. iMac macOS 13 memakai Intel, dan runner macOS 13 serta 14 sudah dihentikan GitHub. Action di-pin ke commit SHA (checkout v7.0.1, setup-python v7.1.0), izin token hanya `contents: read`, kredensial tidak disimpan di checkout.
- **Biaya:** repo private, menit macOS dihitung 10 kali lipat. Karena itu CI tidak jalan di setiap push, hanya pull request, push ke master, dan manual.
- **Sumber:** [runner macOS 14 dihentikan](https://github.blog/changelog/2026-10-01-github-actions-macos-14-runner-image-retirement), [runner macOS 13 dihentikan](https://github.blog/changelog/2025-09-19-github-actions-macos-13-runner-image-is-closing-down/), [macOS 26 GA](https://github.blog/changelog/2026-02-26-macos-26-is-now-generally-available-for-github-hosted-runners/).
