# Diorama Studio v4

Dashboard produksi video explainer 3D vertikal `9:16` (`1080×1920 @ 30 FPS`) otomatis berbasis **HTML5 Three.js WebGL + Modern Roblox R6/R15 + Gemini TTS (`Orus`)**, dirancang untuk channel YouTube **Doyan Belajar** (`@Doyanbelajar1`).

## Fitur Utama
- **Form Produksi Satu Klik:** Masukkan judul topik dan sudut pandang khusus; agen meriset multi-sumber ilmiah, menyusun naskah & storyboard Three.js 18 shot, merekam voiceover + SFX kontekstual, memvalidasi geometri 3D, dan merender MP4 final.
- **Riset Ilmiah Multi-Sumber:** Menggabungkan fakta terverifikasi dari `OpenAlex`, `arXiv`, `NASA Images API`, dan `Wikipedia (ID & EN)` dengan gerbang anti-halusinasi angka.
- **Mesin Visual HTML5 Three.js (`DioramaStage v4`):** Pencahayaan PBR Studio (`PMREMGenerator`), karakter Modern Roblox hidup (kedip mata & lip-sync), pustaka aset 3D lintas topik (aviasi, kabin pesawat, radar, lubang hitam, planet, satelit, kapal selam, molekul), fisika `THREE.Box3` anti-tenggelam & anti-tabrakan, serta HUD Editorial Minimalist.
- **Live 3D Scene & Galeri:** Pratinjau interaktif Three.js langsung di browser, contact sheet seluruh shot, kartu metrik QA visual/audio, serta saran judul, deskripsi, dan hashtag siap pakai.

## Alur Pipeline
```text
Judul Topik
  ↓
1. Riset Multi-Sumber  — OpenAlex + arXiv + NASA + Wikipedia
2. Storyboard 3D v4    — Naskah viral Shorts + kode Three.js + aksi & SFX kontekstual
3. Voiceover & Master  — Gemini TTS (Orus) + Faster-Whisper Word Sync + EBU R128 (-14 LUFS)
4. Preview & Gate 3D   — Uji WebGL 3-titik waktu (Box3 grounding, de-collision, detail mesh)
5. Render MP4 & QA     — Stream WebGL -> FFmpeg H.264 1080×1920 30 FPS + Gerbang QA
  ↓
out/Hasil_Video/
```

## Menjalankan Lokal
```powershell
npm run studio
# atau langsung:
.\.venv\Scripts\python.exe -u server.py
```
Buka **http://127.0.0.1:5000/** di browser.

## Pengujian Kualitas Mesin 3D
```powershell
.\.venv\Scripts\python.exe tests\test_3d_quality_gate.py
```
Pedoman aturan teknis produksi terdapat di [RULE.md](file:///c:/Code/remo/RULE.md) dan [.agents/skills/diorama-explainer-shorts/SKILL.md](file:///c:/Code/remo/.agents/skills/diorama-explainer-shorts/SKILL.md).
