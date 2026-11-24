# Kaelo di macOS (iMac)

Panduan memasang dan menjalankan Kaelo di Mac dengan **macOS 13 Ventura atau lebih baru** (Intel atau Apple Silicon). Semua perintah diketik di aplikasi **Terminal** (Launchpad > Lainnya > Terminal), satu per satu.

> Status: test otomatis lolos di macOS 15 Intel (CI), tapi belum pernah dicoba di iMac sungguhan. Kalau ada langkah yang gagal, jalankan [diagnosis](#diagnosis) dan kirim hasilnya.

## Ringkas: menjalankan Kaelo

Setelah pemasangan di bawah selesai, buka Finder > **Documents** > **kaelo**, lalu **klik dua kali `Kaelo.command`**. Terminal terbuka sendiri dan Kaelo muncul. Tidak perlu mengetik perintah.

Supaya lebih cepat:

- **Dock:** seret `Kaelo.command` ke Dock, di sisi kanan dekat Trash. Sesudahnya cukup sekali klik.
- **Ketik `kaelo` di Terminal:** jalankan sekali perintah ini, lalu buka Terminal baru:

  ```bash
  echo "alias kaelo='~/Documents/kaelo/Kaelo.command'" >> ~/.zshrc
  ```

Pertama kali, macOS mungkin bertanya apakah Terminal boleh membuka folder Documents. Pilih **OK**.

Tutup Kaelo dengan tombol merah di kiri atas, Cmd+Q, atau Ctrl+C di Terminal. Jendela Terminal boleh ditutup sesudahnya.

## Lokasi file `.env`

Key Gemini disimpan di file `.env` di **folder utama project**, sejajar dengan `README.md` dan `.env.example`:

```text
~/Documents/kaelo/.env
```

Lengkapnya `/Users/<nama-akun-mac>/Documents/kaelo/.env`. Isinya minimal dua baris ini, dengan key baru dari [Google AI Studio](https://aistudio.google.com/):

```text
KAELO_PROVIDER=gemini
GEMINI_API_KEY=key-baru-di-sini
```

Nama file yang diawali titik disembunyikan Finder. Untuk melihatnya di Finder tekan **Cmd+Shift+.** (titik). Cara termudah membukanya lewat Terminal, lihat [langkah 4](#4-isi-env-dengan-key-gemini).

`.env` tidak ikut ke GitHub (diabaikan Git), jadi file ini dibuat sendiri di iMac.

## Pasang pertama kali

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

### 2. Clone dari GitHub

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

Masih di folder `~/Documents/kaelo`:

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

### 4. Isi `.env` dengan key Gemini

Buat **key baru** khusus iMac di [Google AI Studio](https://aistudio.google.com/). Jangan memakai ulang key dari Windows, supaya masing-masing bisa dicabut sendiri. Khusus pengguna 18+.

Dari folder `~/Documents/kaelo`:

```bash
cp .env.example .env
open -e .env
```

TextEdit terbuka. Ubah dua baris ini:

- `KAELO_PROVIDER=mock` menjadi `KAELO_PROVIDER=gemini`
- `GEMINI_API_KEY=` diisi key baru, langsung setelah tanda `=`, tanpa tanda kutip dan tanpa spasi

Kalau billing Gemini aktif, ubah juga `GEMINI_PAID=false` menjadi `GEMINI_PAID=true`. Simpan (Cmd+S) lalu tutup TextEdit. Jangan tempel key di chat atau commit.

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

Jalankan Kaelo dengan klik dua kali `Kaelo.command` di folder `kaelo`, atau dari Terminal:

```bash
./Kaelo.command
```

Header Kaelo menulis "AI: Gemini (...)" kalau `.env` sudah benar. Kalau menulis "Mode demo", alasannya ada di Pengaturan.

## Memperbarui

```bash
cd ~/Documents/kaelo
source .venv/bin/activate
git pull
python -m pip install -r requirements.txt
```

`.env` dan izin tetap tersimpan, tidak perlu diulang.

## Bedanya dengan Windows

- Kaelo membawa **aplikasinya** ke depan, bukan satu jendela. Kalau aplikasinya punya beberapa jendela, klik jendela yang dipilih supaya di depan.
- Jendela yang diperkecil ke Dock, aplikasi yang disembunyikan (Cmd+H), dan jendela di Space lain sama-sama dianggap tidak terlihat. Buka sendiri jendelanya, lalu Lanjutkan.
- Pengaturan sistem "Reduce motion" belum terbaca (Qt 6.11). Matikan animasi lewat **Pengaturan** Kaelo.
- Keychain Access, aplikasi Passwords, dialog password sistem, dan pengelola password versi Mac tidak pernah dilihat.
- Tanda izin Kaelo disimpan di `~/Library/Application Support/Kaelo/consent.json`.

## Diagnosis

```bash
cd ~/Documents/kaelo
source .venv/bin/activate
PYTHONPATH=src python -m kaelo.doctor
```

Memeriksa macOS, Python, venv, paket, Qt, `.env` (key tidak ditampilkan), izin Perekaman Layar, jumlah jendela (tanpa judul), dan waktu input terakhir. Tidak ada yang dikirim atau ditulis ke disk. Tambahkan `--capture` untuk mencoba mengambil satu gambar jendela (hanya di memori).

## Troubleshooting

**`python3.14: command not found`.** Python dari python.org belum terpasang, atau Terminal dibuka sebelum pemasangan selesai. Pasang lagi, lalu buka Terminal baru.

**`xcrun: error: invalid active developer path`.** Command Line Tools belum terpasang. Jalankan `xcode-select --install`.

**Clone ditolak (`Authentication failed`).** Password akun tidak bisa dipakai, pakai token (langkah 2). Kalau token lama tersimpan dan sudah kedaluwarsa, hapus entri `github.com` di aplikasi Keychain Access, lalu clone lagi.

**`No module named kaelo`.** Perintahnya harus diawali `PYTHONPATH=src` dan dijalankan dari folder `~/Documents/kaelo`. `Kaelo.command` sudah melakukan keduanya.

**`Kaelo.command` tidak mau dibuka ("permission denied" atau terbuka di TextEdit).** Jalankan sekali `chmod +x ~/Documents/kaelo/Kaelo.command`, lalu klik dua kali lagi.

**`Kaelo.command` menulis "Kaelo belum terpasang di folder ini".** Langkah 3 (venv dan paket) belum dikerjakan di folder itu.

**Header menulis "Mode demo" padahal `.env` sudah diisi.** Pastikan file bernama persis `.env` (bukan `.env.txt`) di `~/Documents/kaelo`, isinya `KAELO_PROVIDER=gemini`, dan key tidak diberi tanda kutip. `PYTHONPATH=src python -m kaelo.doctor` menulis alasannya.

**"Mac ini belum mengizinkan Kaelo melihat layar".** Izin Perekaman Layar untuk Terminal belum menyala, atau Terminal belum dibuka ulang setelah izin diberikan. Ulangi langkah 5.

**Terminal tidak ada di daftar Perekaman Layar.** Jalankan `PYTHONPATH=src python -m kaelo.doctor --request-permission` sekali, lalu buka lagi daftarnya.

**Diagnosis menulis "Gambar ... tampak kosong".** Izinnya belum aktif untuk proses ini. Tutup Terminal dengan Cmd+Q, buka lagi, lalu jalankan ulang.

Masalah yang sama dengan Windows (Gemini sibuk, kuota habis, lingkaran meleset, Kaelo tidak lanjut sendiri) ada di [Troubleshooting README](README.md#troubleshooting).
