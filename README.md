# Kaelo

AI Visual Tutor untuk Windows dan macOS. Kaelo menyorot tombol yang perlu diklik, dan pengguna tetap melakukan klik sendiri.

> **Status: Experimental, CP9 (siap untuk pengguna uji 18+).** Kaelo bisa memandu di jendela aplikasi apa pun. Dengan Gemini, cukup ketik tujuanmu di chat: Kaelo menebak aplikasinya, melihat jendelanya, menandai satu langkah setiap kali, lanjut sendiri setelah kamu klik, dan menjawab pertanyaanmu. Tanpa key, panduan memakai 6 langkah demo. Dukungan macOS 13+ lolos CI di macOS 15 Intel, tapi belum dicoba di iMac sungguhan.

## Dokumen

- [PRD.md](PRD.md): spesifikasi produk.
- [docs/DECISIONS.md](docs/DECISIONS.md): perubahan terhadap PRD. **Jika berbeda dengan PRD, ikuti dokumen ini.**
- [docs/DESIGN.md](docs/DESIGN.md): design system, dibaca sebelum mengubah UI.
- [docs/CHECKPOINTS.md](docs/CHECKPOINTS.md): progres dan bukti validasi.
- [docs/TESTING.md](docs/TESTING.md): cara menguji dan batas tiap jenis uji.

## Kebutuhan

