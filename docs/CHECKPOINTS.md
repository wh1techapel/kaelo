# Checkpoints

Baca `PRD.md`, `docs/DECISIONS.md`, dan dokumen ini sebelum bekerja. Kerjakan satu checkpoint, laporkan, lalu berhenti sampai ada perintah "Lanjut CP<n>".

Status: `PASS`, `PARTIAL`, `BLOCKED`, atau `NOT STARTED`.

| CP | Nama | Status | Disetujui pemilik |
|---|---|---|---|
| CP0 | Environment & repo foundation | PASS | Ya, lewat perintah "Lanjut CP1" |
| CP1 | Desktop app shell | PARTIAL: menunggu cek manual | Menunggu review |
| CP2 | Overlay click-through | PARTIAL: tampil di OBS asli, klik fisik belum dikonfirmasi | Ya untuk lanjut R.2 |
| CP2-R | UI/UX redesign & window transition | PARTIAL: R.1 sampai R.6 selesai, menunggu cek manual pemilik | K1 sampai K5 dan D-012 disetujui |
| CP3 | Target window & screenshot | PARTIAL: implementasi dan uji otomatis selesai, menunggu cek manual | D-013 disetujui |
| CP4 | Kaelo umum, compact baru, demo langkah | PARTIAL: implementasi dan uji otomatis selesai, menunggu cek manual | D-014 dan arah A disetujui |
| CP5 | Gemini Vision provider | PARTIAL: implementasi dan uji selesai, menunggu cek manual dan klik fisik CP2-R | D-015 disetujui |
| CP6 | Pelacakan jendela & cincin (P0) | PARTIAL: implementasi dan uji selesai, menunggu cek manual | D-016 disetujui |
| R.1-R.4 | Revisi uji pemilik: lingkaran, indikator berpikir, compact, mode otomatis | PARTIAL: implementasi dan uji selesai, menunggu review pemilik | D-017 |
| CP6.5 | Mode otomatis: izin sekali, chat langsung memandu (P1) | PARTIAL: izin sekali dan chat memandu dibuat di R.4 | D-016, D-017 |
| CP7 | Adaptive loop: lanjut sendiri setelah klik | PARTIAL: implementasi dan uji selesai, menunggu cek manual pemilik | D-018 |
| Tanya Kaelo | Pertanyaan di compact dijawab AI | PARTIAL: implementasi dan uji selesai, menunggu cek manual | D-019 |
| CP8 | Verification & recovery (umum) | PARTIAL: implementasi dan uji selesai, menunggu cek manual | D-019 |
| CP9 | Privacy, reliability, QA | PARTIAL: implementasi dan uji otomatis selesai, menunggu uji manual pemilik | D-020 |
| CP10 | Packaging & pilot | NOT STARTED | - |
| M1 | macOS: lapisan platform | PARTIAL: lolos CI macOS 15 Intel, belum dicoba di iMac | D-021 |
| M2 | macOS: izin dan alat cek | PARTIAL: lolos CI macOS 15 Intel, dialog izin dan capture asli belum dicoba di iMac | D-022 |
| M3 | macOS: test dan CI | PASS: CI hijau di Windows dan macOS 15 Intel, PR #1 di-merge | D-023 |
| M4 | macOS: panduan pasang di iMac | PARTIAL: README selesai, menunggu dicoba pemilik di iMac | D-021 |

## M4: macOS, panduan pasang di iMac (24 November 2026)

### Yang dibuat

- `Kaelo.command`: klik dua kali di Finder untuk menjalankan Kaelo (bisa ditaruh di Dock). Disimpan LF dan executable (`.gitattributes`).
- `MAC.md` (ditautkan dari README): cara menjalankan, lokasi `.env` (`~/Documents/kaelo/.env`), lalu bagian pasang (Command Line Tools, Python 3.14 dan Install Certificates, token GitHub fine-grained hanya baca, venv, `.env` dengan key baru, izin Perekaman Layar untuk Terminal, `kaelo.doctor --capture`, menjalankan, memperbarui), bedanya dengan Windows, Diagnosis, dan troubleshooting Mac.
- File izin di Mac kini di `~/Library/Application Support/Kaelo`, bukan folder bergaya Windows di home.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| Regresi penuh di Windows | PASS, 1307 passed, 9 skipped, `pip check` bersih |
| Langkah README di iMac sungguhan | Belum: dijalankan pemilik |

### Cek manual pemilik di iMac

1. Ikuti `MAC.md` dari langkah 1 sampai 6.
2. `PYTHONPATH=src python -m kaelo.doctor --capture` berakhir `Hasil: semua siap.`
3. Kaelo terbuka, title bar gelap, dan panduan di Safari menandai tombol di posisi yang benar.
4. Klik di Safari, Kaelo lanjut sendiri. Return di Riwayat membuka percakapan.
5. Laporkan baris GAGAL atau CEK dari diagnosis bila ada.

## M3: macOS, test dan CI (24 November 2026)

Keputusan di D-023, cara pakai di `docs/TESTING.md`.

### Yang dibuat

- Penanda `windows` dan `mac`, dilewati otomatis di sistem lain. Font Windows hanya dipasang untuk test di Windows.
- Test alur aplikasi di `test_main.py` memakai lapisan layar dari `platform.py`, jadi jalan di Windows dan Mac.
- `tests/test_mac_native.py`: 9 test pyobjc asli (daftar jendela, aplikasi aktif, waktu input, konversi gambar dan arah barisnya, izin, title bar gelap, pemilihan platform, diagnosis).
- `.github/workflows/tests.yml`: Windows dan macOS 15 Intel, action di-pin ke SHA, token hanya baca.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| Regresi penuh di Windows | PASS, 1300 passed, 9 skipped (test Mac) |
| Test Mac dilewati di Windows | PASS, alasan `butuh mac` |
| Workflow di GitHub Actions, run pertama | FAIL, lalu diperbaiki: Qt 6.11 tanpa `motionPreference` (Kaelo crash di Mac), tinggi composer kurang 1 baris di font runner Windows, test title bar bergantung urutan |
| Workflow, run kedua | Windows PASS. macOS 14 gagal, lalu diperbaiki: teks privasi compact terpotong 5 px (font Mac lebih lebar, kini boleh dua baris), Return di Riwayat tidak membuka percakapan di macOS (kini ditangani Kaelo), test Ctrl+C mengirim sinyal sebelum Kaelo terbuka |

