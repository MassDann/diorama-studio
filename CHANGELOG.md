# Changelog — Diorama Explainer Shorts Overhaul (v3.0.0)

## [3.0.0] — Asset Realism, Style Bible & Gemini TTS Overhaul

### Fixed (Render Defects — FASE A)
- **Top/Bottom Gray Edge Bands (`overlay.py`):** Removed hardcoded `d2.rectangle()` strips (~4.5% frame height) inside `make_vignette()`; replaced with smooth radial elliptical corner falloff (`smoothstep`).
- **Contact Shadow Noise (`common.py`, `characters.py`):** Replaced `transmission=0.45` cylinder disc (which caused EEVEE refraction noise speckles) with a clean procedural `QUADRATIC_SPHERE` alpha-gradient shadow plane (`TL_Contact_Shadow`).
- **Faceted Heads & Floating Facial Features (`characters.py`):** Added `SUBSURF` (levels=2) + `shade_smooth()` + thin flipped-normal dark `SOLIDIFY` contour on heads only; fixed parent-local coordinates so eyes, eyelids, pupils, brows, mouths, caps, hardhats, EVA helmets, and headsets stay anchored accurately to the head.
- **Arm/Torso Attachment & Leg Scaling (`characters.py`):** Fixed double-scaling on `Leg_L/R` and tucked shoulder pivots into the rounded torso contour.
- **Washed-out Color & Haze (`lighting.py`, `common.py`):** Switched to `Standard` view transform + `CompositorNodeColorBalance` warm shadows + horizon-only mist gradient (`haze_mix <= 0.25`) instead of whole-scene fog.

### Added (Style Bible, Cast Bible, Asset Forge, Linter & QA — FASE B–H)
- **Style Bible (`assets/style_bible.json`, `docs/STYLE_BIBLE.md`):** Single source of truth for world scale (`1 BU = 1 m`), `ToonLit` 2-tone cel shader node group, hex palette tokens (verified from `reference/ref.mp4`), 6 mood lighting rigs, allowed camera lenses (`28/35/50/85 mm`), and polygon budgets (`hero <= 8k`, `support <= 2k`, `bg <= 500`).
- **Cast Bible & Single Animation Library (`characters.py`, `tests/render_turnaround.py`):** Consistent `1.70 m` characters (`CAPTAIN`, `COPILOT`, `GROUND_CREW`, `MECHANIC`, `ATC`, `CONTROLLER`, `ASTRONAUT` with clear bubble helmet & visible face, `ASTRONAUT_IVA`, `PASSENGER_A/B`) with periodic 3.5s blinks and `float`/`operate`/`talk`/`react`/`walk`/`point` actions.
- **Asset Forge (`assets/needed.json`, `assets/specs/*.json`, `assets/registry.json`, `scripts/asset_gate.py`, `scripts/blender/models/*.py`):** Hybrid NASA Public Domain (`.glb`) + procedural parametric asset builders passing G1–G8 checks (`SPACE_STATION`, `MISSION_CONTROL`, `EARTH`, `STARFIELD`, `CAPSULE`, `ISS_HYGIENE_BAY`, `EARTH_SHOWER`, `WATER_POUCH`, `HYGIENE_KIT`, `WATER_BLOB`, `ECLSS_WATER_RECYCLER`).
- **Consistency Linter & Video QA (`scripts/lint_scene.py`, `scripts/qa_video.py`, `docs/beats.md`):** Pre-render storyboard linter (enforcing asset registry IDs, lens rules, <=2 consecutive hero repeats, >=70% character presence) and automated video/audio/color QA reporter (`out/qa.json`).
- **Free TTS Fallback Pipeline (`scripts/tts_gemini.py`):** P1 Gemini API (`v1beta` dynamic `models.list()`, `Charon` voice, SHA-256 disk cache, `faster-whisper` anti-leak check, `voice_samples/`), P2/P3/P4 fallbacks, sentence-boundary pause retiming (`12–20` pauses, `3.5–6.5%` duration), `atempo` tempo calibration (`2.3–2.6` words/s), `-45 dBFS` seamless ambient bed (zero `-60 dB` digital silence), `48 Hz` sub-bass hits, and 2-pass `-14 LUFS` EBU R128 mastering (`out/VO_REPORT.md`).
- **Backward Compatibility:** Legacy Pillow 2.5D pipeline (`examples/serangan_umum.json`) verified passing 16/16 scenes without regression.
