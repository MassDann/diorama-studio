# Diorama Studio 3D — Production Learning & Upgrade Log

Dokumen ini mencatat seluruh audit bug, pelajaran teknis, dan iterasi peningkatan kualitas 3D secara berkelanjutan sampai hasil video mencapai standar maksimal (akurat, bersih, tidak monoton, 100% Bahasa Indonesia).

---

## Siklus 0 — Audit Baseline Video `"kenapa bahan bakar pesawat di buang di udara?"`
**Berkas yang diaudit:**
- `out/Hasil_Video/20261126_2332_kenapa_bahan_bakar_pesawat_di_buang_.mp4` (`54.11s`, `15.39 MB`, `1080x1920 @ 30fps`)
- `out/_jobs/20261126_2332_kenapa_bahan_bakar_pesawat_di_buang_/storyboard_v3.json`, `script.txt`, `sources.md`, `qa.json`, `VO_REPORT.md`

### Temuan Kritis dari Inspeksi Visual Frame (`mp4_grid.png`, `frame_10s.png`, `frame_52s.png`) & JSON:
1. **Bug Label Chip 1 Huruf (`P`, `E`, `B`, `S`, `R`, `G`, `T`, `D`, `K`):**
   - Penyebab: Gemini kadang mengembalikan `label_events` sebagai string datar (bukan list), lalu `_sanitize_storyboard_v3` memanggil `raw_le[0]` sehingga hanya huruf pertamanya yang diambil.
2. **Bug `kwargs` Aset Terbuang (`shot_02`):**
   - Gemini meletakkan `"kwargs": {"archetype": "TURBINE_ENGINE"}` pada objek shot, bukan di dalam `assets[0]`, sehingga builder tidak menerimanya dan kamera 85mm menempel ke sisi silinder.
3. **Bug Riset Topik Meleset (`sources.md`):**
   - Pencarian kata *"bahan bakar"* menarik artikel `[ID] Minyak bumi` dan `[ID] Bahan bakar hayati` yang tidak relevan, sehingga narasi sempat menyimpang sebelum kembali ke prosedur *fuel dumping*.
4. **Bug Kamera & Aktor Menembus Objek/Dinding (`shot_01`, `shot_04`, `shot_06`, `shot_08`, `shot_11`):**
   - `MISSION_CONTROL` di `shot_04`: kamera di `[0, 1, 1.6]` menghadap ke `[0, 0, 1.6]` sehingga menghadap dinding belakang kosong alih-alih konsol kendali (`+Y`).
   - `AIRLINER` di `shot_08`: posisi kamera/target masih bisa menembus sisi fuselage/sayap; dan `CAPTAIN` di `shot_01`/`shot_11` (`pos [-0.95, 0.25, 0]`) kepalanya menembus sayap pesawat.
   - `PROCEDURAL_PROP` dengan `lens_mm = 85` + DoF f/2.8 membuat gambar terlalu dekat & buram (`shot_02`, `shot_10`).
5. **Kualitas 3D Lingkungan & Aset yang Perlu Di-upgrade:**
   - **Langit kusam kecokelatan (`day` = `#736854`, `dusk` = `#5C352C`):** Membuat adegan siang hari terasa keruh seperti kabut asap.
   - **Awan gepeng mirip UFO:** `Env_Cloud` hanya 1 sphere pipih.
   - **Alas panggung mirip piring makan (`Env_StagePad`):** `AIRLINER` dan aset darat tampak berdiri di atas piring kecil di ruang hampa.
   - **Pesawat (`AIRLINER.py`) terlalu kaku & sederhana:** Hidung kerucut/bola kasar, tanpa jendela penumpang, tanpa mode terbang (`flying=True`), tanpa animasi semburan uap bahan bakar di ujung sayap (`fuel_dump=True`), dan tanpa latar perkotaan/daratan saat membahas *pembuangan di atas pemukiman*.

---