### Belum diuji

- Seluruh test di macOS, termasuk test UI yang mungkin bergantung pada font Windows.

## M2: macOS, izin dan alat cek (24 November 2026)

Keputusan di D-022.

### Yang dibuat

- Pesan khusus saat izin Perekaman Layar belum ada, plus dialog izin macOS sekali per Kaelo dibuka.
- `python -m kaelo.doctor` dengan `--request-permission` dan `--capture`.
- Grabber Mac memeriksa izin sebelum memuat Quartz, jadi bisa diuji di Windows.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `tests/test_doctor.py` (pemeriksaan, laporan, key tidak tampil, izin diminta sekali) | PASS, 27 test |
| `python -m kaelo.doctor` di PC Windows ini | PASS, semua OK, kode keluar 0 |
| Regresi penuh di Windows | PASS, 1298 passed, `pip check` bersih |

### Belum diuji

- Dialog izin, pemeriksaan izin, jumlah jendela, waktu input, dan `--capture` di Mac sungguhan.

## M1: macOS, lapisan platform (24 November 2026)

Keputusan di D-021. Target iMac macOS 13 Ventura.

### Yang dibuat

- `screen/win32.py` (dipindah dari `windows.py` dan `capture.py`, isinya tidak berubah), `screen/mac.py`, `screen/platform.py`.
- Mac: daftar jendela, keadaan (hilang, tersembunyi, di luar layar, tertutup), aplikasi aktif, membawa aplikasi ke depan, waktu input terakhir, judul jendela, gambar per jendela.
- Identitas bundle ID, nama aplikasi Mac, aplikasi privat Mac, alias tujuan (Safari, Finder, Pengaturan Sistem).
- Title bar gelap di Mac. ID taskbar Windows hanya dipanggil di Windows.
- Requirements dengan penanda platform: Windows tidak berubah, Mac memakai PySide6 6.11.3 dan pyobjc 12.2.2.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| Test logika Mac dengan data tiruan (`tests/test_mac_screen.py`) | PASS, 39 test |
| Regresi penuh di Windows | PASS, 1271 passed, `pip check` bersih |
| Requirements: satu versi per paket untuk Windows dan Mac | PASS, dicek dengan `packaging` |
| Wheel Mac untuk Python 3.14 dan macOS 13 | PASS, dicek di PyPI (PySide6 `macosx_13_0`, pyobjc `macosx_10_15`) |

### Belum diuji

- Semua panggilan pyobjc dan Qt di Mac sungguhan: belum ada Mac di sini. Masuk M3 (CI macOS) dan M4 (iMac).
- Waktu input terakhir tanpa izin Input Monitoring: diharapkan bisa (cara yang sama dengan Chromium), perlu dicek di iMac.
- Overlay klik tembus dan selalu di atas di Mac.
- Kode Kaelo dengan PySide6 6.11: dibuat dan diuji dengan 6.12. CI macOS di M3 akan memasang 6.11.

## CP2-R: posisi terakhir (22 November 2026)

Baca `docs/CP2-R.md` dan `docs/TESTING.md` sebelum bekerja. CP2 dan R.2 sampai R.6 sudah dibangun dan diuji otomatis, termasuk di jendela asli. Sisanya cek manual pemilik di bawah. Harness **belum ada**. State panduan mock ada di `tutor/controller.py`, percakapan di `tutor/session.py`. Klik fisik menembus overlay belum dikonfirmasi pemilik: wajib PASS sebelum CP5 (PRD CP2: critical). CP3 dimulai lebih dulu atas persetujuan pemilik (D-013).

## CP9: Privasi, keandalan, biaya, QA (23 November 2026)

Keputusan ada di D-020.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1228 test |
| Audit kode permanen: hook, input, proses, eval, jaringan, tulis file, simpan gambar, isi log, HTML | PASS, 11 test |
| Stop saat berpikir dan saat menjawab, Jeda, 6 jenis error dengan Coba lagi | PASS |
| Peringatan layar sensitif dan teks pemakaian | PASS |
| `.env` dan `debug/` diabaikan Git, `.env.example` tanpa key | PASS |
| `qa_realwin.py`, `run_matrix.py` | PASS: realwin 92 dari 92, tracking 15 dari 15, CP7 tiruan PASS, matriks 306 dari 306 |
| Uji manual pemilik di bawah | NOT TESTED |

### Bug yang ditemukan

- `window_title` sempat tersisip di Protocol `WindowSystem`, bukan di `Win32Windows`. Aplikasi asli crash saat panduan dimulai, test palsu tidak melihatnya. Ditangkap `tests/test_main.py`, diperbaiki, dan diberi test bahwa jendela asli dan palsu memenuhi seluruh Protocol.

### Uji manual pemilik

Catat hasilnya di tabel ini (PASS, FAIL, atau catatan).

| # | Uji | Cara | Hasil |
|---|---|---|---|
| 1 | Skala 100% dan 125% | Settings > Display > Scale. Jalankan Kaelo, mulai panduan, cek lingkaran tepat di tombol dan compact utuh | |
| 2 | Pindah dan resize jendela | Saat lingkaran tampil, geser dan ubah ukuran jendela aplikasi. Lingkaran ikut, atau tekan Periksa lagi bila meleset setelah resize | |
| 3 | OBS bahasa Indonesia | OBS > Settings > General > Language: Indonesia. Tujuan "tambah webcam di OBS". Instruksi memakai nama menu yang terlihat | |
| 4 | Layout OBS berbeda | Pindahkan dock Sources, ulangi uji 3 | |
| 5 | Lanjut sendiri | Klik tombol yang dilingkari tanpa Sudah kuklik. Kaelo lanjut dalam beberapa detik | |
| 6 | Diam | Biarkan aplikasi yang beranimasi (video, lagu) 1 menit. Kaelo tidak meminta langkah sendiri, Pemakaian AI tidak bertambah | |
| 7 | Layar sensitif | Buka halaman login di browser yang sedang dipandu. Compact memperingatkan | |
| 8 | Internet putus | Matikan Wi-Fi, tekan Periksa lagi. Muncul pesan jaringan dan Coba lagi. Nyalakan, Coba lagi | |
| 9 | Jendela ditutup | Tutup aplikasinya saat panduan berjalan. Kaelo menjeda dan menjelaskan | |
| 10 | Stop saat berpikir | Tekan Akhiri saat Kaelo berpikir. Tidak ada lingkaran atau langkah yang muncul sesudahnya | |
| 11 | Cabut izin | Pengaturan > Cabut izin. Tujuan berikutnya meminta izin lagi | |
| 12 | Tidak ada file lain | Setelah semua uji, `%APPDATA%\Kaelo` hanya berisi `consent.json` | |

