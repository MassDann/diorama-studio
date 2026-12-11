# Style Bible — Diorama Explainer Shorts 3D

Single Source of Truth untuk seluruh warna, shader, skala, kamera, pencahayaan, dan karakter.  
Definisi mesin berada di [style_bible.json](file:///c:/Code/remo/assets/style_bible.json).

---

## 1. Skala Dunia & Orientasi
- **1 Blender Unit (BU) = 1 meter**.
- **Tinggi manusia standar:** `1.70 m` (proporsi kepala 22–28%, torso ~28%, kaki ~35%).
- **Orientasi kanonis:** `+Y` = depan (*forward*), `+Z` = atas (*up*), origin objek diletakkan di titik kontak tanah (`z = 0`).
- **Budget Poligon:** Hero `<= 8.000 tris`, Pendukung `<= 2.000 tris`, Latar `<= 500 tris`.

## 2. Color Management & Target Terukur
- **View Transform:** `Standard` (atau `AgX` + `Medium High Contrast`) dengan *compositor warm shadows*.
- **Kabut Horizon:** Gradien tipis maksimal `25%` di dekat horizon; dilarang kabut menyeluruh yang membuat gambar berkabut/pucat.
- **Target Video Akhir:**
  - Saturasi rata-rata: `0.36 – 0.48` (referensi `0.43–0.47`)
  - Luminance rata-rata: `0.30 – 0.42` (referensi `0.36`)
  - `p5 <= 0.11`, `p95 = 0.62 – 0.75`
  - Bebas pita gelap horizontal di tepi atas/bawah (`edge row luminance std > 0.01`).

## 3. Shader Tunggal: `ToonLit`
- Semua material menggunakan **SATU node group `ToonLit`** (berbasis token hex dari `style_bible.json`), tanpa tekstur gambar dan tanpa material default Blender:
  - **2-Tone Ramp:** `Principled BSDF -> Shader to RGB -> ColorRamp` memetakan area terang ke `Lit Color` dan bayangan ke `Shadow Color` (hangat pekat).
  - **Rim Tipis:** `Layer Weight (Facing)` menghasilkan rim highlight halus untuk memisahkan siluet dari latar.
  - **Emissive:** Hanya untuk layar, indikator, lampu, matahari cakram, dan VFX.
- **Aturan Kontur:**
  - Kepala karakter wajib memiliki kontur tipis gelap (`#161210`) via *Solidify flipped-normals*.
  - Benda non-karakter **tanpa kontur**.
- **Bayangan Kontak:** Plane radial gradient halus (alpha falloff prosedural tanpa *transmission* sehingga bebas noise).

## 4. Kamera & Rig Pencahayaan Tetap
- **Lensa yang diizinkan:** `28 mm`, `35 mm`, `50 mm`, `85 mm`.
- **Rig Mood Tetap:** `day`, `dawn`, `dusk`, `night`, `interior`, `space` — masing-masing mengunci sudut & energi Key Sun hangat, Fill Sun rendah, dan Pendant Light `~2700K` untuk adegan dalam ruangan / senja / malam.

## 5. Cast Bible (Konsistensi Karakter)
Setiap peran memakai ID tetap dengan kulit dan kostum konsisten di seluruh video:
- `CAPTAIN`, `COPILOT`, `GROUND_CREW`, `MECHANIC`, `ATC`, `CONTROLLER`, `ASTRONAUT` (helm transparan bulat + PLSS), `ASTRONAUT_IVA` (baju biru stasiun ISS tanpa helm untuk adegan kabin/mandi agar wajah & rambut terlihat), `PASSENGER_A`, `PASSENGER_B`.
- **Semua wajah wajib memiliki:** sklera putih elips besar, kelopak setengah terpejam warna kulit, pupil hitam, alis tebal tegas, dan mulut terartikulasi (gigi putih + lidah merah muda muncul saat `talk`/`react`/`hold_stopwatch`).

## 6. Standar Upgrade Kualitas *Story Motion* (`qSPLHlrF6DE` Benchmark — Anti-Penurunan Kualitas)
Aturan permanen berikut wajib dijaga di setiap render agar kualitas visual terus meningkat dan tidak pernah mundur:
1. **Shader Bebas Grain & Outline Komik Skala-Invarian (`common.py`):**
   - Node `ToonLit` memakai `ShaderNodeBsdfDiffuse` (Specular = `0`) + `taa_render_samples >= 16` + sudut matahari tajam (`sun_angle_deg <= 1.1`) agar bola kepala & objek bersih dari noise.
   - `add_ink_outline()` wajib memanggil `transform_apply(scale=True)` sebelum `SOLIDIFY` agar garis kontur gelap (`#161210`) seragam di karakter, helm, properti tangan (`stopwatch`, `tablet`), kendaraan, jet, dan `PROCEDURAL_PROP`.
2. **Aturan Transform Blender (`characters.py`):**
   - Karena `primitive_*_add(scale=...)` membakar ukuran ke vertex saat dibuat, animasi skala komponen wajah (`mouth`, `teeth`, `tongue`, `eyelids`) **WAJIB** menggunakan faktor relatif `~1.0` (BUKAN meter mentah seperti `0.024`).
   - Sendi bahu dirapatkan ke torso (`±0.134`), rotasi lengan menyamping keluar pinggul (`arm_l.y > 0`, `arm_r.y < 0`), dan sub-prop yang dipegang diangkat di sisi bersih agar tidak menutupi dial wajah prop.
3. **Atmosfer & Kepadatan Panggung (`lighting.py`, `build_scene.py`, `CARRIER_DECK.py`):**
   - Awan horizon tersusun berlapis (`5` klaster cumulonimbus 7-gumpalan) dengan gradien senja/siang hangat (`horizon_haze` `0.42–0.58`).
   - Topik kapal induk/EMALS wajib memakai `CARRIER_DECK` (`mode="deck"` + `mode="console"`) dan `EMALS_TRACK`; pesawat komersial `AIRLINER` dilarang masuk ke adegan kapal induk militer.
   - Pastikan metrik warna `qa_video.py` menjaga `saturation_mean ∈ [0.36, 0.48]`, `luminance_mean ∈ [0.30, 0.42]`, dan `p5 <= 0.11`.

---

## 7. Standar Kerapihan Aset 3D & Video (`wertTlCB3X0` Benchmark)
1. **Halus & Bebas Z-Fighting (`common.py`, `MOON.py`, `EARTH.py`, `EARTH_MOON_SYSTEM.py`, `PROCEDURAL_PROP.py`):**
   - Resolusi kurva default: `sphere` minimal `36x24` (`EARTH` `32x20`), `cylinder`/`cone` `32`, `torus` `44x18`.
   - Geometri tempel (seperti *maria* / kawah Bulan) wajib diberi jarak/offset bersih agar bebas artefak *z-fighting* dan belang bayangan.
   - Komponen `cube` di `PROCEDURAL_PROP` otomatis memakai bevel halus (`0.025`) bila tidak ditentukan.
2. **Outline Komik Tipis & Presisi (`common.py`, `characters.py`):**
   - Ketebalan kontur dirapikan menjadi `0.005–0.009 m` (`head=0.009`, `torso=0.006`, `moon/earth=0.005–0.006`) agar siluet bersih tanpa halo hitam tebal.
   - Cincin orbit `EARTH_MOON_SYSTEM` ramping (`tube=0.016 m`) agar komposisi fokus ke subjek utama.
3. **Kerapihan Overlay 2D (`ui.py`, `overlay.py`):**
   - Caption kata memakai huruf kapital penuh (`UPPERCASE`) yang konsisten dengan stroke gelap pekat `(14,16,30)` dan highlight kuning emas `(255,208,48)`.
   - Chip label atas memakai radius sudut halus (`7*s`) dan bayangan jatuh lembut, sedangkan vignette sudut diperhalus (`alpha <= 68`).

---

## 8. Standar Konteks Dudukan Fisik & Detail Tinggi (Anti-Aset-Telanjang)
1. **Induk / Dudukan Fisik Wajib Hadir:** Komponen mekanis/teknis dilarang melayang atau berdiri sendirian tanpa struktur induknya (`LANDING_GEAR` menyertakan perut bodi + ruang roda + pintu bay; `TURBINE_ENGINE` terpasang di *pylon* + sayap + dinding fuselage; `AIRCRAFT_TIRE` mandiri memakai *wheel chocks* kuning + penyangga as).
2. **Detail Aset Baru (`CUSTOM_*` & Modul `.py`):** Wajib minimal `8–12+` komponen bermakna (bevel halus, cincin klem, selang/pipa hidrolik, baut kontras, indikator emissive, serta dudukan kontekstualnya), bukan kotak/silinder polos.