## Siklus 1 — Rencana Perbaikan & Upgrade 3D Berkelanjutan
- **1A (Bug Fixes Pipeline — `agent.py`):**
  - Perbaiki normalisasi `label_events` (anti 1-huruf, fallback frasa kata kunci bermakna).
  - Promosikan `shot["kwargs"]` yang salah tempat ke `assets[0]["kwargs"]`.
  - Perketat filter relevansi `research()` agar topik aviasi menolak artikel umum non-aviasi (`Minyak bumi`, `Bahan bakar hayati`), dan prioritaskan `Fuel dumping` / `Aviation fuel` / `Pembuangan bahan bakar`.
  - Perketat `SAFE_RIGS`, batas lensa (`<= 50mm` untuk `PROCEDURAL_PROP` & `AIRLINER`), target arah kamera `MISSION_CONTROL` (harus `target[1] > pt[1]` menghadap konsol), dan sistem **Actor Safe Zones** (otomatis memindahkan aktor ke luar bounding-box `AIRLINER`/`LANDING_GEAR`/`PROCEDURAL_PROP`, dan menghapus aktor bila pesawat dalam mode terbang).
- **1B (Atmosphere, Sky & Staging Upgrade — `style_bible.json`, `build_scene.py`, `lighting.py`):**
  - Kalibrasi ulang sky gradient mood `day` (biru langit stylized jernih `#3C7AB8` -> `#A8CBE8`), `dawn` (`#48578A` -> `#EFA96E`), dan `dusk` (`#263C66` -> `#E67E45`).
  - Upgrade `dress_environment`: awan low-poly multi-cluster 4–5 gumpalan bervolume, alas daratan luas (*seamless horizon apron/terrain*) untuk adegan darat atau klaster perumahan low-poly (`SUBURB_BLOCKS`) untuk konteks wilayah pemukiman.
- **1C (Upgrade Model `AIRLINER.py` + Simulasi Fuel Dump & Cutaway):**
  - Upgrade geometri `AIRLINER`: hidung tirus bertingkat, ekor meruncing mulus, 6-panel windshield kokpit, deret jendela kabin, sayap menyapu (*swept-back*) dengan dihedral & pylon mesin turbofan + bilah kipas berputar.
  - Tambah mode `flying=True` (roda terlipat, pesawat mengangkasa/miring dinamis) & `fuel_dump=True` (nozel wingtip memancarkan partikel kabut bahan bakar putih-kebiruan menguap di udara).
- **1D (Verifikasi Berulang Sampai 100% Bersih):**
  - Render ulang penuh topik `"kenapa bahan bakar pesawat di buang di udara?"` dan inspeksi grid frame hasil render akhir + QA report hingga seluruh kriteria lolos.

---

## Siklus 1 -> Siklus 3 — Implementasi, Iterasi Preview, & Hasil Render Final
**File yang diperbarui:**
- `agent.py` (filter relevansi aviasi `research()`, perbaikan `label_events`, promosi `shot.kwargs`, kamera aman `MISSION_CONTROL`/`AIRLINER`/`PROCEDURAL_PROP`/`RUNWAY`/`LANDING_GEAR`, Actor Safe Zones, alokasi shot terbang `fuel_dump`).
- `.agents/skills/diorama-explainer-shorts/assets/style_bible.json` & `assets/style_bible.json` (kalibrasi langit `day` `#4680B8`, `dawn` `#4C5C92`, `dusk` `#263B6B`).
- `.agents/skills/diorama-explainer-shorts/scripts/blender/lighting.py` (neutral white gamma agar biru langit tidak kecokelatan).
- `.agents/skills/diorama-explainer-shorts/scripts/blender/models/AIRLINER.py` (hidung & ekor kerucut tirus mulus, tail fin menyapu ke belakang `rot +0.42`, 16 jendela kabin, mode `flying=True` dengan roda terlipat + pitch terbang, dan mode `fuel_dump=True` dengan semburan kabut bahan bakar transparan dari nozel ujung sayap).
- `.agents/skills/diorama-explainer-shorts/scripts/blender/build_scene.py` (awan cumulus 4 gumpalan, terrain udara + rumah penduduk `Env_House`, tarmac luas `95x95m` menggantikan piring kecil, animasi spinner turbofan & plume kabut).