## Tanya Kaelo dan CP8 (23 November 2026)

Keputusan ada di D-019.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1196 test |
| Tanya Kaelo: jawaban, menunjuk, sedang berpikir, gagal, batas, dibatalkan langkah baru | PASS, test otomatis |
| CP8: Ya, Belum, Tidak ketemu, tertahan, langkah berulang, ringkasan hasil | PASS, test otomatis |
| `qa_ask.py` dengan Gemini asli | PASS: jawaban Indonesia, lingkaran pindah tepat ke kotak centang ("Ini: Tampilkan lirik"), Tidak ketemu memberi langkah pengganti, 3 permintaan |
| `qa_cp7.py --scripted` | PASS, 4 dari 4 lanjut sendiri |
| `qa_realwin.py` 3 siklus | PASS, 92 dari 92 (diulang tanpa pytest berjalan bersamaan) |
| `run_matrix.py` | PASS, 306 dari 306 |
| Render compact: Ya/Belum, sedang menjawab, jawaban | PASS, diperiksa mata |
| Langkah `verify` dan `blocked` dari Gemini asli | NOT TESTED: belum muncul di uji, hanya diuji dengan jawaban tiruan |

### Isu diketahui

- Indikator "sedang menjawab" tampil di atas pertanyaanmu, bukan di bawahnya.
- Jawaban yang menunjuk elemen menghabiskan jatah lanjut sendiri yang lama: pengawas mulai lagi dari gambar baru.

### Cek manual pemilik

1. Mulai panduan di Spotify. Di kotak Tanya Kaelo tulis "tombolnya yang mana?". Kaelo menjawab dan lingkaran pindah ke tombol itu.
2. Tekan **Tidak ketemu**. Kaelo memberi cara lain.
3. Saat Kaelo bertanya "Apakah ... sudah ...?", jawab **Belum** sekali, lalu **Ya, berhasil**. Ringkasan di jendela utama menyebut kamu yang memastikan.

## CP7: Lanjut sendiri setelah klik (23 November 2026)

Keputusan ada di D-018. Pertanyaan di Tanya Kaelo yang dijawab AI ditunda ke checkpoint sendiri.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1176 test |
| Detektor dengan gambar sintetis: diam, hover tipis, menu, ikon kecil, animasi, aliasing kedipan, jendela Kaelo, resize | PASS, 28 test |
| `qa_change.py` di aplikasi tiruan gelap: diam dengan animasi, hover daftar, hover tombol target, menu, play, centang, Simpan | PASS, 3 dari 3 putaran tanpa salah deteksi |
| `qa_cp7.py --scripted`, 4 langkah (play, centang, Simpan, Menu) | PASS, 5 dari 5 putaran, 4 dari 4 lanjut sendiri, 0 permintaan saat diam |
| `qa_cp7.py` dengan Gemini asli, tujuan 4 langkah | PASS: 4 dari 4 lanjut sendiri dalam 2,5 sampai 5,5 detik, 5 permintaan, 0 saat diam |
| `qa_tracking.py`, `qa_realwin.py` 3 siklus | PASS, 15 dari 15 dan 92 dari 92 |
| `run_matrix.py` | PASS, 306 dari 306 |
| Aplikasi asli pemilik (Spotify, Discord) | NOT TESTED |

### Bug yang ditemukan dan diperbaiki saat uji asli

- Video yang berkedip tiap 500 ms terambil di fase yang sama oleh jeda sampel tetap, lalu terlihat seperti klik. Jeda sampel dan jeda konfirmasi sekarang diacak, dan tiap sampel dua gambar berjarak 200 ms.
- Menu gelap (kontras rendah) tidak terdeteksi. Sekarang permukaan luas yang berubah sedang ikut dihitung.
- Ikon kecil (play menjadi pause) dan centang tidak terlihat di grid. Area fokus di kotak target dibandingkan pada resolusi asli.
- Langkah pertama: gambar awal baru diambil setelah klik, karena compact yang aktif. Sekarang sampel juga boleh saat pengguna di jendela Kaelo, dan perubahan tanpa input (lingkaran yang baru tergambar) menjadi gambar awal baru.
- Klik yang jatuh di antara dua gambar satu sampel dianggap tanpa input. Status input sekarang dihitung sesudah gambar kedua.
- Teks "Tersimpan" di dekat lingkaran tidak terlihat karena jendela lingkaran ikut ditutup. Lingkaran tidak lagi ditutup, karena diam selama menunggu.

### Isu diketahui

- Hover pada tombol yang membesar saat disentuh bisa terbaca sebagai klik. Biayanya paling banyak 1 permintaan per langkah, lalu Sudah kuklik kembali jadi tombol utama.
- Perubahan yang baru muncul lebih dari 3 detik setelah klik (aplikasi lambat) tidak terdeteksi. Pakai Sudah kuklik.
- Input pengguna di aplikasi lain ikut terhitung, karena Windows hanya memberi waktu input terakhir per sesi.
- Jeda dari klik sampai Kaelo mulai berpikir 2,5 sampai 5,5 detik.

### Cek manual pemilik

