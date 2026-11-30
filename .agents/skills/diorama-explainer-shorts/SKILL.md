---
name: diorama-explainer-shorts
description: Build vertical 9:16 animated explainer Shorts (YouTube Shorts / TikTok / Reels) in a stylized low-poly 3D Blender diorama + articulated stick-figure style with cream label chips, one-word karaoke captions, ToonLit cel-shading, and Gemini TTS voiceover. Use whenever creating aviation, space, history, science, or explainer Shorts, or cloning the stylized diorama format.
compatibility: Needs python3 (>=3.9), Blender (>=4.2 EEVEE Next), ffmpeg/ffprobe, Pillow, numpy, google-genai, faster-whisper, edge-tts, requests. Montserrat font bundled under assets/fonts/.
---

# Diorama Explainer Shorts (v3 Blender 3D + Gemini VO Engine)

Builds deterministic, TV-grade 9:16 vertical explainer Shorts (`1080x1920 @ 30fps`) featuring:
- **Blender EEVEE Next 3D Diorama** with single `ToonLit` 2-tone cel shader, `Standard` view transform, warm shadow balance (`cb.lift`), and horizon-only haze (`<= 25%`).
- **Articulated 1.70 m Cast Bible Characters** (`characters.py`): smooth Subsurf round heads with flipped-normal outline, expressive heavy-lidded eyes + animated eyelids/brows/mouth, articulated shoulders/elbows & hips/knees (`+X` swings forward), zero-noise contact shadows, and hand-held props (`towel`, `pouch`, `soap`, `tablet`).
- **Asset Registry & Style Bible** (`assets/style_bible.json`, `scripts/asset_gate.py`): NASA Public Domain GLB hybrids + procedural models locked to hex color tokens, poly budgets (`hero<=8000`, `support<=2000`, `bg<=500`), and `NO real brand logos`.
- **Gemini TTS + Anchor Sync** (`scripts/tts_gemini.py`): prioritizes full `gemini-3.8-flash-tts` (`Charon` / `Orus` / `Alnilam`, SHA-256 cached in `cache/tts/`), 12 ms cosine-faded pauses, broadcast EQ, integer-cycle chord ambience pad + contextual micro-SFX (`-14 LUFS`, `<= -3 dBTP`, `0 digital silence`), and per-chunk `difflib.SequenceMatcher` + `faster-whisper` word alignment (`words_master.json`).
- **2D Broadcast Overlays** (`scripts/overlay.py`): radial corner vignette (zero edge bars), spring pop-in top cream chip (`Montserrat ExtraBold`), digital clock sub-chip, and latched one-word karaoke captions (`#FFFFFF` / yellow `*highlights*`).

---

## Standard Production Workflow (v3 Blender 3D + Gemini VO)

### 1. Research & Script
- Verify all factual numbers, dimensions, and historical details from `>= 2` sources in `out/sources.md`.
- Write Indonesian (or requested language) script paced for `90–100s` (`~220–255 words`, `2.30–2.60 words/s`).
- Split into `20–26` hard-cut beats (`2.6–5.8s` each). Highlight `1–2` key phrases per shot with `*asterisks*` (yellow captions) and assign concise uppercase top labels (`<= 30 chars`) via `label_events`.

### 2. Storyboard Assembly & Consistency Lint
Use schema [`references/storyboard-schema-v2.md`](references/storyboard-schema-v2.md) and reference example [`examples/astronot_mandi_v3.json`](examples/astronot_mandi_v3.json):
```bash
python <skill>/scripts/lint_scene.py out/storyboard_v3.json
```
Rules enforced by `lint_scene.py`:
- Allowed lenses: `[28, 35, 50, 85]` mm, never repeating the exact same camera preset twice in a row.
- No hero/set repeated `> 2` consecutive shots; `>= 70%` shots contain Cast Bible actors (`1.5–1.9 m`).
- All materials strictly `TL_*` tokens from `style_bible.json` (verified by `asset_gate.py`).