### Temuan Uji Preview Siklus 2 & Siklus 3 (Sebelum Render Penuh):
- **Siklus 2 (`preview_sheet.png`):** Langit biru, awan bergumpal, jendela pesawat, dan kabut `fuel_dump` muncul bersih. Masih ditemukan: kepala mekanik di tepi atas shot turbin (`shot_08`), sudut pesawat `shot_07` terlalu tegak lurus sehingga memotong hidung/ekor, dan karakter di `HANGAR_BAY`/`MISSION_CONTROL` keluar sedikit dari batas tepi kiri frame vertikal 9:16.
- **Siklus 3 (Koreksi Akhir):** Mengubah `shot_07` ke sudut *trailing chase*, memindah sky `PROCEDURAL_PROP` menjadi `day`/`dusk`, memperluas `Env_ApronDeck` ke `95x95m`, dan menggeser aktor `HANGAR_BAY`/`MISSION_CONTROL` ke tengah-kiri (`x = -0.35`). Semua 11 panel preview lulus cek visual & `lint_scene.py` (`0` error).

### Hasil Render Final Terukur (`out/Hasil_Video/kenapa_bahan_bakar_pesawat_di_buang_di_udara.mp4`)
- **Resolusi & Durasi:** `1080×1920 @ 30 fps`, `50.13 dtk` (video `50.133s`, audio `50.129s`, sinkron tepat `0.004s`), ukuran `14.66 MB` (`14,655,787` bytes).
- **Naskah & Riset:** `100%` Bahasa Indonesia baku; sumber terverifikasi `[ID] Bahan bakar jet`, `[ID] Minyak tanah`, `[EN] Fuel dumping`, `[EN] Delta Air Lines Flight 89`. Semua 11 label chip tampil penuh (tidak ada lagi chip 1 huruf).
- **Metrik QA (`qa.json` & `VO_REPORT.md`):**
  - Audio (`gemini-3.8-flash-tts`, suara `Orus`): `-14.0 LUFS`, True Peak `-3.4 dBFS`, LRA `2.1 LU`, `10` jeda (`2.93 dtk` / `5.8%`), `0` digital silence, tempo bicara `2.50 kata/dtk`. *(Catatan kejujuran: audio diverifikasi lewat metrik `ffmpeg`/Whisper, tidak didengarkan langsung dengan telinga.)*
  - Visual: `11` cut (`21.9/100s`), `72.7%` shot berkarakter (`8/11`), `0` stray asterisks, `saturation_mean = 0.341`, `luminance_mean = 0.452`.
  - Inspeksi visual grid final (`mp4_grid_final.png`, `frame_flying_final.png`, `frame_outro_final.png`): Karakter penuh di hangar & mission control, pesawat utuh, semburan fuel dump di atas rumah penduduk terlihat jelas, watermark `Doyanbelajar1` + CTA **LIKE & SUBSCRIBE `@Doyanbelajar1`** bersih tanpa menimpa caption.

---

## Siklus Latihan Berkelanjutan (~1 Jam Background Training: 17:28–18:25 WIB)

Setelah video aviasi lolos QA, dilakukan latihan intensif 5 siklus lintas 6 domain topik berbeda di folder sementara `scratch/training_loop/` (tanpa mengotori `out/Hasil_Video/`):
1. `sub` — Prinsip kapal selam menyelam & mengapung
2. `volcano` — Mekanisme letusan gunung berapi
3. `battery` — Cara kerja baterai kendaraan listrik
4. `rocket` — Bagaimana cara kerja mesin roket meluncur ke orbit
5. `reactor` — Cara kerja pembangkit listrik tenaga nuklir
6. `turbine` — Bagaimana mesin jet pesawat menghasilkan gaya dorong

### Ringkasan Temuan & Peningkatan Per Siklus

#### 1. Training Cycle 1–2 (Isolasi Domain, Geometri Dasar & Grounding)
- **Bug Ditemukan:** Aset aviasi (`AIRLINER`, `RUNWAY`, `NITROGEN_CART`) bocor ke topik baterai/non-aviasi; `SUBMARINE` berdiri di atas tarmac garis kuning bandara; `VOLCANO` memiliki tutup oranye rata + hotspot putih menyilaukan; aktor mengenakan baju astronot atau melayang di `z > 0` / tenggelam di dalam lambung objek.
- **Perbaikan (`agent.py`, `PROCEDURAL_PROP.py`, `build_scene.py`):**
  - Memisahkan aset aviasi vs antariksa vs prosedural berdasarkan judul/narasi topik.
  - Menambah lingkungan khusus domain di `dress_environment()` (`SUBMARINE` bawah laut dengan dasar samudra & gelembung udara naik saat tanpa aktor, atau `dry_dock` berpenopang saat berkarakter; `VOLCANO` di atas dataran basalt).
  - Meng-upgrade 6 arketipe `PROCEDURAL_PROP` (`SUBMARINE`, `VOLCANO`, `BATTERY_CELL`, `ROCKET_BOOSTER`, `REACTOR_CORE`, `TURBINE_ENGINE`).