1. Jalankan Kaelo dengan Gemini. Izin ditanyakan lagi sekali (versi izin naik).
2. Tulis "cara buka antrean di Spotify". Compact menulis "Klik saja di Spotify. Kaelo lanjut sendiri."
3. Klik tombolnya di Spotify tanpa menekan Sudah kuklik. Dalam beberapa detik Kaelo berpikir dan memberi langkah berikutnya.
4. Diamkan Spotify dengan lagu berjalan selama 30 detik. Kaelo tidak meminta langkah sendiri.
5. Pengaturan: matikan "Lanjut sendiri setelah kamu klik". Sudah kuklik kembali jadi tombol utama.

## R.1 sampai R.4: Revisi setelah uji pemilik (23 November 2026)

Keputusan ada di D-017. Dikerjakan sekaligus atas permintaan pemilik, review menyusul.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1148 test |
| Gemini sungguhan di Spotify asli, pause dan lagu berikutnya, 3 model dan 2 ukuran jendela (`qa_gemini.py`) | PASS: 20 jawaban valid, semua menandai tombol yang benar. Sekitar sepertiga permintaan ditolak server (503) |
| Langkah lanjutan setelah Sudah kuklik tanpa perubahan | PASS: Kaelo meminta verifikasi, tidak pindah ke kontrol lain |
| Alur otomatis sungguhan (`qa_auto.py`): ketik tujuan, tanpa dialog, Spotify ke depan, lingkaran di tombol tengah | PASS, 7,9 detik, diperiksa mata |
| Indikator berpikir di aplikasi asli: kata bergilir, tahap, compact tidak aktif | PASS, diperiksa mata |
| Render compact Ember dan High Contrast, semua keadaan | PASS, diperiksa mata |
| `qa_tracking.py` | PASS, 15 dari 15 |
| `qa_realwin.py`, 3 siklus, termasuk cabut izin | PASS, 92 dari 92 |
| `run_matrix.py` | PASS, 306 dari 306 |
| Bug Spotify persis seperti uji pemilik | NOT REPRODUCED: tujuan dan isi layar saat itu tidak diketahui |
| Discord, aplikasi lain, monitor kedua, screen reader | NOT TESTED |

### Bug yang diperbaiki

- Saat berpikir, instruksi lama tetap tampil besar. Tanda berpikir hanya teks kecil, jadi Kaelo terlihat diam.
- Jendela Spotify yang 1 px lebih lebar dari monitor ditolak sebagai "di luar layar".
- Error 503 Gemini langsung menjadi error. Sekarang diulang sekali dan tahapnya terlihat.
- Uji jendela asli bisa menulis izin ke `%APPDATA%` pemilik. Semua alat uji sekarang memakai folder sementara.

### Isu diketahui

- Gemini flash-lite sering sibuk (503). Bila terus terjadi, pertimbangkan model cadangan.
- Tahap "Melihat jendela" hanya sekitar 50 ms, jadi jarang terlihat. Yang terlihat: membawa aplikasi ke depan, lalu menunggu Gemini.
- Saat aplikasi yang ditunggu baru dibuka, Windows bisa menolak Kaelo merebut fokus. Compact tetap tampil di atas.
- UI Automation untuk mengunci lingkaran ke tombol asli belum dibuat.

### Cek manual pemilik

1. Jalankan Kaelo dengan Gemini. Di chat tulis "Gimana cara pause lagu di Spotify?" (Spotify terbuka).
2. Pertama kali muncul izin dengan Spotify sudah terpilih. Centang "jangan tanya lagi", Mulai.
3. Compact menampilkan kata bergilir dan tahap, lalu langkah. Lingkaran di tombol tengah.
4. Akhiri, lalu tulis tujuan lain, misalnya "lagu berikutnya". Panduan langsung mulai tanpa dialog.
5. Tutup Spotify, tulis "cara cari lagu di Spotify". Kaelo memintamu membukanya. Buka Spotify, panduan mulai sendiri.
6. Pengaturan: Cabut izin. Tujuan berikutnya meminta izin lagi.

## CP6: Pelacakan jendela dan cincin (22 November 2026)

Bagian P0 dari peta setelah uji Gemini pertama. Keputusan ada di D-016. Mengukur ketepatan kotak Gemini dipindah ke P3.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1067 test |
| Pelacak: presence, abaikan pindah sekilas, jendela diperkecil atau ditutup, geser | PASS, 17 test |
| Jendela asli dengan klik `SendInput` (`qa_tracking.py`) | PASS, 15 dari 15 |
| Kaelo membawa target ke depan saat mulai | PASS |
| Pindah ke aplikasi lain: highlight hilang, compact jadi bola, panduan tetap jalan | PASS |
| Klik bola: target ke depan, compact dan highlight kembali | PASS |
| Geser jendela 150x90 px fisik: highlight ikut 100x60 px logis | PASS |
| Minimize lalu restore, dan target ditutup | PASS |
| Alur lama (`qa_realwin.py`) dan matriks resolusi | PASS, 91 dari 91 dan 306 dari 306 |
| Visual QA cincin di latar gelap dan terang, bola Kaelo | PASS, diperiksa mata |
| Discord dan Spotify asli oleh pemilik | NOT TESTED |
| Monitor kedua | NOT TESTED |

### Bug yang diperbaiki (dari uji pemilik)

- Highlight tertinggal di atas Spotify setelah pindah aplikasi.
- "Harus diulang": gambar pertama ditolak karena Discord tertutup jendela lain. Kaelo sekarang membawanya ke depan dulu.

### Isu diketahui

- Setelah jendela di-resize, kotak dihitung ulang secara proporsional. Tata letak aplikasi bisa berubah tidak proporsional, jadi tekan Periksa lagi bila meleset.
- Bola Kaelo tidak ada di Alt+Tab. Pengguna keyboard kembali lewat Alt+Tab ke aplikasi target, dan compact muncul sendiri.
- Pertanyaan lanjutan dan izin sekali belum ada (CP6.5).

### Cek manual pemilik

1. Jalankan Kaelo dengan Gemini, tanya cara mute di Discord, lalu mulai panduan.
2. Discord harus langsung ke depan tanpa error "tertutup".
3. Pindah ke Spotify: cincin hilang, Kaelo menjadi bola kecil di kanan.
4. Klik bola: Discord kembali ke depan dan cincin muncul lagi.
5. Geser jendela Discord: cincin ikut.

