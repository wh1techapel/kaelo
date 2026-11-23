# Design system Kaelo: Ember

Baca sebelum mengubah UI. Arah visual berasal dari gambar referensi pemilik (22 November 2026, D-010) dan diperiksa dengan skill [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill). Semua nilai ada di `src/kaelo/ui/theme.py`, kecuali warna dua SVG di `assets/icons`.

![Render aplikasi](design/ember-home.png)

## Arah

- **Bola orange adalah Kaelo.** Bukan dekorasi: ia wajah, status, dan transisi aplikasi.
- **Karakter:** gelap, hangat, hidup, fokus ke percakapan. Bukan dashboard.
- **Glow hanya milik Kaelo:** bola, tepi composer, dan pendar tipisnya. Komponen lain tidak menyala.
- **Motif sudut bidik:** hanya untuk langkah sekarang dan target di overlay.
- **Tanpa:** emoji, card berlebihan, animasi lain yang tidak menjelaskan keadaan.

## Kaelo si bola

| Keadaan | Kapan | Tampak |
|---|---|---|
| `IDLE` | Santai | Bernapas, cahaya mengalir, berkedip, melirik kursor di dalam jendela Kaelo |
| `LISTENING` | Pengguna mengetik | Melihat ke composer, mengikuti caret |
| `THINKING` | Menunggu jawaban | Melirik ke atas, aliran dan pendar lebih cepat |
| `HAPPY` | Jawaban tiba | Melompat kecil, mata tersenyum 1,7 detik |

| Adegan | Letak bola |
|---|---|
| Home | Terbit di bawah sapaan, wajah di atas composer |
| Percakapan | Meluncur turun, mengintip di atas composer |
| Riwayat, Pengaturan | Tenggelam, tersisa pendar |
| Compact | Terbit di bawah, wajah di atas kotak tanya. Di bawah tinggi 440 hanya pendar |

Aturan gerak:

- Semua gerak memakai pegas atau bisa dipotong. State tidak boleh menunggu animasi selesai.
- 60 FPS hanya untuk gerak cepat, 20 FPS untuk bernapas.
- **0 frame** saat jendela tidak aktif, di-minimize, tersembunyi, reduced motion, atau animasi dimatikan.
- High Contrast: garis warna sistem, tanpa glow dan gerak.
- Compact window memakai `OrbView` yang sama dengan beranda, bukan wajah baru. Gerak hanya saat compact aktif, jadi 0 CPU saat pengguna bekerja di aplikasi lain.

## Warna

| Token | Hex | Dipakai untuk |
|---|---|---|
| `background` | `#0B0604` | Langit, title bar |
| `text` (Cream) | `#EEDFC7` | Teks utama |
| `muted_text` | `#D9A97E` | Keterangan |
| Orange | `#CE7F20` | Aksi utama, highlight overlay, logo |
| `focus` | `#F0A24E` | Fokus, seleksi |
| Olive | `#607938` | Tombol kirim, progress |
| `secondary_text` | `#9DAA5C` | Ikon chip, label Kaelo, status |
| Brown | `#533416` | Gelembung pengguna, garis luar highlight |

- Teks di atas kaca diuji terhadap bagian bola paling terang. Jangan menurunkan `Glass.*_ALPHA` tanpa test.
- Teks langsung di atas bola wajib lolos test kontras piksel di `tests/test_main_window.py`. Kalau tidak lolos, beri alas.
- Komponen tidak boleh berisi hex, ada test-nya.

## Token

| Kelompok | Nilai |
|---|---|
| `FontSize` | Hero 39 (rapat 24), Display 24, Guide 19, Step 15, Brand 14, Lead 12, Body 10.5, Caption 10 (point) |
| `Space` | 4, 8, 12, 16, 20, 32, 40 |
| `Radius` | Kontrol 6, langkah 8, kirim 10, badge 11, pesan 12, chip 22 (rapat 16), composer 20 |
| `ControlHeight` | Normal 36, ikon 40, chip 44 (rapat 32), teks header rapat 28 |

Mode rapat main window aktif di bawah tinggi 560 atau lebar 760.

