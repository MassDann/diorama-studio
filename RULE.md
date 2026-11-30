# STANDAR PRODUKSI VIDEO (LOCKED STANDARD — BLENDER 3D TOONLIT + GEMINI ORUS)

> **ATURAN MUTLAK REPOSITORI INI**:
> 1. **Nol Footage Asal (*Build-First*):** DILARANG memakai aset 3D eksisting (`ISS_HYGIENE_BAY`, `SPACE_STATION`, `MISSION_CONTROL`, `AIRLINER`, `MOON`, `CARRIER_DECK`) untuk topik yang tidak sesuai konteks. Jika model/objek 3D topik belum ada di `assets/registry.json`, **WAJIB bangun dulu model 3D-nya** di `.agents/skills/diorama-explainer-shorts/scripts/blender/models/` sebelum merender.
> 2. **Jalur Aman Terminal (`G0–G8`):** Produksi video final **WAJIB** mengikuti alur terminal/CLI dengan seluruh gerbang **G0–G8** (`lint_dossier.py` -> `lint_script.py` -> `lint_scene.py --topic-tags` -> `preview_sheet` -> `tts_gemini.py` -> `build_scene.py` -> `overlay.py` -> `qa_video.py` -> `tests/regression/run_all.py`) — jangan mengandalkan jalan pintas Web UI yang melewati audit dossier/linter/kontak sheet.
> 3. **Rujukan Aturan Lengkap:** Lihat [.agents/rules/topic-fidelity-zero-bug.md](file:///c:/Code/remo/.agents/rules/topic-fidelity-zero-bug.md), [.agents/rules/video_production.md](file:///c:/Code/remo/.agents/rules/video_production.md), dan [lessons.md](file:///c:/Code/remo/lessons.md).

---

## Ringkasan Standar Teknis Terkunci

- **Engine 3D & Warna (`lighting.py`):** Blender 4.2 EEVEE Next ToonLit 2-tone cel shading, `saturation_mean ∈ [0.36, 0.48]`, `luminance_mean ∈ [0.30, 0.42]`, `luminance_p5 <= 0.11`, `luminance_p95 ∈ [0.62, 0.75]`.
- **Karakter & Bayangan (`characters.py`, `common.py`):** Wajah lengkap terlihat jelas (`yaw <= 60°`, termasuk astronaut di dalam visor transparan), `idle <= 15%` shot, bayangan kontak hitam netral tanpa cincin emas (`gold_px == 0`).
- **Tipografi & Overlay (`ui.py`, `overlay.py`):** Output `1080x1920 @ 30fps`; chip krem atas `Montserrat ExtraBold` `<= 32` karakter dengan *2-line wrap* & padding `>= 8px` (`0` terpotong); highlight kuning `#FFD630` hanya dari `*bintang*` editorial (`<= 2` frasa/kalimat); CTA kompak kanan-bawah 3,0 dtk terakhir tanpa menimpa caption.
- **Audio & Sync (`tts_gemini.py`, `qa_video.py`):** Bahasa Indonesia 100%, suara default Gemini TTS `Orus`, durasi `90 dtk ± 5%` (`20–26` shot, `3.5–5.0s/shot`), tempo `2.30–2.60 kata/dtk`, `-14.0 ± 1.0 LUFS`, `LRA <= 3.0 LU`, `True Peak <= -3.0 dBFS`, `0` digital silence (`-60 dB`), dan akurasi Faster-Whisper (`base`) `>= 90%` dalam `±0.25s`.
- **Verifikasi Anti-Regresi (`tests/regression/`):** Setiap perubahan atau topik baru wajib diinspeksi lewat `out/final_shots_sheet.png` dan lulus `tests/regression/run_all.py` (`0 errors`).