## CP5: Gemini Vision provider (22 November 2026)

Keputusan ada di D-015, cara uji di `docs/TESTING.md`.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1047 test, tanpa jaringan dan tanpa key |
| Pemeriksa jawaban: kotak salah, JSON rusak, status tanpa bukti, teks terlalu panjang | PASS |
| Jenis error: key salah, kuota, model, jaringan, timeout, server, diblokir | PASS, dengan client palsu |
| Worker latar: tidak di thread GUI, satu permintaan, jawaban setelah Akhiri dibuang | PASS |
| Alur AI lewat coordinator: berpikir, langkah, Sudah kuklik, Periksa lagi, error, batas, selesai | PASS, 16 test |
| Uji jendela asli (mock) dan matriks resolusi setelah perubahan | PASS, 91 dari 91 dan 306 dari 306 |
| Gemini sungguhan, OBS 32.1.2, paket gratis, 3 permintaan | PASS: 3 jawaban valid, 2 sampai 10 detik, gambar 1600x900 69 KB |
| Ketepatan kotak Gemini pada tombol OBS | NOT TESTED: gambar bertanda tidak disimpan, perlu dicek di aplikasi |
| Aplikasi lengkap dengan Gemini oleh pemilik | NOT TESTED |
| Klik mouse fisik CP2-R | NOT TESTED, CP5 belum boleh ditandai PASS |

### Temuan dari uji Gemini sungguhan

- Langkah 3 menyarankan Start Recording, padahal tujuan hanya menambah webcam. Aturan AI ditambah: tetap di dalam tujuan, cek dulu apakah tujuan sudah tercapai, dan Periksa lagi mengulang langkah yang sama. Belum diuji ulang ke Gemini supaya tidak memakai kuota tanpa izin.
- Permintaan pertama 10 detik, berikutnya 2 sampai 7 detik. Batas 30 detik cukup.

### Isu diketahui

- Highlight belum mengikuti jendela yang dipindah selama satu langkah (CP6).
- Ketepatan kotak belum diukur. Mengukur dan memperbaikinya adalah CP6.
- Kaelo belum mendeteksi perubahan layar sendiri. Pengguna menekan Sudah kuklik (CP7).
- Chat belum memakai AI.

### Cek manual pemilik

1. Pastikan `.env` berisi `KAELO_PROVIDER=gemini` dan key-mu. Jalankan `python -m kaelo.main`. Header menulis "AI: Gemini".
2. Di chat tulis tujuanmu, misalnya "Bantu aku tambah webcam di OBS". Klik **Pandu aku di layar**.
3. Dialog menyebut gambar dikirim ke Gemini, peringatan paket gratis, dan syarat 18+. Pilih OBS, centang, Mulai.
4. Compact menulis "Kaelo sedang melihat jendelamu", lalu langkah pertama dengan kotak berlabel nomor. Cek apakah kotaknya tepat di tombol.
5. Klik tombolnya di OBS, lalu **Sudah kuklik**. Kaelo memberi langkah berikutnya.
6. Matikan Wi-Fi sebentar, tekan **Periksa lagi**. Muncul pesan jaringan dan tombol Coba lagi. Nyalakan lagi, Coba lagi.
7. Akhiri. Jendela utama menampilkan ringkasan.

## CP4: Kaelo umum, compact baru, demo langkah (22 November 2026)

Keputusan ada di D-014, aturan tampilan di `docs/DESIGN.md`, cara uji di `docs/TESTING.md`.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 963 test |
| Alur jendela asli dengan klik `SendInput`, termasuk Lanjut, Kembali, Ulangi, Selesai | PASS, 91 dari 91 |
| Highlight ikut pindah tiap langkah dan fokus tetap di compact | PASS |
| Ringkasan sesi masuk percakapan | PASS |
| Capture jendela asli setelah daftar jendela dibuat umum | PASS, 21 dari 21 |
| Daftar jendela asli: semua aplikasi terbuka, tanpa Kaelo dan tanpa shell | PASS, 8 aplikasi |
| Matriks 3 resolusi x 3 skala x 2 tema | PASS, 306 dari 306 |
| Visual QA compact: langkah, layar pendek, selesai, High Contrast | PASS, diperiksa mata |
| Kotak DEMO pas di tombol OBS asli | NOT TESTED: posisinya perkiraan layout bawaan, layout OBS pemilik berbeda |
| Monitor kedua, screen reader | NOT TESTED |

### Isu diketahui

- Highlight belum mengikuti jendela yang dipindah selama satu langkah. Posisi dihitung ulang saat pindah langkah atau Lanjutkan. Mengikuti jendela adalah bagian CP6.
- Langkah demo selalu contoh OBS, apa pun tujuan dan jendela yang dipilih. Statusnya selalu menyebut DEMO.
- Ringkasan sesi bisa menumpuk di mini-chat jika demo dimulai berkali-kali tanpa pertanyaan baru.

### Cek manual pemilik

1. Buka aplikasi apa pun, misalnya Notepad. Jalankan Kaelo, tulis tujuanmu, lalu **Pandu aku di layar**.
2. Dialog menampilkan tujuanmu dan daftar jendela yang terbuka. Pilih jendela tadi, centang, Mulai.
3. Compact tampil seperti mini beranda: bola Kaelo di bawah, langkah besar, titik progres.
4. Lanjut dua kali, lalu Kembali dan Ulangi. Kotak DEMO pindah di dalam jendela pilihanmu.
5. Lanjut sampai Demo selesai, lalu Selesai. Jendela utama menampilkan ringkasan.
6. Minimize jendela pilihanmu, lalu klik Lanjutkan. Kaelo menjeda dengan alasan yang jelas.

## CP3: Target Window & Screenshot (22 November 2026)

