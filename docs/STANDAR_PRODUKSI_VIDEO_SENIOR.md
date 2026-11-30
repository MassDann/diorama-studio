# STANDAR PRODUKSI VIDEO (SENIOR STANDARD)

> Dokumen ini adalah turunan operasional dari [`RULE.md`](file:///c:/Code/remo/RULE.md). Seluruh anggota tim dan agen produksi **WAJIB** mematuhi pedoman ini.

---

## 1. Filosofi Utama: Procedural 2.5D Diorama Engine
Repositori ini telah **MENGUNCI** satu-satunya metode produksi video Shorts/Reels/TikTok:
- **Metode**: 2.5D Low-Poly Diorama murni kode Python + Pillow + FFmpeg + Edge-TTS + Faster-Whisper.
- **Status Cara Lama**: Dihapus permanen. Dilarang menggunakan Remotion, CSS 3D lama, stok video B-roll, atau AI video generator acak.

---

## 2. Alur Kerja Standar (Workflow Fase 0–5)

```text
[1. RISET SUMBER] ➡️ [2. PENULISAN NASKAH] ➡️ [3. TTS & WHISPER ALIGN] ➡️ [4. STORYBOARD JSON] ➡️ [5. PREVIEW QA] ➡️ [6. RENDER FINAL]
```

1. **Riset & Sumber Fakta**:
   - Catat sumber valid (minimal 2 referensi) di `out/sources.md`.
   - Hindari klaim mitos atau angka yang tidak terverifikasi.
2. **Naskah & Durasi**:
   - Bahasa Indonesia, gaya dokumenter-dramatis berwibawa.
   - Durasi target: 90–100 detik (210–250 kata, ~2.5 kata/detik).
   - Beri tanda `*bintang*` pada 1–2 frasa kata kunci per adegan untuk highlight subtitle kuning.
3. **Audio Voiceover & Karaoke**:
   - Generate TTS suara `id-ID-ArdiNeural` via `scripts/tts.py`.
   - Align timestamp per kata presisi menggunakan Faster-Whisper via `scripts/align_words.py`.
4. **Desain Storyboard (`out/storyboard.json`)**:
   - Potongan adegan berganti tiap 3–5 detik.
   - Minimal 5 variasi set berbeda per video.
   - Kamera selalu bergerak (`push_in`, `pan_left`, `pan_right`, `pan_up`, `pull_out`).
   - Prop wajib dianimasikan (`anim: {move, rotate, scale, ease}`).
5. **Quality Assurance (QA) Visual**:
   - Selalu render sheet preview: `python make_video.py out/storyboard.json --preview out/preview.png --size 540x960 --ss 1`.
   - Pastikan teks chip tidak keluar frame, kepala karakter tidak terpotong, dan prop bergerak mulus.
6. **Ekspor Video**:
   - Render draft cepat: `540x960 --ss 1`.
   - Render final: `1080x1920 --ss 2`.

---

## 3. Komponen Visual & UI Wajib

| Komponen | Penempatan | Deskripsi Gaya |
|---|---|---|
| **Cream Label Chip** | Atas (`y ≈ 0.05-0.08`) | Kotak krem membulat (`#FCF0CC`), border gelap tegas, drop shadow hitam, font Montserrat ExtraBold kapital. Berisi tanggal, lokasi, atau topik. |
| **Countdown Sub-Chip** | Bawah label chip | Angka digital waktu mundur (contoh: `T-00:10` hingga `T+00:00`) atau jam (`07:14`). |
| **Karaoke Caption** | Bawah (`y ≈ 0.80`) | **Satu kata per saat**, font Montserrat ExtraBold putih dengan outline tebal biru tua (`#12163A`) + bayangan. Kata kunci kuning menyala (`#FFD630`). |
| **Aktor Karakter** | Tengah panggung | Kepala bulat, mata fokus sayu (*heavy-lidded*), alis tebal, anggota badan garis ramping, wajah terlihat jelas, bernapas (*idle bobbing*). |
| **Efek 2.5D** | Seluruh elemen | Two-tone shading, soft contact shadow di lantai, atmospheric haze pada horizon, parallax camera motion. |

---

## 4. Desain Suara (Sound Engineering)
- **Voiceover**: Jernih di frekuensi tengah, tidak tertutup instrumen.
- **Sound Effects (SFX)**: Ditempatkan di momen krusial (gemuruh roket, statik radio, beep radar, detak countdown).
- **Background Music (BGM)**: Ambient sintetis bertempo pas, otomatis ducking ke level 12–14% saat narasi aktif.