## Compact window

![Render compact window](design/compact-window.png)

Sejak CP4 compact adalah mini beranda (arah A, dipilih pemilik). Menggantikan desain R.4 yang memakai pill status, kartu langkah, dan dua tombol biasa.

- Lebar 340, tinggi awal 560. Urutan: Jeda, Perbesar, Akhiri (header, bisa di-drag), progres, langkah dan mini-chat (scroll), wajah Kaelo, kotak tanya, tanda aplikasi yang dilihat.
- Instruksi ditulis langsung di atas langit dengan `FontSize.GUIDE`, tanpa kartu dan tanpa garis pembatas.
- Progres memakai `StepDots`: titik lewat (olive), titik sekarang lebih panjang (orange), sisanya (border). Nomor langkah juga tertulis.
- Satu `PRIMARY`: Lanjut saat berjalan, Lanjutkan saat terjeda. Kembali, Ulangi, Jeda, Perbesar, Akhiri memakai `GHOST`.
- R.3, hanya yang dibaca saat panduan yang tampil:
  - DEMO cukup sebagai tanda di baris langkah ("Langkah 2 dari 6 · DEMO"), bukan kalimat status.
  - Tidak ada status "menunggu kamu klik". Tombolnya sudah mengatakan itu. Status hanya untuk Terjeda, error, dan pemberitahuan.
  - Alasan langkah dilipat di **Kenapa?** (`GHOST`), tertutup lagi di langkah berikutnya.
  - Mini-chat hanya menampilkan tanya-jawab yang diketik di compact. Tujuan dari jendela utama tidak diulang.
  - Penghitung permintaan AI hanya tampil bila sisanya 5 atau kurang.
  - Ambil contoh layar hanya di mode demo. Mode AI sudah melihat jendela setiap langkah.
  - Baris bawah: "Kaelo melihat Spotify" (D-016). Rincian pengiriman ada di tooltip dan nama aksesibel.
- Teks berhenti sebelum halo Kaelo (`MESSAGE_CLEARANCE`), seperti percakapan di beranda.
- Di bawah tinggi 440 judul memakai `step` dan wajah Kaelo disembunyikan, bukan tombol atau status privasi.
- Mode AI (CP5): tombol menjadi **Sudah kuklik** (`PRIMARY`) dan **Periksa lagi**. Kembali disembunyikan karena AI tidak bisa memutar balik aplikasi. Saat menunggu, tombol nonaktif. Langkah pertama tanpa tombol. Error memakai role `error` dengan satu tombol pemulihan.

- CP7: saat Kaelo mengawasi perubahan, di atas tombol tertulis "Klik saja di {aplikasi}. Kaelo lanjut sendiri." (caption) dan Sudah kuklik turun menjadi `SECONDARY`. Tidak ada `PRIMARY` saat itu: aksi utamanya klik di aplikasi. Hint dan tombol tidak pernah menghapus pemberitahuan di baris status.

- Tanya Kaelo (mode AI): jawaban berlabel "Kaelo". Saat menunggu jawaban, indikator berpikir kecil tampil di area langkah dengan tahap "Melihat jendela untuk menjawab", dan kotak tanya nonaktif.
- CP8: langkah `verify` memakai **Ya, berhasil** (`PRIMARY`) dan **Belum** (`GHOST`). **Tidak ketemu** (`GHOST`) ada di baris tombol langkah AI biasa.

## Indikator berpikir (R.2)