Keputusan ada di D-013, cara uji di `docs/TESTING.md`.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 891 test, dua kali berturut-turut |
| Capture jendela asli di proses lain, highlight dan compact di atasnya | PASS, 20 dari 20 |
| Isi target utuh di bawah compact dan highlight, tanpa piksel Kaelo | PASS, 100% warna target |
| Pindah, resize, minimize, tertutup aplikasi lain, di luar layar, ditutup | PASS, semuanya terdeteksi |
| OBS 32.1.2 asli, maximize, 150% | PASS, 12 dari 12: 2560x1440, tidak hitam, rata-rata 50 ms |
| Alur aplikasi asli dengan OBS: izin, compact, Ambil contoh layar | PASS, preview tampil |
| Alur jendela R.6 setelah perubahan | PASS, 83 dari 83 |
| Matriks resolusi dan skala, termasuk panel capture | PASS, 306 dari 306 |
| Affinity Kaelo kembali normal setelah capture | PASS |
| Audit tulis disk, network, input injection, log judul di `src` | PASS, berbasis pencarian kata kunci |
| `pip check` | PASS |
| OBS tidak di-maximize, OBS di monitor kedua, skala 100% dan 125% asli | NOT TESTED |
| Screen reader membaca preview | NOT TESTED |

### Bug yang ditemukan dan diperbaiki

- Taskbar auto-hide menyisakan garis 2 px yang membuat OBS maximize dianggap tertutup. Potongan setipis 4 px sekarang diabaikan, ada regression test.
- Teks privasi compact yang baru memakan baris kedua dan mengurangi area baca layar pendek. Dipendekkan.
- Test baru sempat membuat pytest crash (access violation) karena widget dibuang garbage collector. Sekarang dihapus lewat Qt.
- Jendela uji R.6 tertinggal jalan karena Python venv adalah launcher. Harness sekarang menutup pohon prosesnya.

### Isu diketahui

- Capture berjalan di thread GUI, sekitar 30 sampai 120 ms. Cukup untuk tombol manual, perlu dipindah ke worker bila dipanggil otomatis di CP7.
- Overlay tembus klik milik aplikasi lain tidak dihitung menutupi OBS. Kalau overlay itu menggambar sesuatu di atas OBS, gambarnya ikut terambil.
- Judul OBS yang panjang terpotong tanpa elipsis di dialog. Judul utuh ada di tooltip.

### Cek manual pemilik

1. Tutup OBS, lalu `python -m kaelo.main`. Klik **Pandu aku di layar**. Dialog menulis "OBS Studio belum terbuka" dan Mulai menampilkan petunjuk.
2. Buka OBS, klik **Muat ulang**. Jendela OBS muncul di daftar. Centang, lalu Mulai.
3. Di compact, klik **Ambil contoh layar**. Preview OBS muncul tanpa kotak DEMO dan tanpa compact di dalamnya.
4. Taruh jendela lain menutupi sebagian OBS, klik **Ambil ulang**. Kaelo menolak dan memintamu membawa OBS ke depan.
5. Minimize OBS, coba lagi. Kaelo menolak dengan pesan minimize.
6. Akhiri panduan, lalu mulai lagi. Preview lama sudah hilang.
7. Selama langkah di atas, rekam layar dengan OBS atau Snipping Tool. Kaelo tetap terlihat di rekaman.

## CP2-R.6: Testing & Visual QA (22 November 2026)

Bukti lengkap dan cara menjalankan ulang ada di `docs/TESTING.md`. Ringkasnya: 839 test, 88 dari 88 pemeriksaan jendela asli, dan 252 dari 252 pemeriksaan matriks resolusi, semuanya PASS. Tiga isu R.4 diperbaiki.

Klik tembus sekarang terbukti lewat `SendInput` ke proses lain. Mouse fisik di atas OBS tetap wajib dicek pemilik sebelum CP5.

### Cek manual pemilik (menggantikan daftar R.4 dan R.5)

1. Buka OBS, lalu `python -m kaelo.main`. Tulis satu pesan.
2. Klik **Pandu aku di layar**, lalu Batal. Tidak ada yang berubah.
3. Ulangi, klik Mulai tanpa centang. Muncul error. Centang, lalu Mulai.
4. Main hilang, compact muncul di kanan, kotak DEMO di kiri. Klik, klik kanan, dan scroll di dalam kotak mengenai OBS.
5. Drag compact, lalu Perbesar. Kotak hilang, main kembali dengan pesan tadi dan tulisan Panduan terjeda.
6. **Kembali ke panduan**. Compact muncul di posisi hasil drag dan kotak tampil lagi.
7. X pada compact. Main kembali dan Kaelo tetap jalan. X pada main menutup Kaelo.
8. Taskbar dan Alt+Tab selalu menampilkan satu jendela Kaelo.
9. Nyalakan High Contrast (Alt kiri + Shift kiri + Print Screen), ulangi langkah 2 sampai 5 sekilas. Semua teks, tombol, dan gelembung pesan terlihat. Matikan lagi dengan tombol yang sama.

## CP2-R.5: Window State Integration (22 November 2026)

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 809 test |
| Semua kombinasi state dan aksi controller | PASS, hanya 9 transisi sah |
| Tolak izin, Jeda, Perbesar, Akhiri, kedua tombol X | PASS |
| 100 kali pindah mode | PASS, tidak pernah nol atau dua window, highlight selalu sesuai state |
| Alur mouse saja dan keyboard saja, 3 ukuran main | PASS, 93 dari 93 pemeriksaan, offscreen |
| Keluar: 8 posisi x 4 cara x 10 ulangan | PASS, 320 exit bersih, tidak ada yang menggantung |
| Main window dibanding sebelum R.5 | PASS, 72 render identik di luar header, chip, dan centang High Contrast |
| Alur `--debug-overlay` | PASS, 80 dari 80 pemeriksaan |
| Render dialog dan main, Ember dan High Contrast, 100/125/150% | PASS, diperiksa visual pada sebagian kombinasi |
| Dialog native pada jendela tersembunyi | PASS: frame, title bar, muat tanpa scroll |
| Audit capture, network, hook, input injection, tulis disk | PASS, berbasis pencarian kata kunci |
| `pip check` | PASS |
| Jendela benar-benar tampil: fokus saat pindah mode, topmost, klik fisik | NOT TESTED, supaya fokus pemilik tidak direbut |
| Logoff dan shutdown Windows asli | NOT TESTED, hanya handler-nya yang diuji |
| Screen reader, High Contrast Windows asli, monitor kedua | NOT TESTED |

### Cek manual pemilik