#### 2. Training Cycle 3–4 (Diagnostik Ruang Kendali, `CAPSULE`, `SPACE_STATION`, `EARTH` & Horizon Udara)
- **Bug Ditemukan lewat `mc_diag.png` & Lembar Pratinjau:**
  - `MISSION_CONTROL.py` memiliki objek `MCC_MapBorder` seluas `7.6 × 2.1 m` bermaterial `emissive_cyan` yang menyebabkan layar dinding menyala biru terang menyilaukan; selain itu dinding belakang GLB NASA berada di `y = -4.57` sehingga kamera `y <= -4.6` menembus dinding.
  - Domain antariksa (`rocket`): `CAPSULE`, `SPACE_STATION` (rentang 109 m), dan `EARTH` belum terdaftar di `SAFE_RIGS`/`MIN_RADIUS`, sehingga kamera menempel ke dinding tan modul, memotong kapsul, atau menampakkan astronot 8 px di kehampaan ruang angkasa; rasio karakter juga sempat turun ke `54.5%` (< batas 70%).
  - Topik `TURBINE_ENGINE` awal tampak seperti tanda tambah `+` di intake, `REACTOR_CORE` terlalu polos (kotak cyan di silinder abu), `SUBMARINE` `dry_dock` masih memakai langit `night`, dan `Env_AerialTerrain` (`75×75 m`) memperlihatkan sudut kotak di cakrawala terbang.
- **Perbaikan:**
  - Merombak `MISSION_CONTROL.py`: papan proyeksi gelap `TL_MC_WallBoard` dengan cincin orbit cyan tipis (`MCC_OrbitArc`), titik planet/telemetri, HUD bar, dan monitor meja berbingkai gelap; posisi Controller diletakkan di lorong tengah depan (`[0.0, -1.25, 0.0]`) dan kamera dijaga pada rentang aman `y ∈ [-4.35, -2.5]`.
  - Menambahkan `SAFE_RIGS` dan `MIN_RADIUS` untuk `CAPSULE` (`7.0 m`), `SPACE_STATION` (`68.0 m`), `EARTH` (`26.0 m`), memaksa langit `day`/`dusk` untuk `dry_dock` kapal selam serta `PROCEDURAL_PROP`, dan mengganti kelebihan shot luar angkasa tanpa awak menjadi kabin `ISS_HYGIENE_BAY` agar rasio karakter tetap `>= 72.7%`.
  - Menambahkan apron peluncuran roket (`Env_FlameDeck`), booster kembar SRB pada `ROCKET_BOOSTER`, bidang selam (*hydroplane*) pada `SUBMARINE`, memperluas `Env_AerialTerrain` menjadi `280×280 m`, menaikkan level detail `TURBINE_ENGINE` (cowling navy, bibir intake chrome, **8 bilah kipas miring**, ruang bakar menyala, kerucut knalpot) dan `REACTOR_CORE` (**menara pendingin ber-uap putih**, pipa uap panas/air dingin, batang kendali, serta batang bahan bakar Cherenkov).

#### 3. Training Cycle 5 & Uji Motion MP4 1080p End-to-End (Hasil Akhir Terukur)
- **Bug Terakhir yang Diselesaikan di Cycle 5:**
  - Aktor pada `PROCEDURAL_PROP` (`Rig 2`) yang sebelumnya sedikit terpotong di tepi kanan digeser ke dalam lintasan aman (`±0.35, -2.75, 0.0`) sesuai sisi kamera — inspeksi visual ke-6 lembar pratinjau (`sub`, `volcano`, `battery`, `rocket`, `reactor`, `turbine`) memastikan seluruh karakter & properti utuh.
  - `rocket` yang sempat menyisakan 1 error lint (`shot_11: camera angle/preset repeated`) diperbaiki dengan mengecek `preset` aktual shot sebelumnya (`shots_all[i - 2]`).
