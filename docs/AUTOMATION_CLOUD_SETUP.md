# Panduan Automatisasi Cloud Gratis (GitHub Actions — Laptop Mati Tetap Jalan)

Workflow [daily_shorts.yml](file:///c:/Code/remo/.github/workflows/daily_shorts.yml) akan memproduksi 1 video YouTube Shorts setiap hari pukul **08:00 WIB** (`01:00 UTC`) di server Linux GitHub, lolos **Strict QA Gate 3-titik + Vision QA**, lalu mengunggahnya ke **YouTube Shorts** dan/atau mengirim **preview + MP4 ke Telegram** di HP Anda.

---

## 1. Tambahkan `GEMINI_API_KEY` (Wajib)

Buka repositori GitHub Anda → **Settings → Secrets and variables → Actions → New repository secret**:

- `GEMINI_API_KEY` → tempel API key Gemini dari `.env` lokal Anda.

---

## 2. Notifikasi & Kirim MP4 Langsung ke HP via Bot Telegram *(2 Menit, Paling Praktis)*

Supaya file MP4, gambar `preview_sheet.png`, judul, deskripsi, dan hashtag langsung masuk ke HP tiap pagi (siap repost 1 klik ke TikTok/Reels/Shorts):

1. Buka Telegram, cari **`@BotFather`**, kirim `/newbot`, ikuti instruksi sampai mendapat token bot (`123456:ABC...`).
2. Kirim 1 pesan bebas (misal `halo`) ke bot baru Anda.
3. Buka di browser: `https://api.telegram.org/bot<TOKEN_BOT_ANDA>/getUpdates`, lalu salin angka `"id"` di dalam `"chat": {"id": ...}`.
4. Tambahkan di **GitHub Secrets**:
   - `TELEGRAM_BOT_TOKEN` → token dari `@BotFather`
   - `TELEGRAM_CHAT_ID` → angka chat ID Anda

---

## 3. Auto-Upload ke YouTube Shorts *(Opsional, YouTube Data API v3 Gratis)*

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat/pilih project → aktifkan **YouTube Data API v3**.
2. Buka **Google Auth Platform / OAuth consent screen**:
   - Pilih **External**, isi nama aplikasi, tambahkan email akun YouTube Anda di **Test users**.
   - **Penting:** Untuk penggunaan jangka panjang agar *refresh token* tidak kedaluwarsa tiap 7 hari, pertimbangkan publikasikan status consent screen (atau jalankan ulang wizard saat token kadaluarsa).
3. Buka **Credentials → Create Credentials → OAuth client ID** → pilih **Desktop app** → catat **Client ID** dan **Client Secret**.
4. Isi sementara `YOUTUBE_CLIENT_ID` dan `YOUTUBE_CLIENT_SECRET` di `.env` lokal, lalu jalankan sekali di laptop:
   ```powershell
   & "c:\Code\remo\.venv\Scripts\python.exe" -u auto_pipeline.py --auth-youtube
   ```
5. Browser akan terbuka → login akun YouTube channel Anda → skrip akan mencetak **`YOUTUBE_REFRESH_TOKEN`**.
6. Tambahkan di **GitHub Secrets**:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
   - `YOUTUBE_PRIVACY` → `private` *(default aman)*, `unlisted`, atau `public`
   - `YOUTUBE_PUBLISH_OFFSET_HOURS` → *(opsional, misal `6` agar otomatis terjadwal tayang 6 jam setelah diunggah)*

> **Catatan Penting Kebijakan YouTube API:**
> Proyek Google Cloud baru yang belum lolos *YouTube API Compliance Audit* (pengajuan gratis ke Google) akan mengunci video hasil auto-upload di status **`Private`**. Anda tetap menerima video lengkap dengan judul, deskripsi & hashtag sudah terpasang di **YouTube Studio HP**, tinggal 1 tap ubah ke *Public* atau *Schedule* sampai audit disetujui.

---

## 4. Push ke GitHub & Uji Coba Pertama

Setelah Anda siap mendorong perubahan ini ke repositori `origin`:

```powershell
git add .
git commit -m "feat(autopilot): tambah GitHub Actions daily shorts autopilot"
git push
```

Lalu buka tab **Actions → Daily Diorama Shorts Autopilot → Run workflow** di GitHub untuk mengetes 1 video pertama secara manual. Hasil MP4, `preview_sheet.png`, dan `QA_REPORT.md` juga tersimpan otomatis selama **14 hari** di bagian **Artifacts**.

## 5. Cara Mengisi Antrean Topik

Edit [topics_queue.json](file:///c:/Code/remo/topics_queue.json). Setiap kali workflow berhasil, status topik berubah dari `"pending"` menjadi `"done"` otomatis. Jika semua topik habis, sistem otomatis meminta Gemini membuat ide topik sains/aviasi/antariksa baru yang belum pernah dibuat.
