# ATURAN WAJIB PRODUKSI VIDEO: BUILD-FIRST & EKSEKUSI TERMINAL GERBANG G0–G8

> **MANDAT UTAMA PENGGUNA (PERMANEN UNTUK SEMUA VIDEO KE DEPANNYA):**
> 1. **DILARANG menggunakan footage/aset asal yang tidak sesuai konteks.** Jika objek/adegan 3D belum ada, **BUAT DULU model/modul 3D-nya** sebelum merender — jangan pernah meminjam aset yang ada (`ISS_HYGIENE_BAY`, `MISSION_CONTROL`, `AIRLINER`, `SPACE_STATION`, `MOON`, `CARRIER_DECK`) untuk topik yang tidak nyambung.
> 2. **WAJIB utamakan produksi melalui Terminal/CLI dengan Gerbang G0–G8**, karena pembuatan otomatis langsung dari Web UI berisiko melewatkan verifikasi dossier, linter naskah, pembuatan model 3D baru, serta inspeksi visual per shot.

---

## 1. Aturan Build-First (Anti-Footage-Asal)
1. Sebelum menulis storyboard v3, cocokan seluruh beat (`docs/beats.md`) dengan `assets/registry.json`.
2. Jika ada objek/adegan kunci yang belum ada di `assets/registry.json` atau belum terwakili akurat:
   - **WAJIB** buat model/modul 3D baru di `.agents/skills/diorama-explainer-shorts/scripts/blender/models/`, daftarkan lengkap dengan `tags` topik di `assets/registry.json`, dan uji thumbnail 3D-nya dulu.
   - **DILARANG KERAS** menambal kekosongan aset memakai `MISSION_CONTROL`, `ISS_HYGIENE_BAY`, `SPACE_STATION`, atau aset topik lain yang tidak relevan.
3. Setiap shot wajib lolos `lint_scene.py <storyboard> <topic_tags>` (`0` aset off-topic, `>= 12` setup unik per 90 dtk, maks `2x` ulang setup, tidak mengakhiri video non-ruangan di ruangan generik).

---

## 2. Alur Eksekusi Aman via Terminal (Wajib Lulus `G0–G8`)
Setiap video produksi final **WAJIB** dijalankan berurutan via terminal dengan urutan:
1. **Baca `lessons.md`** (`L-001`–`L-009`) sebelum mulai.
2. **G0 (Dossier Topik):** Riset minimal 10 sumber non-blog HTTP 200 dari `>= 5` domain berbeda (`>= 3` Tier 1), simpan `dossier/<slug>/dossier.json` + `sources.json`, lolos `scripts/lint_dossier.py dossier/<slug>`.
3. **G1 (Naskah & Bahasa Indonesia 100%):** Susun naskah `20–26` shot (`90 dtk ± 5%`, `2.30–2.60 kata/dtk`), petakan semua kalimat ke ID klaim di `script_map.md`, lolos `scripts/lint_script.py`. Highlight kuning hanya lewat tanda `*bintang*` (maks 2 frasa/kalimat), nol daftar pustaka/kurung/frasa Inggris tak berpadanan.
4. **G2 & Preview Visual:** Rancang `docs/beats.md`, lolos `lint_scene.py` (`--topic-tags` topik target), render preview sheet, dan periksa visual seluruh karakter (wajah penuh `yaw <= 60°`, `idle <= 15%`, nol bayangan cincin emas).
5. **G3–G7 (TTS `Orus`, Render Blender 3D, Overlay 1080×1920, QA):**
   - Audio: `tts_gemini.py --voice Orus` -> `-14.0 ± 1.0 LUFS`, `LRA <= 3.0 LU`, `True Peak <= -3.0 dBFS`, `0` digital silence (`-60 dB`).
   - Video & Overlay: Blender ToonLit (`lighting.py` terkalibrasi `sat ∈ [0.36, 0.48]`, `lum ∈ [0.30, 0.42]`, `p5 <= 0.11`, `p95 ∈ [0.62, 0.75]`), `overlay.py` `1080x1920 @ 30fps`, chip 2-baris anti-terpotong (`<= 32` karakter), CTA kompak kanan-bawah 3,0 dtk terakhir tanpa menimpa caption.
   - Sync & Ritme: `avg_shot_dur ∈ [3.5, 5.0]s`, `max_word_hold_s <= 1.2s`, Faster-Whisper (`base`) sync `>= 90%` dalam `±0.25s`.
6. **G8 (Inspeksi Kontak Sheet & Regresi Permanen):**
   - Wajib inspeksi sheet kontak semua shot (`S01..S22` / seluruh midpoint) secara langsung.
   - Wajib lolos `tests/regression/run_all.py --video ... --storyboard ... --words ... --qa ...` dengan `0 errors` sebelum video dinyatakan selesai.
   - Apabila ditemukan bug baru, perbaiki akar masalahnya, tambahkan tes regresi di `tests/regression/`, dan catat entri baru di `lessons.md`.