- **Verifikasi Lintas Domain Terbaru (`lint_scene.py` + `render_preview`):**
  - `sub`: `0` error, karakter `72.7%`, Bahasa Inggris `0` shot, preview bersih.
  - `volcano`: `0` error, karakter `90.9%`, Bahasa Inggris `0` shot, preview bersih (`FINAL_CHK VOLCANO: errs=0`).
  - `battery`: `0` error, karakter `100.0%`, Bahasa Inggris `0` shot, preview bersih.
  - `rocket`: `0` error, karakter `72.7%`, Bahasa Inggris `0` shot, preview bersih (`FINAL_CHK ROCKET: errs=0`).
  - `reactor`: `0` error, karakter `100.0%`, Bahasa Inggris `0` shot, preview bersih.
  - `turbine`: `0` error, karakter `72.7%`, Bahasa Inggris `0` shot, preview bersih.
- **Uji Render Video Penuh `motion_qa_c5.mp4` (`1080×1920 @ 30fps`, `reactor` + `MISSION_CONTROL` + `flow_arrow` + TTS + Watermark + CTA):**
  - Durasi `9.79 dtk` (`2` shot, rata-rata `4.89s/shot`), rasio karakter `100%`, `stray_asterisks = 0`.
  - Audio: `-14.4 LUFS`, True Peak `-3.0 dBFS`, LRA `1.4 LU`, `digital_silence_60db_count = 0`.
  - Warna: `saturation_mean = 0.315`, `luminance_mean = 0.359`, `luminance_p5 = 0.122`, `luminance_p95 = 0.877`.
  - Inspeksi visual frame (`f1.png`, `f2.png`, `f3.png`): Menara pendingin + reaktor nuklir + panah emas 3D (`flow_arrow`) + label `REAKSI FISI NUKLIR` / `PENGATURAN BATANG KENDALI` + watermark `Doyanbelajar1` + CTA **LIKE & SUBSCRIBE `@Doyanbelajar1`** + caption karaoke tampil bersih tanpa tumpang tindih maupun karakter terpotong.
- **Sinkronisasi & Server Web:** Seluruh file skill `.agents/skills/diorama-explainer-shorts/` disalin ke `C:\Users\TUF GAMING\.gemini\config\skills\diorama-explainer-shorts\` dan `server.py` di-restart (`http://127.0.0.1:5000` -> `HTTP 200`).

---

## Lompatan Standar Visual *Story Motion* (`qSPLHlrF6DE` — Siklus 6 s/d 8)