- Menggantikan instruksi selama Kaelo berpikir, supaya instruksi lama tidak terbaca seolah masih berlaku.
- Baris atas: percik enam sinar (orange, berdenyut dan berputar pelan), kata kerja bergilir tiap 2,6 detik dengan pudar 0,28 detik dan kilau cream yang berjalan, lalu detik yang lewat mulai detik ke-3.
- Baris bawah (caption): tahap yang benar-benar terjadi, misalnya "Membawa Spotify ke depan", "Melihat perubahan di Spotify" (CP7), "Menunggu jawaban Gemini", "Gemini sedang sibuk, mencoba sekali lagi". Setelah 15 detik ditambah kalimat bahwa ini lebih lama dari biasanya.
- 30 FPS, dan tetap berjalan walau compact tidak aktif, karena Kaelo sendiri yang membawa aplikasi target ke depan saat berpikir. Bola compact ikut boleh bergerak selama `THINKING`. Timer mati begitu indikator tersembunyi.
- Reduced motion, animasi dimatikan, atau High Contrast: kata tetap "Berpikir…", tanpa kilau dan denyut. Detik dan tahap tetap diperbarui.
- Screen reader hanya diberi tahu tahapnya, bukan setiap kata bergilir.
- Bola kecil (saat pengguna di aplikasi lain) diberi busur orange yang berputar selama berpikir.
- Teks privasi berubah sesuai mode. Mode AI tidak boleh menulis "tidak dikirim".

## Highlight dan bola Kaelo (CP6)

- Highlight adalah elips oranye yang melingkari target, dengan garis luar brown untuk aplikasi terang dan pendar tiga lapis yang hanya mengarah ke luar. Target sangat besar memakai bingkai sudut 12.
- Label berbentuk pil oranye, teks deep brown, berisi nomor langkah dan nama target.
- Saat pengguna di aplikasi lain, compact diganti bola Kaelo 44 px dengan pendar tipis di pojok kanan atas posisi compact. Bola tidak merebut fokus dan tidak ada di taskbar.

## Izin dan panduan terjeda

![Render dialog izin](design/consent-dialog.png)

- Dialog izin: penjelasan bisa scroll, Batal dan Mulai tidak. Centang selalu kosong saat dibuka.
- R.4: izin cukup sekali ("jangan tanya lagi"). Sesudahnya dialog yang sama hanya muncul sebagai pemilih aplikasi ("Aplikasi mana yang ingin dibantu?") tanpa bagian izin, saat Kaelo tidak yakin. Jendela yang ditebak dari tujuan sudah terpilih.
- Mulai tidak dinonaktifkan. Tanpa centang muncul error di bawahnya dan sesi ditolak.
- Di layar pendek fokus awal ke penjelasan, supaya fokus tidak tersembunyi.
- Saat terjeda di main: label Panduan terjeda, Kembali ke panduan (`PRIMARY`), dan Akhiri ada di header semua adegan.
- Highlight simulasi selalu berlabel DEMO dan bilang bukan tombol asli.

## Komponen

| Kebutuhan | Pakai |
|---|---|
| Teks apa pun | `TextLabel(text, role)`, selalu plain text |
| Tombol teks | `create_button(text, variant)` |
| Tombol berikon | `IconButton(icon, variant, text)`. Tanpa teks wajib accessible name dan tooltip statis |
| Aksi utama | `PRIMARY`, satu per layar |
| Aksi tegas lain | `STRONG` |
| Navigasi | `GHOST` |
| Quick action | `CHIP` |
| Kirim | `SEND` |
| Area scroll di atas bola | `ContentScroll` |
| Kaca melayang | `ElevatedSurface` |
| Input singkat | `Composer(short=True)` |
| Ganti peran tombol | `set_variant(button, variant)` |
| Error field | `set_error(field, True)` ditambah `TextLabel(..., "error")` |
| Status | `StatusBadge`, titik dan teks |
| Langkah | `StepPanel` |

## Aturan

- Setiap input punya accessible name. Kontrol nonaktif punya alasan tertulis.
- Kontrol sesi dan status privasi tidak ikut scroll.
- Koneksi signal tanpa lambda yang memegang `self` (D-008).
- `setToolTip` hanya untuk teks statis, karena tooltip merender HTML.
- `styleHints().accessibility()`: simpan referensi ke styleHints, kalau tidak objeknya hilang.

## Untuk checkpoint berikutnya

- **CP4:** saat panduan tersedia, tombol mulai tidak dinonaktifkan hanya karena input kurang. Tampilkan error di bawah field, jangan hapus input. Start tetap ditolak tanpa consent (FR-03).
- **CP5:** loading dan error menetap sampai selesai, selalu ada aksi pemulihan.
