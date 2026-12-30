---
name: diorama-explainer-shorts
description: Produksi video explainer vertikal 9:16 (YouTube Shorts / TikTok / Reels, 1080x1920 @ 30fps) menggunakan mesin HTML5 Three.js WebGL (DioramaStage v4), karakter Modern Roblox R6/R15 hidup, tipografi HUD Editorial Minimalist, voiceover Gemini TTS (Orus) dengan SFX kontekstual adegan, serta gerbang fisika THREE.Box3 & QA broadcast (-14 LUFS). Gunakan setiap kali membuat, mengaudit, atau meningkatkan kualitas video Shorts sains, aviasi, antariksa, kelautan, sejarah, atau teknologi.
compatibility: Membutuhkan Python 3.12 (.venv), Chrome/Edge headless (WebGL ANGLE), FFmpeg/FFprobe, Pillow, numpy, google-genai, faster-whisper, edge-tts, aiohttp.
---

# Diorama Explainer Shorts — Skill Produksi v4 (HTML5 Three.js WebGL + Gemini TTS)

Pedoman aturan tunggal repositori: [RULE.md](file:///c:/Code/remo/RULE.md).

## 1. Arsitektur Mesin Aktif (100% HTML5 Three.js, Nol Blender)
- **Panggung 3D & HUD 2D:** [web/engine/diorama_stage.js](file:///c:/Code/remo/web/engine/diorama_stage.js) dan [web/engine/player.html](file:///c:/Code/remo/web/engine/player.html).
- **Renderer Headless WebGL -> FFmpeg H.264:** [html3d_renderer.py](file:///c:/Code/remo/html3d_renderer.py) (`1080x1920`, `30 FPS`, `yuv420p`).
- **Sutradara AI, Riset Multi-Sumber & Gerbang Kualitas:** [agent.py](file:///c:/Code/remo/agent.py) (`OpenAlex`, `arXiv`, `NASA Images API`, `Wikipedia ID/EN`).
- **Voiceover, Anchor Word Sync & SFX Kontekstual:** [scripts/tts_gemini.py](file:///c:/Code/remo/.agents/skills/diorama-explainer-shorts/scripts/tts_gemini.py) + [scripts/sfx_gen.py](file:///c:/Code/remo/.agents/skills/diorama-explainer-shorts/scripts/sfx_gen.py).
- **Gerbang Verifikasi Video & Audio:** [scripts/qa_video.py](file:///c:/Code/remo/.agents/skills/diorama-explainer-shorts/scripts/qa_video.py) + [tests/test_3d_quality_gate.py](file:///c:/Code/remo/tests/test_3d_quality_gate.py).

---

## 2. Katalog Set (`env`) & Model 3D Studio di `DioramaStage`

### Pilihan Latar (`shot.env`)
- `"cabin_interior"` (alias `"aircraft_cabin"`): Interior kabin penumpang pesawat modern (lantai karpet + jalur lampu evakuasi, dinding lengkung jendela oval, bagasi atas LED biru, lampu EXIT, barisan kursi latar).
- `"airport"`: Landasan pacu aspal, zebra threshold, lampu tepi, gedung terminal kaca, menara ATC dengan radar berputar, perbukitan, pohon Roblox, dan awan.
- `"valley_bridge"` (alias `"engineering_site"`): Lembah hijau terbuka dengan sungai ngarai, perbukitan berlapis, dan barisan pilar viaduk beton prategang untuk topik rekayasa sipil, peluncur jembatan (seperti SLJ900), jalan layang, dan alat berat.
- `"control_room"`: Ruang kendali operasi / menara ATC dengan kaca panorama dan garis aksen lantai.
- `"globe_space"` / `"deep_space"`: Antariksa gelap berbintang 3D parallax untuk planet, satelit, roket, dan lubang hitam.
- `"underwater"`: Kedalaman samudra biru tua dengan dasar laut berbatu, sinar cahaya permukaan, dan partikel laut dalam (untuk kapal selam, palung laut, biologi laut).
- `"ocean_coast"`: Ombak laut beranimasi dan garis pantai berpasir/tebing.
- `"science_lab"`: Panggung studio sains reflektif bercincin cahaya (untuk objek eksperimen, fisika, kimia, mekanika, teknologi).

### Pustaka Model 3D Studio Siap Pakai
- **Aviasi & Kabin:**
  - `stage.addAirliner({x, y, z, scale, rotY, pitch, roll, gearDown, flying})` — pesawat komersial lengkap kaca kokpit rata, bilah turbofan berputar, lampu beacon, dan deteksi otomatis terbang vs roda mendarat.
  - `stage.addCutawayEngine({x, y, z, scale, rotY})` — mesin turbofan cutaway berputar yang terpasang realistis di bawah pylon & potongan sayap pesawat.
  - `stage.addCabinWindow({x, z, shadeOpen, outsideFire, scale})` — dinding kabin ganda berjendela stadium oval Boeing/Airbus + tirai gulung internal & pemandangan sayap/api luar.
  - `stage.addCabinSeat({x, z, upright, trayClosed, scale})` — 2 baris kursi kabin berurutan di atas rel lantai lengkap sabuk pengaman & meja lipat berengsel di punggung kursi depan.
  - `stage.addRadarScreen({x, z, scale})` — konsol radar ATC dengan sapuan hijau hidup.
- **Antariksa & Astrofisika:**
  - `stage.addBlackHole({x, y, z, radius, tiltDeg})` — lubang hitam sinematik dengan *event horizon*, *photon ring*, piringan akresi plasma berputar, dan *relativistic jets*.
  - `stage.addPlanet({type:'moon'|'mars'|'ringed'|'exoplanet', x, y, z, radius})` — Bulan berkawah 3D, Mars merah bertekstur, atau planet bercincin seperti Saturnus.
  - `stage.addGlobe({radius, x, y, z, rotY, tiltDeg})` + `stage.addGreatCircleRoute(...)` + `stage.addFlatMapBoard(...)` + `stage.addFlatMapRoute(...)`.
  - `stage.addSatellite({x, y, z, scale})` — satelit/teleskop orbit berlapis foil emas & bentangan panel surya fotovoltaik.
  - `stage.addSun({x, y, z, radius})` & `stage.addRocket({x, y, z, scale})`.
- **Kelautan, Cuaca, Anatomi & Sains:**
  - `stage.addSubmarine({x, y, z, scale, rotY})` — kapal selam laut dalam berlapis jendela kaca tebal, menara kemudi, lampu sorot, dan baling-baling berputar.
  - `stage.addEarCutaway({x, y, z, scale, strained, blocked, equalizing})` — diorama 3D penampang anatomi telinga manusia utuh di dalam blok tulang/jaringan kepala (daun telinga, saluran kaca, gendang telinga elastis, 3 tulang pendengaran, koklea spiral, dan saluran Eustachius berpartikel aliran udara, lengkap `userData.parts.eardrum/middleEar/eustachian/cochlea` untuk `addCallout3D`).
  - `stage.addStormCloud({x, y, z, scale})`, `stage.addMolecule({x, y, z, scale, color})`, `stage.addRainbowArc({x, y, z, radius})`.
- **Karakter, Dudukan & Anotasi:**
  - `stage.addCharacter({role:'pilot'|'astronaut'|'mechanic'|'scientist', x, z, rotY, pose:'point'|'talk'|'wave'|'walk'|'float'|'sit'|'hold_head'|'pain'|'shock'})` (otomatis duduk rapi di atas `addCabinSeat` saat `pose:'sit'`).
  - `stage.addPedestal({x, z, radius, height, color})` & `stage.snapToFloor(obj)` & `stage.allowFloat(obj)`.
  - `stage.addArrow3D(from, to, color, radius)`, `stage.addCallout3D(targetMeshOrVec3, 'LABEL', color, 'top'|'left'|'right')` (otomatis mengikat titik lokal `THREE.Mesh` agar tidak pernah menunjuk ruang kosong), `stage.addDataCard3D({x, y, z, value, label, color})`.

---

## 3. Resep Merakit Objek 3D Kustom Baru (Standar *Compound PBR Rigging*)
Ketika sebuah topik membutuhkan objek yang belum ada di helper bawaan (misal: baterai litium, jantung manusia, gunung berapi, menara SUTET, mikroskop, rem cakram):
1. **Gunakan Hierarki Pivot (`new THREE.Group()`):** Pisahkan bagian statis (rangka/dudukan) dan bagian bergerak (`stage.u.rotor`, `stage.u.piston`, `stage.u.flow`) agar setiap shot punya **aksi mekanis/fisik nyata** yang menjawab kalimat narasi.
2. **Minimal 10–16 Sub-Komponen Berlapis:** Kombinasikan `stage.roundedBox(...)`, `CylinderGeometry`, `SphereGeometry`, `TorusGeometry`, `ConeGeometry`, atau `TubeGeometry` dengan 4 jenis material:
   - `stage.metalMat(hex)` untuk logam/rangka reflektif,
   - `stage.glassMat(hex, opacity)` untuk tabung/lensa/pelindung transparan,
   - `stage.mat(hex)` untuk bodi utama matte/satin,
   - `stage.glowMat(hex, intensity)` untuk aliran energi/indikator/inti panas.
3. **Konteks Pijakan Fisik:** Jangan biarkan benda darat melayang telanjang; letakkan di atas `stage.addPedestal(...)` atau panggil `stage.snapToFloor(grp)`. Untuk benda yang memang melayang di udara/air/ruang hampa, panggil `stage.allowFloat(grp)`.

---

## 4. Prinsip Penyutradaraan Sinematik & Audio
1. **Visual Mengikuti Konteks Kalimat (Bukan Template Kaku):**
   - Ukuran objek, jarak kamera (`close-up macro` `z=5.5`, `medium` `z=8.2`, `wide establishing` `z=10.0`), dan kehadiran karakter mengikuti kebutuhan cerita di shot tersebut.
   - Jangan memakai `addSparkles`, `addSun`, `addRainbowArc`, `addGlobe`, atau `addAirliner` kecuali kalimat narasinya memang membahas objek tersebut.
   - Setiap shot wajib punya **aksi nyata** di `update_js` (komponen bergerak, tirai membuka, pesawat menanjak, piringan berputar, aliran bergerak).
2. **SFX Kontekstual Berbasis Adegan (`shot.sfx`):**
   - Pasang SFX hanya jika relevan dengan aksi visual shot tersebut (`{"name": "chime|click|whoosh|beep|jet|sonar|boom|radio|pop", "at": 0.15, "vol": 0.10}`), maksimal ~1 SFX per 4 detik dan selalu lembut di bawah vokal.
3. **Gerbang Pemeriksaan Wajib Sebelum Selesai (2-Layer Strict QA Gate):**
   - **Layer 1 (Telemetri Geometri WebGL 3-Titik):** Validasi `p = 0.05, 0.50, 0.95` di `preview_sheet.png` (`0` JS error, `0` `LOW_DETAIL_3D`, `0` `FLOATING_PROP_3D`, `0` `ORPHAN_CALLOUT`, `0` `COLLIDING_3D`, `0` `CLIPPED_OR_OFFSCREEN_3D`, `0` `SUNKEN_3D`).
   - **Layer 2 (Multimodal Vision QA Critic):** Audit visual otomatis `_vision_audit_preview_sheet()` + lihat sendiri `preview_sheet.png` untuk memastikan tidak ada pedestal kosong, callout nyasar, atau aset bertumpuk.
   - Lulus `qa_video.py` (`1080x1920 @ 30fps`, `-14.0 ± 1.2 LUFS`, `True Peak <= -2.0 dBFS`, `0` digital silence, sinkronisasi caption valid).
