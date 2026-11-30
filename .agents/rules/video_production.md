# STANDAR PRODUKSI VIDEO (LOCKED STANDARD — BLENDER 3D TOONLIT + GEMINI ORUS)

> **ATURAN MUTLAK REPOSITORI INI**:
> Semua pembuatan video Shorts / Reels / TikTok di repositori ini **WAJIB 100%** menggunakan engine **Diorama Explainer Shorts v3 (Blender 4.2 EEVEE Next ToonLit 3D + Gemini `Orus` VO + Pillow/FFmpeg `1080x1920 @ 30fps`)** yang diatur pada [.agents/skills/diorama-explainer-shorts/SKILL.md](file:///c:/Code/remo/.agents/skills/diorama-explainer-shorts/SKILL.md) dan [.agents/rules/topic-fidelity-zero-bug.md](file:///c:/Code/remo/.agents/rules/topic-fidelity-zero-bug.md).
> Cara lama (stock footage video, template Remotion lama, klip AI generator distorsi) telah **DIHAPUS**.

---

## 1. Prinsip Anti-Footage-Asal & Visual 3D ToonLit
- **Build-First (Nol Footage Asal):** DILARANG memakai aset 3D yang sudah ada (`ISS_HYGIENE_BAY`, `SPACE_STATION`, `MISSION_CONTROL`, `AIRLINER`, `MOON`, `CARRIER_DECK`) untuk topik yang tidak sesuai konteks. Jika aset belum ada di `assets/registry.json`, **buat model/modul 3D baru lebih dulu** di `.agents/skills/diorama-explainer-shorts/scripts/blender/models/`.
- **Dilarang Keras:** Stock footage Pexels/YouTube rip atau AI video generator (Runway, Pika, Sora).
- **Karakter & Aktor (`characters.py`):** Kepala bulat Subsurf dengan outline, wajah penuh menghadap kamera (`yaw <= 60°`, mata `heavy-lidded`, alis, mulut, termasuk astronaut di balik visor transparan), bayangan kontak hitam netral tanpa cincin emas (`gold_px == 0`), `idle <= 15%` shot.
- **Warna Terkalibrasi (`lighting.py`):** `saturation_mean ∈ [0.36, 0.48]`, `luminance_mean ∈ [0.30, 0.42]`, `luminance_p5 <= 0.11`, `luminance_p95 ∈ [0.62, 0.75]`.

---

## 2. Tipografi & UI Standar
- **Chip Label Atas (~y=0.045 - 0.08)**:
  - Bentuk kotak membulat warna krem lembut (`#FCF0CC` / `(252, 240, 204)`).
  - Border garis gelap tipis tegas (`#261E1A`) dengan bayangan keras (*hard drop shadow* offset 3-4px).
  - Huruf kapital tebal sans-serif (Montserrat ExtraBold), panjang maksimal <= 32 karakter (berisi Tanggal, Lokasi, atau Topik Adegan).
- **Sub-Chip Penghitung Waktu (Clock)**:
  - Kotak kecil di bawah label chip untuk adegan waktu kritis atau countdown mundur (`["T-00:10", "T+00:00"]` atau `"00:30"`).
- **Karaoke Caption Bawah (~y=0.80)**:
  - Ditampilkan **SATU kata per saat** (*one word at a time*).
  - Font: **Montserrat ExtraBold**.
  - Warna default kata: **Putih bersih** (`#FFFFFF`) dengan outline biru navy gelap tebal (`#12163A`, tebal ~14% font) + bayangan lembut.
  - Kata kunci / penekanan: **Kuning menyala** (`#FFD630`) untuk 1–2 frasa paling krusial per adegan (ditandai `*bintang*` di naskah).
  - Efek pop mikro saat kata baru muncul (~90 ms).

---

## 3. Kamera & Alur Adegan
- **Potongan Keras (Hard Cuts)**: Rata-rata berganti tiap 3–5 detik.
- **Kamera Dinamis**: Kamera **TIDAK PERNAH STATIS TOTAL**. Setiap adegan wajib memiliki pergerakan konsisten:
  - `push_in` (slow zoom-in ~8-10% ke titik fokus).
  - `pan_left` / `pan_right` (geser horizontal pelan).
  - `pull_out` (zoom-out pembuka atau penutup).
  - `pan_up` (gerakan peluncuran ke atas).
- **Variasi Set & Palet**:
  - Minimal 5 set berbeda per video; hindari set yang sama berturut-turut.
  - Palet warna mencerminkan emosi (*Palette = Emotion*).

---

## 4. Audio & Desain Suara
1. **Narasi (Voiceover):** Bahasa Indonesia 100%, default **Gemini TTS (`Orus`)** via `tts_gemini.py`, durasi `90 dtk ± 5%` (~`210–235` kata, `2.30–2.60 kata/dtk`), `-14.0 ± 1.0 LUFS`, `LRA <= 3.0 LU`, `True Peak <= -3.0 dBFS`, `0` digital silence (`-60 dB`), dan sinkronisasi Faster-Whisper (`base`) `>= 90%` dalam `±0.25s`.
2. **Background Music & SFX (`tts_gemini.py`):** Harmonic ambient pad seamless (`integer-cycle`) + micro-SFX prosedural (whoosh, beep, radio static, sub-bass hit) yang tersinkron ke shot.

---

## 5. Standar Eksekusi (Jalur Terminal Wajib Gerbang `G0–G8`)
1. **Riset & Dossier (`G0–G1`):** Verifikasi setiap klaim fakta dari minimal `2` sumber independen non-blog (`>= 10` sumber HTTP 200, `>= 5` domain, `>= 3` Tier 1), lolos `scripts/lint_dossier.py` & `scripts/lint_script.py`.
2. **Jalur Aman Terminal & Build-First (`G2`):** Selalu bangun aset 3D topik baru terlebih dahulu bila belum ada, luluskan `lint_scene.py --topic-tags`, dan inspeksi visual `preview_sheet.png` sebelum render penuh.
3. **Render Penuh, QA, & Regresi (`G3–G8`):** Render Blender `540x960 @ 30fps` -> komposit `overlay.py 1080x1920 @ 30fps` -> verifikasi `qa_video.py`, inspeksi kontak sheet seluruh shot, dan luluskan `tests/regression/run_all.py` (`0 errors`). Hindari mengandalkan output instan Web UI tanpa lolos gerbang `G0–G8`.