### 3. Voiceover Generation & Word Alignment (Gemini P1)
Set `GEMINI_API_KEY` in `.env` (never print or commit `.env`):
```bash
python <skill>/scripts/tts_gemini.py out/storyboard_v3.json
```
Outputs `out/narration_master.wav`, `out/words_master.json`, `out/VO_REPORT.md`, and syncs `duration` per shot cleanly into `out/storyboard_v3.json`.

### 4. Visual Preview Gate (Mandatory Before Full Render)
```bash
blender -b -P <skill>/scripts/render_preview_sheet.py -- out/storyboard_v3.json out/preview_thumbs
python <skill>/scripts/stitch_preview.py out/storyboard_v3.json out/preview_thumbs out/preview_sheet.png
```
Inspect `out/preview_sheet.png` directly: check head clearance below top chips, clean limb connections, unobstructed subject framing, and prop contact.

### 5. Render 3D Shots & Composite Final MP4
Render shots (parallelizable via `[shot_idx]` 5th arg) and composite crisp `1080x1920` overlays:
```bash
blender -b -P <skill>/scripts/blender/build_scene.py -- out/storyboard_v3.json out/frames 540x960 30 [shot_idx]
python <skill>/scripts/overlay.py out/storyboard_v3.json out/frames -o out/final.mp4 --size 1080x1920 --fps 30
```

### 6. QA, Topic-Fidelity & Regression Gates (Locked Standard `G0–G8`)
```bash
python scripts/lint_dossier.py dossier/<slug>
python scripts/lint_script.py out/storyboard_v3.json dossier/<slug>/dossier.json
python <skill>/scripts/lint_scene.py out/storyboard_v3.json <topic_tags>
python <skill>/scripts/qa_video.py out/final.mp4 out/storyboard_v3.json out/words_master.json
python tests/regression/run_all.py --with-previews --video out/final.mp4 --storyboard out/storyboard_v3.json --words out/words_master.json --qa out/qa.json
python <skill>/scripts/make_video.py <skill>/examples/serangan_umum.json --preview out/regression_preview.png
```
Mandatory locked thresholds (read `lessons.md` before every session):
- **G0–G1 (Zero Hallucination & Clean ID Script):** `>= 10` HTTP-200 non-blog Tier 1/2 sources (`>= 5` domains, `>= 3` Tier 1), `>= 2` independent sources per claim, `0` citations/parentheses/unexplained English tokens, title only in opening question, `2.30–2.60 words/s` over `90s ± 5%` (`20–26` shots, `3.5–5.0s` avg).
- **G2–G5 (Build-First Anti-Footage-Asal, Visuals, Faces & Shadows):** **DILARANG keras memakai footage/aset yang sudah ada (`ISS_HYGIENE_BAY`, `MISSION_CONTROL`, `AIRLINER`, dll) untuk topik yang tidak sesuai konteks.** Jika model 3D untuk topik/adegan belum ada di `assets/registry.json`, **WAJIB bangun model 3D baru** di `scripts/blender/models/` (atau `PROCEDURAL_PROP` custom `parts` spesifik konteks) dan daftarkan di `assets/registry.json` lebih dulu sebelum merender. Topic-tagged assets (`>= 85%` hero coverage, `>= 12` unique setups, no generic room ending), full character faces (`yaw <= 60°`, `idle <= 15%`), neutral contact shadows (`gold_px == 0`), non-truncated wrapped cream chips (`<= 32` chars), `*asterisk*`-only yellow highlights (`<= 2` phrases/sentence), compact bottom-right CTA only in final `3.0s` (`0` overlap).
- **G6–G8 (Color, Audio `Orus` & Whisper Sync):** `sat_mean ∈ [0.36, 0.48]`, `lum_mean ∈ [0.30, 0.42]`, `p5 <= 0.11`, `p95 ∈ [0.62, 0.75]`; `-14.0 ± 1.0 LUFS`, `LRA <= 3.0 LU`, `True Peak <= -3.0 dBFS`, `0` digital silences (`-60 dB`); `max_word_hold_s <= 1.2s` and Faster-Whisper (`base`) caption sync `>= 90%` within `±0.25s`. Always inspect midpoint contact sheet (`out/final_shots_sheet.png`) frame-by-frame before delivery.
