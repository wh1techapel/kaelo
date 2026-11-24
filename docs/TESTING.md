# Testing

Tiga lapis uji. Jalankan dari folder project dengan `.venv` aktif.

| Lapis | Perintah | Jendela tampil | Kapan |
|---|---|---|---|
| Unit dan UI offscreen | `python -m pytest` | Tidak | Setiap perubahan |
| Matriks resolusi dan skala | `python tools/qa/run_matrix.py debug/matrix` | Tidak | Perubahan layout atau ukuran |
| Jendela asli | `$env:PYTHONPATH = "src"; python tools/qa/qa_realwin.py debug/realwin 10` | Ya, merebut fokus dan kursor sekitar 75 detik | Perubahan window, fokus, atau overlay. Hanya saat PC tidak dipakai |
| Capture asli | `$env:PYTHONPATH = "src"; python tools/qa/qa_capture.py debug/capture` | Ya, sekitar 20 detik, tanpa menggerakkan kursor | Perubahan `screen/`. Tambahkan `--obs` saat OBS terbuka |
| Pelacakan jendela | `$env:PYTHONPATH = "src"; python tools/qa/qa_tracking.py debug/tracking` | Ya, sekitar 20 detik, klik `SendInput` | Perubahan pelacak, overlay, atau bola Kaelo |
| Gemini sungguhan | `$env:PYTHONPATH = "src"; python tools/qa/qa_gemini.py --yes --process obs64.exe --steps 3` | Tidak | Perubahan prompt atau provider. **Memakai kuota**, hanya dengan izin pemilik |
| Bandingkan model atau prompt | `python tools/qa/qa_gemini.py --yes --process Spotify.exe --goal "Jeda lagunya" --config gemini-3.5-flash-lite:low --config gemini-3.5-flash-lite:low:ultra --runs 3 --save --tag nama` | Tidak, tapi membawa jendela target ke depan | Satu gambar dikirim ke semua config. Gambar bertanda di `debug/gemini/<tag>`. **Memakai kuota** |
| Detektor perubahan CP7 | `$env:PYTHONPATH = "src"; python tools/qa/qa_change.py debug/change` | Ya, sekitar 40 detik, kursor bergerak | Perubahan `change_detector.py` atau `change_watcher.py`. Memakai aplikasi tiruan, tanpa AI. **Hanya saat PC tidak dipakai**: input pengguna lain ikut terhitung |
| CP7 ujung ke ujung | `$env:PYTHONPATH = "src"; python tools/qa/qa_cp7.py --yes debug/cp7` | Ya, sekitar 1 menit | Kaelo lanjut sendiri minimal 3 kali di aplikasi tiruan, dan tidak meminta AI saat diam. **Memakai 5 sampai 8 permintaan** |
| Tanya Kaelo dan Tidak ketemu | `$env:PYTHONPATH = "src"; python tools/qa/qa_ask.py --yes debug/ask` | Ya, sekitar 30 detik | Jawaban Gemini menunjuk kotak centang di aplikasi tiruan. **Memakai sekitar 3 permintaan** |
| CP7 tanpa Gemini | `$env:PYTHONPATH = "src"; python tools/qa/qa_cp7.py --scripted debug/cp7s` | Ya, sekitar 1 menit | Langkah tiruan dengan kotak tepat. Gambar sampel disimpan di `<keluaran>/frames` untuk diputar ulang. Tanpa biaya |
| Alur otomatis sungguhan | `$env:PYTHONPATH = "src"; python tools/qa/qa_auto.py --yes --save debug/auto` | Ya, sekitar 15 detik | Perubahan alur chat, izin, atau indikator berpikir. Aplikasi target harus terbuka. Izin memakai folder sementara. **Memakai 1 sampai 2 permintaan** |

Hasil matriks dan jendela asli (PNG dan JSON) masuk `debug/`, yang tidak ikut Git. Screenshot hanya hasil render widget Kaelo, bukan tangkapan layar.

## Windows, macOS, dan CI (M3)

- Test biasa jalan di Windows dan macOS. Test yang memanggil API satu sistem diberi penanda di `pytest.ini`: `windows` (Win32, DWM, taskbar) dan `mac` (pyobjc). `tests/conftest.py` melewatinya di sistem lain, jadi di Windows test Mac muncul sebagai `skipped`.
- Logika macOS diuji di Windows dengan data tiruan (`test_mac_screen.py`, `test_doctor.py`). Panggilan pyobjc yang asli ada di `test_mac_native.py`, hanya jalan di Mac.
- GitHub Actions (`.github/workflows/tests.yml`) menjalankan semua test di Windows dan macOS 15 Intel, lalu `python -m kaelo.doctor`. Jalan untuk pull request, push ke master, dan manual dari tab Actions. Tidak memakai key API atau secret.
- Runner CI tidak punya izin Perekaman Layar, jadi capture jendela sungguhan di Mac hanya teruji di iMac (M4), lewat `python -m kaelo.doctor --capture`.
- Runner macOS 13 sudah dihentikan GitHub. Yang dicek CI: kode berjalan dengan PySide6 6.11 dan pyobjc di Mac Intel. Perilaku khusus macOS 13 tetap dicek di iMac.

## Batas tiap lapis