1. Buka OBS, lalu `python -m kaelo.main`. Tulis satu pesan.
2. Klik **Pandu aku di layar**, lalu Batal. Tidak ada yang berubah.
3. Ulangi, klik Mulai tanpa centang. Muncul error. Centang, lalu Mulai.
4. Main hilang, compact muncul di kanan, kotak DEMO di kiri. Klik di dalam kotak mengenai OBS.
5. Drag compact, lalu Perbesar. Kotak hilang, main kembali dengan pesan tadi dan tulisan Panduan terjeda.
6. **Kembali ke panduan**. Compact muncul di posisi hasil drag dan kotak tampil lagi.
7. X pada compact. Main kembali dan Kaelo tetap jalan. X pada main menutup Kaelo.
8. Taskbar dan Alt+Tab selalu menampilkan satu jendela Kaelo.

## CP2-R.4: Compact Window (22 November 2026)

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 592 test |
| Alur mouse saja dan keyboard saja, 5 ukuran | PASS, 80 dari 80 pemeriksaan, offscreen |
| Render 12 keadaan, Ember dan High Contrast, 100/125/150% | PASS, diperiksa visual. Skala dan palette High Contrast disimulasikan |
| Style Win32 pada jendela tersembunyi | PASS: topmost, bisa fokus, ada di taskbar, tidak transparan, tanpa Maximize |
| Hitungan geometri B3 dan layar kecil | PASS, termasuk 700x350 dan 683x336 |
| Main window dibanding sebelum R.4 | PASS, 84 render identik per piksel |
| Tutup lewat X, Akhiri, quit, Ctrl+C, masing-masing 50 kali | PASS, 200 exit 0 |
| Audit capture, network, hook, input injection, kursor global | PASS, berbasis pencarian kata kunci |
| `pip check` | PASS |
| Jendela benar-benar tampil: drag, topmost, fokus, klik fisik | NOT TESTED, supaya fokus pemilik tidak direbut |
| Screen reader, High Contrast Windows asli, monitor kedua | NOT TESTED |

Platform offscreen mengabaikan `WindowDoesNotAcceptFocus`, jadi overlay tampak merebut fokus di uji otomatis. Di Windows asli fokus sudah diuji 480 kali di CP2.

### Isu diketahui

- Gelembung pesan pengguna tanpa batas di High Contrast, sama seperti main window. Untuk R.6.
- Avatar Kaelo tetap berwarna Ember di High Contrast, sama seperti percakapan R.3. Untuk R.6.
- Ukuran jendela tidak dihitung ulang jika resolusi berubah selagi compact tampil. Untuk R.6.
- `BrandMark` tidak dipakai lagi setelah panel CP1 diganti.

### Cek manual pemilik

1. Buka OBS, lalu `python -m kaelo.main --debug-overlay`. Jendela muncul di kanan dan ada di taskbar serta Alt+Tab.
2. Klik DEBUG. Klik dan scroll di dalam kotak mengenai OBS, jendela Kaelo tetap di atas.
3. Drag lewat title bar dan lewat baris status. Letakkan di atas highlight: tombolnya tetap bisa diklik.
4. Tulis pertanyaan, Enter. Jawaban simulasi muncul di bawah langkah.
5. Jeda, Lanjutkan, Esc, lalu minimize. Highlight hilang setiap kali terjeda.
6. Perkecil sampai minimum. Semua tombol terlihat.
7. Akhiri panduan, lalu ulangi dengan X. Highlight hilang dan terminal mencetak `Kaelo ditutup`.

## CP2-R.3: Main Window (22 November 2026)

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 461 test |
| Layout 8 ukuran, 4 adegan, Ember dan High Contrast | PASS, offscreen |
| Kontras piksel teks di atas bola saat pendar maksimum | PASS |
| Title bar, ikon, tombol native (jendela tersembunyi) | PASS |
| Tutup aplikasi 200 kali | PASS, semua exit 0 |
| CPU skala 150%, aktif | Home 26,5% dan percakapan 14,3% dari satu core (PC 12 thread), tanpa biaya komposisi GPU |
| CPU saat aplikasi lain aktif | 0% |
| Audit capture, network, hook, kursor global | PASS, berbasis pencarian kata kunci |

### Cek manual pemilik

1. `python -m kaelo.main`. Title bar gelap menyatu, ikon taskbar dua daun.
2. Gerakkan mouse di jendela. Mata mengikuti, bola bernapas, dan gerakannya halus.
3. Ketik, Shift+Enter, lalu Enter. Bola meluncur turun, berpikir, lalu tersenyum.
4. Buka Riwayat dan Pengaturan, kembali dengan Esc.
5. Klik OBS. Animasi berhenti dan FPS OBS tidak turun.
6. Resize, maximize, dan Snap Layouts bekerja.

Panel CP1 diganti compact window di R.4. Cek manual CP1 dan CP2 di bawah digantikan daftar R.4, kecuali klik fisik CP2 yang tetap wajib.

## CP2: Visual Overlay (22 November 2026)

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 164 test, tiga kali berturut-turut |
| Hit test lintas proses (target Win32 dan Qt), skala 150% | PASS, 63 dari 63 pemeriksaan |
| Sama, skala 100% (simulasi) | PASS, 63 dari 63 |
| Sama, skala 125% (simulasi) | Run pertama 61 dari 63. Enam run ulang: tidak ada lagi kegagalan tembus klik |
| Kontrol negatif | PASS, piksel yang sama memblokir bila flag transparent dicabut |
| Stress hit test, 658 posisi | PASS, 0 titik terblokir |
| Fokus saat highlight muncul, 480 kali | PASS, fokus tetap di aplikasi lain |
| 300 kali tampil, pindah, hapus | PASS, tidak ada kebocoran handle |
| Tutup dan quit saat highlight aktif, masing-masing 200 kali | PASS, semua exit 0 |
| Audit capture, network, hook, input injection | PASS, berbasis pencarian kata kunci |

Hit test berarti Windows ditanya window mana yang akan menerima klik. Ini **bukan** klik fisik.

### Bug yang ditemukan dan diperbaiki