| | Windows | macOS |
|---|---|---|
| Sistem | Windows 11 64-bit | macOS 13 Ventura atau lebih baru, Intel atau Apple Silicon |
| Python | 3.14 64-bit dari [python.org](https://www.python.org/downloads/windows/), diuji dengan 3.14.7 | 3.14 dari [python.org](https://www.python.org/downloads/macos/) (installer universal2) |
| Git | Git for Windows | Command Line Tools (`xcode-select --install`) |
| Izin | Tidak ada | Perekaman Layar (Screen Recording) untuk Terminal |

Untuk mode AI: API key Gemini (pengguna 18+). Langkah pasang di Mac ada di [Pasang di iMac](#pasang-di-imac-macos).

## Setup di Windows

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

Hasil yang benar di Windows: `1307 passed, 9 skipped` (9 test khusus Mac) dan `No broken requirements found.`

Uji jendela asli dan matriks resolusi dijelaskan di [docs/TESTING.md](docs/TESTING.md).

Test tidak membutuhkan API key atau internet, tidak menampilkan jendela, dan tidak mengambil screenshot layar.

## Menjalankan aplikasi

Dari folder project, dengan `.venv` aktif:

```powershell
$env:PYTHONPATH = "src"
python -m kaelo.main
```

Di Mac: `PYTHONPATH=src python -m kaelo.main` (lihat [Pasang di iMac](#pasang-di-imac-macos)).

Jendela Kaelo muncul di tengah layar. Enter mengirim, Shift+Enter membuat baris baru, Esc kembali dari Riwayat atau Pengaturan. Tanpa Gemini, jawabannya simulasi. Tutup dengan tombol X atau Ctrl+C di terminal.

Animasi bola berhenti sendiri saat Kaelo tidak aktif, dan bisa dimatikan di Pengaturan. Tampilan selalu gelap (Ember), termasuk title bar di Mac, kecuali High Contrast aktif.

### Menyambungkan Gemini

Khusus pengguna 18 tahun ke atas ([aturan Gemini API](https://aistudio.google.com/docs/terms)).

1. Buat API key di Google AI Studio.
2. Salin `.env.example` menjadi `.env` di folder project.
3. Isi `KAELO_PROVIDER=gemini` dan `GEMINI_API_KEY=` dengan key-mu. Jangan tempel key di chat atau commit.
4. Isi `GEMINI_PAID=true` hanya jika billing aktif. Selama false, dialog izin memperingatkan bahwa paket gratis boleh dipakai Google untuk melatih AI.
5. Opsional: `GEMINI_THINKING` (bawaan `low`). Lebih tinggi lebih lambat.
6. Jalankan Kaelo. Header menulis "AI: Gemini (...)". Kalau key kosong, Kaelo memakai demo dan alasannya tertulis di Pengaturan.

Dengan Gemini, **ketik tujuanmu di chat**, misalnya "Gimana cara pause lagu di Spotify?". Kaelo menebak aplikasinya dari tujuan, lalu langsung memandu:

- Pertama kali, Kaelo meminta izin sekali (18+ dan privasi Gemini). Izin disimpan di `%APPDATA%\Kaelo\consent.json` (Windows) atau `~/Library/Application Support/Kaelo/consent.json` (Mac) dan bisa dicabut di **Pengaturan**.
- Kalau Kaelo tidak yakin aplikasinya, muncul pilihan jendela dengan tebakannya sudah terpilih.
- Kalau aplikasinya belum dibuka, Kaelo memintamu membukanya dan mulai sendiri begitu jendelanya muncul (paling lama 90 detik).
- Pengelola password, layar keamanan Windows, serta Keychain Access dan dialog password macOS tidak pernah dilihat.
- Selama berpikir, compact menampilkan kata yang bergilir dan tahap yang sedang terjadi, misalnya "Menunggu jawaban Gemini".
- **Tanya Kaelo** di kotak bawah compact, misalnya "tombolnya yang mana?". Kaelo melihat jendela yang sama, menjawab singkat, dan memindah lingkaran ke elemen yang dimaksud. Tidak menemukan tombolnya? Tekan **Tidak ketemu**.
- Saat Kaelo belum bisa memastikan hasilnya, ia bertanya. Jawab **Ya, berhasil** atau **Belum**.
- **Klik saja di aplikasinya.** Kaelo memeriksa jendelanya sekali per detik di komputer ini dan memberi langkah berikutnya sendiri setelah tampilannya berubah. Kalau Kaelo diam, tekan **Sudah kuklik**. Bisa dimatikan di Pengaturan.

Kaelo membawa jendela pilihanmu ke depan dan melingkari tombolnya. Kalau kamu pindah ke aplikasi lain, lingkarannya hilang dan Kaelo mengecil menjadi bola kecil. Klik bolanya untuk kembali. Lingkaran ikut bergeser saat jendelanya dipindah.

Tombol di compact saat memakai Gemini:

| Tombol | Fungsi |
|---|---|
| **Sudah kuklik** | Cadangan bila Kaelo belum lanjut sendiri setelah kamu klik |
| **Periksa lagi** | Kaelo melihat lagi langkah yang sama, misalnya bila lingkarannya meleset |
| **Tidak ketemu** | Kaelo mencari cara lain untuk menunjukkan elemennya |
| **Ya, berhasil** / **Belum** | Muncul saat Kaelo belum bisa memastikan hasilnya sendiri |
| **Jeda** / **Akhiri** | Berhenti melihat dan mengirim. Akhiri menutup panduan dan menulis ringkasannya |

Setiap langkah, jawaban, atau pemeriksaan ulang adalah satu permintaan AI (sekitar Rp25 pada paket berbayar). Paling banyak 20 permintaan per sesi sebelum Kaelo bertanya. Total sejak Kaelo dibuka ada di **Pengaturan > Pemakaian AI**.

### Simulasi panduan (tanpa key)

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

## Pasang di iMac (macOS)

Untuk iMac dengan macOS 13 Ventura atau lebih baru. Semua perintah diketik di aplikasi **Terminal** (Launchpad > Lainnya > Terminal), satu per satu.

### 1. Git dan Python 3.14

1. Pasang Git lewat Command Line Tools. Kalau muncul jendela pemasangan, klik **Install** dan tunggu selesai:

   ```bash
   xcode-select --install
   ```

2. Unduh **macOS 64-bit universal2 installer** Python 3.14 dari [python.org](https://www.python.org/downloads/macos/), lalu jalankan file `.pkg`-nya.
3. Setelah selesai, buka folder **Applications > Python 3.14** dan klik dua kali **Install Certificates.command**. Tanpa ini, koneksi HTTPS ke Gemini bisa gagal.
4. Cek. Hasilnya harus diawali `Python 3.14`:

   ```bash
   python3.14 --version
   ```

### 2. Ambil kode dari GitHub

Repo Kaelo private, jadi GitHub meminta **token**, bukan password akun.

1. Di GitHub (browser): foto profil > **Settings** > **Developer settings** > **Personal access tokens** > **Fine-grained tokens** > **Generate new token**.
2. Isi nama (misalnya `imac-kaelo`) dan masa berlaku. **Repository access**: *Only select repositories*, pilih `kaelo`. **Permissions** > **Contents**: *Read-only*. Klik **Generate token** dan salin token-nya (hanya tampil sekali).
3. Clone ke folder Documents:

   ```bash
   cd ~/Documents
   git clone https://github.com/wh1techapel/kaelo.git
   cd kaelo
   ```

   Saat diminta, **Username** diisi username GitHub-mu dan **Password** diisi token tadi. Mac menyimpannya di Keychain, jadi tidak ditanya lagi.

### 3. Virtual environment dan paket

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip==26.3
python -m pip install -r requirements.txt
```

Di Mac otomatis terpasang PySide6 6.11 dan pyobjc (D-021 di `docs/DECISIONS.md`). Setiap membuka Terminal baru, masuk lagi ke folder dan aktifkan venv:

```bash
cd ~/Documents/kaelo
source .venv/bin/activate
```

### 4. File `.env` dengan key baru

Buat **key baru** khusus iMac di [Google AI Studio](https://aistudio.google.com/), jangan memakai ulang key dari Windows, supaya masing-masing bisa dicabut sendiri. Khusus pengguna 18+.

```bash
cp .env.example .env
open -e .env
```

Di TextEdit isi `KAELO_PROVIDER=gemini` dan `GEMINI_API_KEY=` dengan key baru, tanpa tanda kutip dan tanpa spasi. Simpan (Cmd+S) lalu tutup. Jangan tempel key di chat atau commit.

### 5. Izin Perekaman Layar

Kaelo dijalankan dari Terminal, jadi yang diberi izin adalah **Terminal**.

1. Munculkan dialog izin:

   ```bash
   PYTHONPATH=src python -m kaelo.doctor --request-permission
   ```

2. Di dialog macOS pilih **Open System Settings**. Atau buka sendiri **System Settings > Privacy & Security > Screen Recording** (Pengaturan Sistem > Privasi & Keamanan > Perekaman Layar).
3. Nyalakan **Terminal**. Kalau macOS menawarkan **Quit & Reopen**, terima.
4. Tutup Terminal sepenuhnya (Cmd+Q), buka lagi, lalu masuk ke folder dan aktifkan venv seperti di langkah 3.

### 6. Cek, lalu jalankan

Buka satu aplikasi lain dulu, misalnya Safari, lalu:

```bash
PYTHONPATH=src python -m kaelo.doctor --capture
```

Hasil yang benar diakhiri `Hasil: semua siap.` Baris **GAGAL** atau **CEK** selalu disertai cara memperbaikinya. Gambar uji hanya ada di memori dan langsung dibuang.

Jalankan Kaelo:

```bash
PYTHONPATH=src python -m kaelo.main
```

Tutup dengan tombol merah di kiri atas, Cmd+Q, atau Ctrl+C di Terminal.

### Memperbarui

```bash
cd ~/Documents/kaelo
source .venv/bin/activate
git pull
python -m pip install -r requirements.txt
```

### Bedanya dengan Windows

- Kaelo membawa **aplikasinya** ke depan, bukan satu jendela. Kalau aplikasinya punya beberapa jendela, klik jendela yang dipilih supaya di depan.
- Jendela yang diperkecil ke Dock, aplikasi yang disembunyikan (Cmd+H), dan jendela di Space lain sama-sama dianggap tidak terlihat. Buka sendiri jendelanya, lalu Lanjutkan.
- Pengaturan sistem "Reduce motion" belum terbaca (Qt 6.11). Matikan animasi lewat **Pengaturan** Kaelo.
- Keychain Access, aplikasi Passwords, dialog password sistem, dan pengelola password versi Mac tidak pernah dilihat.

## Diagnosis

`python -m kaelo.doctor` memeriksa sistem, Python, venv, paket, Qt, dan `.env` (key tidak ditampilkan). Di Mac juga izin Perekaman Layar, jumlah jendela (tanpa judul), dan waktu input terakhir. Jalankan dengan `PYTHONPATH` ke `src`, seperti Kaelo. Tidak ada yang dikirim atau ditulis ke disk.

## Troubleshooting

**`py -3.14` tidak ditemukan.** Jalankan `py -0p` untuk melihat Python yang terpasang. Jika 3.14 tidak ada, install dari python.org.

**`Activate.ps1` diblokir.** Aktivasi tidak wajib dan policy PowerShell tidak perlu diubah. Panggil Python milik venv secara langsung:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

**`No module named kaelo`.** `PYTHONPATH` hanya berlaku di terminal tempat kamu mengesetnya. Jalankan lagi `$env:PYTHONPATH = "src"` dari folder project.

**`python` memakai versi yang salah.** Venv belum aktif. Aktifkan dulu atau pakai perintah langsung di atas.

**Header menulis "Mode demo" padahal sudah mengisi `.env`.** Buka Pengaturan. Alasannya tertulis di Provider AI, misalnya `GEMINI_API_KEY` masih kosong.

**"Gemini sedang sibuk melayani banyak orang".** Server Gemini menolak sementara (503). Kaelo sudah mencoba sekali lagi otomatis. Tunggu sebentar lalu tekan Coba lagi.

**"Kuota atau batas kecepatan Gemini habis".** Paket gratis punya batas per menit dan per hari. Tunggu, atau aktifkan billing di Google AI Studio.

**Kaelo tidak lanjut sendiri setelah klik.** Perubahannya mungkin terlalu kecil, atau aplikasinya baru berubah lebih dari 3 detik kemudian. Tekan **Sudah kuklik**. Pastikan "Lanjut sendiri setelah kamu klik" aktif di Pengaturan.

**"Ada jendela lain di atasnya".** Kaelo hanya melihat jendela yang tidak tertutup aplikasi lain. Klik jendela aplikasinya supaya di depan, lalu Coba lagi.

**Lingkaran meleset.** Tekan **Periksa lagi**, atau tanya "tombolnya yang mana?" di Tanya Kaelo.

### Di Mac

**`python3.14: command not found`.** Python dari python.org belum terpasang, atau Terminal dibuka sebelum pemasangan selesai. Pasang lagi, lalu buka Terminal baru.

**`xcrun: error: invalid active developer path`.** Command Line Tools belum terpasang. Jalankan `xcode-select --install`.

**Clone ditolak (`Authentication failed`).** Password akun tidak bisa dipakai, pakai token (langkah 2). Kalau token lama tersimpan dan sudah kedaluwarsa, hapus entri `github.com` di aplikasi Keychain Access, lalu clone lagi.

**"Mac ini belum mengizinkan Kaelo melihat layar".** Izin Perekaman Layar untuk Terminal belum menyala, atau Terminal belum dibuka ulang setelah izin diberikan. Ulangi langkah 5. Cek dengan `PYTHONPATH=src python -m kaelo.doctor`.

**Terminal tidak ada di daftar Perekaman Layar.** Jalankan `PYTHONPATH=src python -m kaelo.doctor --request-permission` sekali, lalu buka lagi daftarnya.

**`No module named kaelo` di Mac.** Perintahnya harus diawali `PYTHONPATH=src` dan dijalankan dari folder `kaelo`.

**Diagnosis menulis "Gambar ... tampak kosong".** Izinnya belum aktif untuk proses ini. Tutup Terminal dengan Cmd+Q, buka lagi, lalu jalankan ulang.

## Privasi, biaya, dan batasan

### Alur data

| Data | Di mana | Dikirim ke Gemini? |
|---|---|---|
| Gambar jendela aplikasi yang dipandu | Memori, dibuang setelah dipakai | Ya: saat panduan mulai, saat tampilan berubah setelah kamu klik, saat Sudah kuklik, Periksa lagi, Tidak ketemu, atau Tanya Kaelo |
| Gambar kecil untuk deteksi klik (sekali per detik) | Memori, langsung dibuang | Tidak |
| Tujuan dan pertanyaan yang kamu ketik | Memori, hilang saat Kaelo ditutup | Ya, bersama gambarnya |
| Judul dan daftar jendela | Hanya dibaca di komputer ini | Tidak |
| Waktu input terakhir (bukan isi atau posisi) | Dibaca saat menunggu klik | Tidak |
| Tanda izin (`consent.json`: versi, jenis, tanggal) | `%APPDATA%\Kaelo` (Windows), `~/Library/Application Support/Kaelo` (Mac) | Tidak |
| Log | Terminal, hanya state, jenis error, dan durasi | Tidak |

### Ketentuan

- Tanpa key, Kaelo tidak memanggil API dan tidak ada biaya. Dengan Gemini, gambar jendela aplikasi yang dipandu dikirim hanya selama panduan, setelah izin (sekali, bisa dicabut).
- Kaelo tidak pernah mengklik, mengetik, membuka aplikasi, atau menjalankan perintah. Keluaran AI hanya teks dan kotak.
- Pengelola password, layar keamanan Windows, serta Keychain Access dan dialog password macOS tidak pernah dilihat. Bila judul jendela tampak seperti layar login, password, atau pembayaran, Kaelo memperingatkan. Banyak aplikasi tidak mengubah judulnya, jadi tekan **Jeda** sendiri sebelum memasukkan data rahasia.
- Tebakan aplikasi dari tujuanmu dibuat di komputer ini. Daftar dan judul jendela tidak dikirim.
- Satu-satunya file yang ditulis Kaelo adalah tanda izin (`consent.json`), tanpa tujuan, judul, atau gambar.
- Overlay tidak membaca layar, mouse, atau keyboard. Kaelo tidak memakai hook global.
- Teks tujuan yang kamu ketik hanya ada di memori dan hilang saat aplikasi ditutup.
- Provider default adalah `mock`.
- Gemini **khusus developer serta pengguna 18+**, mengikuti [terms Gemini API](https://aistudio.google.com/docs/terms).
- Pada paket Gemini gratis, gambar yang dikirim dapat dipakai Google untuk pengembangan produk dan dibaca reviewer manusia. Paket berbayar disarankan.
- Simpan API key hanya di `.env`. File itu sudah diabaikan Git.
- Jangan commit screenshot pribadi. Alat uji di `tools/qa` bisa menyimpan gambar ke `debug/`, yang diabaikan Git.

### Batasan yang diketahui

- Gemini kadang menunjuk tombol yang salah atau meleset. Periksa lagi dan Tanya Kaelo membantu, tapi tidak menjamin.
- Deteksi klik bisa terlewat untuk perubahan sangat kecil atau lambat, dan hover pada tombol yang membesar bisa terbaca sebagai klik (paling banyak 1 permintaan per langkah).
- Peringatan layar sensitif hanya membaca judul jendela.
- Diuji di Windows 11, satu monitor, skala 150%. Monitor kedua dan screen reader belum diuji.
- macOS: test otomatis lolos di macOS 15 Intel (CI). Pemakaian di iMac sungguhan, overlay klik tembus di Mac, dan waktu input tanpa izin Input Monitoring belum diuji.
