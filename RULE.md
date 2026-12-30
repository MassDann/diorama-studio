# STANDAR PRODUKSI VIDEO 100% PRO (DIORAMA STUDIO v4 — HTML5 THREE.JS ROBLOX CINEMA + GEMINI TTS)

> **ATURAN MUTLAK REPOSITORI INI (ANTI-REGRESI & ZERO-3D-BUG)**:
>
> 1. **Engine Visual Aktif:** 100% **HTML5 Three.js WebGL + 2D Motion Graphics HUD** (`web/engine/diorama_stage.js`, `web/engine/player.html`, `html3d_renderer.py`).
> 2. **100% Sesuai Topik & Latar (Anti-Aset-Nyasar & Anti-Salah-Tempat):**
>    - **DILARANG KERAS** memakai aset yang tidak ada hubungannya dengan topik (`addGlobe`, `addAirliner`, `addRocket`, `addRainbowArc`, `addMolecule` hanya boleh untuk topik yang memang membahas benda itu).
>    - **Fallback Netral:** Jika terjadi error JS di shot mana pun, fallback **DILARANG** memunculkan Bola Bumi atau Pesawat; wajib menggunakan panggung analitik sains netral dan memperbaiki shot tersebut di Fase 4 sebelum render MP4.
>    - **Koherensi Indoor vs Outdoor:** Aset interior kabin (`addCabinWindow`, `addCabinSeat`) wajib berada di `env: "cabin_interior"` (tidak boleh di jalan aspal `"airport"`). Konsol radar/pusat kendali memakai `"control_room"` atau menapak tanah dengan benar.
> 3. **Standar 100% Pro untuk SETIAP Objek 3D Baru (Gerbang WebGL `inspectSceneQuality`):**
>    - **DILARANG KERAS** membuat objek 3D kustom dari 1–4 bentuk primitif polos (`LOW_DETAIL_3D` otomatis ditolak oleh sensor WebGL `topicMeshCount < 5`).
>    - Ketika topik baru belum punya helper bawaan, agen **WAJIB merakit model 3D khusus topik terlebih dahulu** menggunakan `new THREE.Group()` berisi **minimal 10–16 sub-komponen berlapis** (rangka utama + panel/bingkai + detail mekanis + elemen bercahaya `stage.glowMat` + dudukan `stage.addPedestal` / konteks fisik induknya, misal mesin pesawat wajib menempel pada sayap/pylon).
>    - Wajib mengombinasikan material PBR nyata (`THREE.MeshPhysicalMaterial` dengan `clearcoat`, `stage.metalMat`, `stage.glassMat`, `stage.mat`, `stage.glowMat`, *architectural crease edges* `EdgesGeometry`, dan bayangan kontak `2048×2048`) di bawah `PMREMGenerator` studio reflection map.
>    - **Rumah Fisik Utuh (*Host Housing*) & Dunia Kontekstual:** Organ dalam (`addEarCutaway`, dll.) maupun komponen mesin cutaway wajib tertanam di dalam rumah bodi/struktur induknya (bukan cincin/bola melayang terpisah), dan utamakan dunia fisik kontekstual (`airport`, `cabin_interior`, `valley_bridge`, `underwater`, `ocean_coast`, `control_room`, `deep_space`) daripada `science_lab` kosong.
>    - Setiap shot penjelasan (`shot_01` s/d `shot_17`) wajib menampilkan objek 3D topik nyata (`MISSING_TOPIC_3D` otomatis ditolak jika hanya karakter atau kartu teks).
> 4. **Gerbang QA 2-Lapis: Fisika `THREE.Box3` 3-Titik (`p = 0.05, 0.50, 0.95`) + Multimodal Vision QA Critic:**
>    - `DioramaStage.finalizeLayout()`, `_bindCalloutsToMeshes()`, dan `_enforceFloorClamp()` wajib aktif di semua resolusi (`1080p` maupun `540p`) untuk mengikat `addCallout3D` langsung ke koordinat lokal `THREE.Mesh` (anti-`ORPHAN_CALLOUT`), menggabungkan objek hero tetap di tengah `addPedestal`, menghapus duplikat slab runway LLM di `env: "airport"`, menjaga ketebalan & jarak aman `addArrow3D`, mendudukkan karakter `pose: "sit"` di atas `addCabinSeat`, serta menyesuaikan `camera.z` otomatis agar tidak ada objek terpotong pinggir layar 9:16.
>    - Sebelum render MP4, `agent.py` wajib menjalankan telemetri WebGL 3-titik waktu + **Gemini Multimodal Vision QA** (`_vision_audit_preview_sheet`) pada `preview_sheet.png` untuk menangkap dan memperbaiki cacat visual sebelum video dirender.
> 5. **Tipografi Editorial, Avatar Roblox Hidup & Audio Broadcast:**
>    - Header kiri-atas bergaya **Editorial Minimalist** (garis aksen vertikal 6px + tipografi bersih tanpa kotak pill AI-slop), callout 3D-ke-2D (`addCallout3D`) rapi tanpa menancap di wajah karakter, dan karaoke caption bebas tumpuk (`slotW` ter-skala + auto-split 2 baris).
>    - Avatar **Modern Roblox R6/R15** (kulit natural, rambut spiky 3D berlapis di atas mata, tekstur jaket+kaos, tangan C-clamp, sneakers, kedip mata otomatis, lip-sync mulut, dan bayangan kontak radial gelap).
>    - Struktur naskah YouTube Shorts: **3-Second Scroll-Stopper Hook**, **Mid-Video Retention Twist**, dan **Spoken Generic CTA** (*"like dan subscribe channel ini sekarang"* tanpa menyebut nama channel).
>    - Suara default **`Orus`** (`gemini-3.1-flash-tts-preview`), tempo **`2.20–2.32 kata/dtk`**, `-14.0 ± 1.0 LUFS`, True Peak `<= -2.5 dBFS`, `0` digital silence, output `1080×1920 @ 30 FPS`.
>    - Jalankan `tests/test_3d_quality_gate.py` setiap kali mengubah kode mesin 3D.