Referensi target: [`https://youtube.com/shorts/qSPLHlrF6DE`](https://youtube.com/shorts/qSPLHlrF6DE) (`@storymotionss` — *Kapal Induk China Melempar Jet dengan Elektromagnet*, `hq1.jpg`, `hq2.jpg`, `hq3.jpg`, `hqdefault.jpg`).

### 1. Audit Celah & Pembaruan Arsitektur Engine 3D (`common.py`, `lighting.py`, `characters.py`, `style_bible.json`, `CARRIER_DECK.py`)
- **Bebas Bintik Noise + Ink Outline Menyeluruh:**
  - `ToonLit` di `common.py` diganti dari `Principled BSDF` (`Specular 0.15`) ke `Diffuse BSDF` murni bebas grain, sampel EEVEE Next dinaikkan `8 -> 16`, sudut bayangan matahari dikencangkan ke `1.0°`.
  - Menambah `add_ink_outline()` *scale-invariant* (memanggil `transform_apply(scale=True)` sebelum modifier `SOLIDIFY`) untuk seluruh torso, lengan, kaki, sepatu, helm, ikat pinggang, properti tangan (`stopwatch`, `tablet`), panah 3D `vfx.py`, seluruh arketipe `PROCEDURAL_PROP`, dan `CARRIER_DECK`.
- **Karakter 2.0 & Properti Genggam:**
  - Mata oval lebih ekspresif, jambul rambut di bawah helm ber-crest, ikat pinggang + gesper logam, mulut animasi melengkung terbuka menampilkan deretan gigi putih & lidah merah muda, sendi bahu rapat (`±0.134`), orientasi lengan menyebar keluar alami, serta perbaikan skala `Hand_R` (sebelumnya menyusutkan prop menjadi 1.3 cm) + aksi baru `hold_stopwatch`.
- **Aset Baru `CARRIER_DECK.py` + `EMALS_TRACK` + Atmosfer Sunset Berlapis:**
  - `CARRIER_DECK` mendukung mode dek (`mode="deck"`: lautan `340 m`, dek abu gelap, garis keselamatan kuning, **rel EMALS cyan menyala**, 2 jet tempur sayap menyapu, blast deflector, menara island bertingkat, traktor kuning, peti/drum, panah kuning di dek) dan mode ruang kendali MVDC (`mode="console"`: lantai kotak bergrid, panel dinding telemetri, konsol miring berdial pengukur bundar + tombol peluncur merah).
  - Menambah `EMALS_TRACK` (kumparan tembaga emas, busbar MVDC biru, rel cyan, shuttle merah) di `PROCEDURAL_PROP.py` serta klaster awan horizon 7-gumpalan berlapis di `build_scene.py`.

### 2. Siklus Latihan 6–8: Temuan Bug Nyata & Perbaikan Berkelanjutan
- **Cycle 6 (`cycle6_fujian`):**
  - *Bug tertangkap inspeksi visual:* (1) Mulut `0.8 mm` hilang karena `primitive_cube_add` sudah membakar ukuran ke vertex lalu dikalikan ulang skala kecil di `animate_character`; (2) `HandProp_Watch` menghadap ke langit; (3) Dial konsol sempat tenggelam di bawah meja miring; (4) `AIRLINER` komersial dan kamera curam dari fallback sempat bocor ke topik kapal induk.
- **Cycle 7 (`cycle7_fujian`):**
  - *Perbaikan & temuan lanjut:* Skala relatif mulut/gigi/lidah (`1.0×`) berhasil memunculkan ekspresi berbicara penuh di `diag_deck_crew.png` & `diag_stopwatch.png`, dan kamera curam kapal induk tersaring bersih. Terdeteksi sudut jam tangan perlu kompensasi penuh `-2.28 rad`, tanda `arm.y` terbalik membuat lengan terlipat ke depan gesper, dan aktor konsol dimajukan ke `y = -0.58` agar mendekati tombol peluncur.
- **Cycle 8 Regresi Lintas 7 Domain & Uji MP4 `1080×1920` (`cycle8_final`):**
  - **Hasil `lint_scene.py` & Pemeriksaan Visual 7 Domain Penuh (`100%` Lulus):**
    - `fujian` (`errs=0`, karakter `100.0%`, English `0`, `sheet=True`)
    - `sub` (`errs=0`, karakter `72.7%`, English `0`, `sheet=True`)
    - `volcano` (`errs=0`, karakter `90.9%`, English `0`, `sheet=True`)
    - `battery` (`errs=0`, karakter `100.0%`, English `0`, `sheet=True`)
    - `rocket` (`errs=0`, karakter `72.7%`, English `0`, `sheet=True`)
    - `reactor` (`errs=0`, karakter `100.0%`, English `0`, `sheet=True`)
    - `turbine` (`errs=0`, karakter `72.7%`, English `0`, `sheet=True`)
  - **Hasil Uji Video Penuh `fujian_c8_qa.mp4` (`1080×1920 @ 30fps`, suara `Orus`, `7.8 dtk`, `2` shot):**
    - Warna tepat masuk target `STYLE_BIBLE.md`: **`saturation_mean = 0.373`** (`[0.36–0.48]`), **`luminance_mean = 0.360`** (`0.36` target), **`luminance_p5 = 0.095`** (`<= 0.11`).
    - Audio: `-13.7 LUFS`, True Peak `-3.0 dBFS`, LRA `1.7 LU`, `digital_silence_60db_count = 0`, `stray_asterisks = 0`, karakter `100%`.
    - Inspeksi visual `f1.png`, `f2.png`: Tampilan dek kapal induk + jet + menara island + awan sunset + kru berseragam outline tegas + close-up memegang stopwatch menghadap kamera + overlay label/watermark/CTA/caption bersih (lalu disempurnakan dengan menggeser genggaman tangan ke tepi bawah stopwatch serta merapatkan posisi gigi atas ke rongga mulut).
- **Default Web Studio:** Suara narator default diubah menjadi **`Orus`** (`web/index.html`, `server.py`, `agent.py`), seluruh file skill disinkronkan, dan `docs/STYLE_BIBLE.md` diperkuat dengan Bab 6 **Standar Anti-Penurunan Kualitas**.