- Crash `0xC0000005` sekitar 40% saat aplikasi ditutup, muncul selama CP2 dikerjakan. Penyebabnya lambda yang membuat panel hidup melewati `main()`. Ada regression test, lihat D-008.

### Isu diketahui

- Run pertama 125% punya dua kasus terblokir dan satu run ulang punya satu kegagalan fokus. Penerimanya tidak tercatat. Uji lanjutan menemukan aplikasi lain milik pengguna sedang berebut fokus, jadi diduga gangguan lingkungan, belum terbukti.
- Highlight belum mengikuti jendela target (CP3 dan CP6).
- Overlay tidak akan terlihat di atas aplikasi fullscreen eksklusif atau window elevated tertentu. Belum diuji.

### Belum diuji

- Klik dan scroll fisik, OBS asli, drag panel di atas highlight, skala 100% dan 125% dari setting Windows, monitor kedua.

### Cek manual pemilik

1. Buka OBS, lalu jalankan `python -m kaelo.main --debug-overlay`.
2. Scroll isi panel, klik tombol DEBUG. Sudut oranye dan label muncul di kiri tengah.
3. Klik, klik kanan, dan scroll di dalam kotak, di garis, dan di label. Semuanya harus mengenai OBS.
4. Drag panel ke atas highlight. Panel harus di atas dan tombolnya bisa diklik.
5. Klik Hentikan. Ulangi dengan Esc, minimize panel, dan X. Highlight selalu hilang.
6. Highlight tidak muncul di taskbar atau Alt+Tab.

### Bukti dari pemilik (screenshot 22 November 2026, 17:38)

| Pemeriksaan | Hasil |
|---|---|
| Highlight dan label tampil di atas OBS 32.1.2, bahasa Inggris, 150% | PASS |
| Panel tetap di atas saat OBS aktif | PASS |
| Highlight bertahan saat panel tidak fokus, Hentikan aktif | PASS |
| Klik dan scroll fisik tembus | NOT TESTED: tidak terlihat dari screenshot dan tidak disebut pemilik |
| Ikon taskbar | FAIL: ikon Python. Diperbaiki di R.2, menunggu cek ulang |

- **CP8:** webcam dan source Video Capture Device sekarang ada. Uji happy path perlu scene kosong atau menangani source duplikat.
- **CP6:** dock Sources di PC ini ada di kiri dengan tombol + di tepi bawah layar. Jangan asumsikan layout default.
- **CP9:** screenshot menunjukkan preview pecah, FPS 1, GPU 95%. Saat idle dengan highlight, proses Kaelo 0 detik CPU dan 0 repaint dalam 10 detik (offscreen). Efek komposisi GPU belum diukur, bandingkan dengan Kaelo ditutup.

### Aturan untuk uji berikutnya

Uji yang memunculkan jendela merebut fokus pemilik. Minta izin dan pastikan PC tidak sedang dipakai. Uji otomatis default tetap offscreen.

## CP1: Desktop app shell (22 November 2026)

Implementasi selesai. Status tetap PARTIAL sampai pemilik mengecek GUI sendiri, sesuai PRD §15 poin 7.

### Bukti validasi

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 94 test |
| Test pada salinan bersih di path yang berisi spasi | PASS |
| `python -m kaelo.main` di Windows 11 skala 150% | PASS: buka, Per-Monitor V2, selalu di atas |
| Isi input lewat UI Automation | PASS |
| Ukuran minimum, minimize, restore, tutup | PASS, exit code 0 |
| Pindah jendela lewat Win32 | 15 dari 16 percobaan berhasil, lihat isu di bawah |
| Render 100/125/150% untuk tema gelap, terang, sistem | PASS, skala 100 dan 125 disimulasikan dengan `QT_SCALE_FACTOR` |
| Ganti tema saat aplikasi berjalan | PASS, disimulasikan lewat API Qt |
| Audit kata kunci capture, network, hook, input injection di `src` | PASS, hanya `app.exec()` milik Qt |

### Bug yang ditemukan dan diperbaiki

- Panah dropdown hilang akibat style sheet Qt. Ada regression test.
- Divider tidak terlihat pada palette sistem. Ada regression test.

### Revisi desain (22 November 2026)

Scope tetap CP1, tanpa fungsi baru. Aturannya ada di `docs/DESIGN.md`.

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 115 test, tiga kali berturut-turut |
| Jendela asli, 10 kali buka dan tutup | 10 exit bersih, 10 berhasil dipindah, 9 langsung memegang fokus |
| Render 100/125/150% untuk tiga tema | PASS, 100% dan 125% disimulasikan |
| Ruang baca pada ukuran minimum | Naik dari sekitar 100 px menjadi minimal 150 px |

### Isu diketahui

- Satu dari 10 uji revisi dibuka tanpa fokus keyboard. Dugaan, belum dibuktikan: Windows membatasi fokus untuk aplikasi yang dibuka dari proses latar.

- Satu dari 16 uji otomatis gagal memindahkan jendela. Saat itu input juga tidak memegang fokus. Tidak berhasil direproduksi dan penyebabnya belum diketahui.

### Belum diuji

- Keyboard dan mouse fisik, termasuk drag title bar.
- Screen reader.
- High Contrast Windows asli, serta skala 100% dan 125% dari setting Windows.
- Panel di atas OBS, termasuk OBS fullscreen.

### Cek manual pemilik

1. Jalankan sesuai README. Panel muncul di kanan dan semua teks terbaca.
2. Ketik tujuan, lalu tekan Tab dua kali. Fokus terlihat dan kembali ke input.
3. Klik OBS. Panel tetap di atas dan OBS tetap bisa dipakai.
4. Drag panel lewat title bar, lalu perkecil. Tombol bawah tetap terlihat dan isi tengah bisa di-scroll.
5. Ganti mode gelap/terang Windows. Panel dan title bar tetap terang (berubah di R.2, D-009).
6. Klik X. Terminal mencetak `Kaelo ditutup` tanpa error.

### Catatan untuk checkpoint berikutnya

- **CP2:** panel dan overlay sama-sama selalu di atas. Uji urutan z supaya panel tetap bisa diklik.
- **CP10:** `assets/` harus ikut dibundel, karena path ikon dihitung dari lokasi source.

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