- **Offscreen** mengabaikan `WindowDoesNotAcceptFocus` dan menarik jendela yang berada di luar layar virtualnya. Fokus dan posisi di luar layar hanya bisa dipercaya dari uji jendela asli.
- **Matriks** mensimulasikan ukuran layar dan skala lewat konfigurasi offscreen. Taskbar dianggap 48 px di bawah. High Contrast disimulasikan dengan palette kosong, bukan tema Windows.
- **Jendela asli** memakai `SendInput`, yang melewati hit test dan antrean input Windows yang sama dengan mouse fisik. Tetap bukan tangan pemilik, dan target klik tembus adalah jendela Qt di proses lain, bukan OBS.
- **Capture asli** tanpa `--obs` memakai jendela berwarna polos di proses lain sebagai pengganti OBS. Dengan `--obs`, isi gambar OBS tidak disimpan: yang diperiksa hanya ukuran, bukan hitam, dan tidak ada piksel highlight Kaelo.
- `qa_realwin.py` dan matriks mengganti daftar jendela dengan OBS palsu, supaya alur jendela tidak bergantung pada OBS yang terbuka.
- Screen reader, logoff Windows, monitor kedua, dan setting skala atau High Contrast Windows yang sebenarnya hanya bisa dicek manual.

## Hasil CP6 (22 November 2026)

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1067 test |
| `qa_tracking.py` | PASS, 15 dari 15 |
| `qa_realwin.py`, 3 siklus | PASS, 91 dari 91 |
| `run_matrix.py` | PASS, 306 dari 306 |

`qa_realwin.py` dan matriks memakai target palsu tanpa jendela, jadi pelacak dianggap selalu di Kaelo. Perilaku pindah aplikasi diuji dengan jendela sungguhan di `qa_tracking.py`.

## Hasil CP5 (22 November 2026)

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 1047 test |
| `qa_realwin.py`, 3 siklus | PASS, 91 dari 91 |
| `run_matrix.py` | PASS, 306 dari 306 |
| `qa_gemini.py`, OBS, 3 permintaan, paket gratis | PASS, 3 jawaban valid |

`pytest`, `qa_realwin.py`, dan `run_matrix.py` selalu memaksa `KAELO_PROVIDER=mock`, jadi `.env` pemilik tidak pernah dipakai dan tidak ada biaya. Hanya `qa_gemini.py` yang memakai key, dan wajib `--yes`.

## Hasil CP4 (22 November 2026)

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 963 test |
| `qa_realwin.py`, 3 siklus, termasuk langkah demo | PASS, 91 dari 91 |
| `qa_capture.py` | PASS, 21 dari 21 |
| `run_matrix.py` | PASS, 306 dari 306 |

`qa_realwin.py` sekarang memakai jendela target palsu di kiri layar untuk menghitung letak kotak langkah, dan memeriksa Lanjut, Kembali, Ulangi, Selesai, serta ringkasan di percakapan.

## Hasil CP2-R.6 (22 November 2026)

Windows 11, 2560x1440, skala 150%, satu monitor.

| Pemeriksaan | Hasil |
|---|---|
| `python -m pytest` | PASS, 839 test |
| `pip check` | PASS |
| Jendela asli: alur lengkap mouse dan keyboard, 10 siklus pindah mode | PASS, 88 dari 88 |
| Fokus pindah ke jendela tujuan di setiap pindah mode | PASS |
| Compact dan overlay topmost, overlay transparent, layered, no-activate | PASS |
| Klik kiri, klik di garis, klik kanan, dan scroll tembus ke proses lain | PASS lewat `SendInput` |
| Compact tetap bisa diklik saat aplikasi lain aktif | PASS |
| Drag title bar, posisi bertahan setelah Perbesar | PASS |
| Taskbar dan Alt+Tab selalu satu jendela Kaelo | PASS, dicek lewat Win32 di setiap langkah |
| X pada main keluar dengan exit code 0 | PASS |
| Matriks 1366x768, 1920x1080, 2560x1440 x 100/125/150% x Ember dan High Contrast | PASS, 252 dari 252 |
| Visual QA render jendela asli 150% dan sebagian matriks | PASS, diperiksa mata |
| Klik dan scroll dengan mouse fisik di atas OBS | NOT TESTED, cek manual pemilik |
| Resolusi 1366x768 dan 1920x1080 asli, skala 125% asli | NOT TESTED, butuh ubah setting display |
| High Contrast Windows asli | NOT TESTED, cek manual pemilik |
| Screen reader (Narrator) | NOT TESTED |
| Logoff dan shutdown Windows asli | NOT TESTED, hanya handler yang diuji |
| Monitor kedua | BLOCKED, hanya ada satu monitor |

### Diperbaiki di R.6

- Gelembung pesan pengguna tanpa batas di High Contrast. Sekarang bergaris warna teks sistem.
- Avatar Kaelo tetap Ember di High Contrast. Sekarang garis dan mata warna sistem.
- Compact bisa tertinggal di luar layar jika resolusi, taskbar, atau monitor berubah. Sekarang dikecilkan dan digeser seperlunya, posisi hasil drag tetap dipakai selama masih muat. Berlaku juga saat Kembali ke panduan.

Ketiganya punya regression test di `tests/test_widgets.py` dan `tests/test_compact_window.py`.
