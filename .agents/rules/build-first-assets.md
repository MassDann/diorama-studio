# ATURAN WAJIB ASET 3D: DILARANG ASAL PAKAI, BUAT DULU KALAU BELUM ADA

> **ATURAN MUTLAK UNTUK SEMUA VIDEO (BERLAKU DI TERMINAL MAUPUN WEB):**
> 1. **DILARANG menggunakan aset 3D yang tidak ada hubungannya dengan topik video** (contoh: topik bukan luar angkasa/ISS tapi pakai `ISS_HYGIENE_BAY` atau `SPACE_STATION`; topik bukan penerbangan tapi pakai `AIRLINER`; topik bukan ruang kendali tapi pakai `MISSION_CONTROL`).
> 2. **Jika aset 3D belum tersedia, BUAT DULU aset 3D-nya sebelum lanjut merender.** Jangan pernah menambal kekosongan dengan aset lain yang tidak nyambung.
> 3. **WAJIB beri keterangan sedang membuat aset apa** (di terminal maupun di log/progress Web Studio) setiap kali aset 3D baru sedang dibuat.
4. **WAJIB Detail Tinggi & Konteks Dudukan Fisik (Anti-Aset-Telanjang):**
   - Setiap komponen tidak boleh berdiri sendirian atau melayang tanpa induk fisiknya:
     - `LANDING_GEAR` wajib disertai perut bodi pesawat, ruang roda (*wheel well*), dan pintu bay terbuka di atasnya.
     - `TURBINE_ENGINE` wajib menempel pada *pylon* dan sayap/bodi pesawat, bukan ditaruh di atas kotak abu-abu di landasan kosong.
     - `AIRCRAFT_TIRE` mandiri wajib memakai ganjal roda (*wheel chocks*) dan dongkrak/penyangga as (*jack stand*).
   - Aset 3D baru (`CUSTOM_*` atau `.py` baru) wajib dirakit detail (`8–12+ parts` terstruktur dengan *bevel*, klem/pipa/baut, warna kontras, serta dudukan/konteks lingkungannya).

---

## 1. Jalur Web Studio (`server.py` / `agent.py`)
Ketika membuat video dari **Web UI (`http://127.0.0.1:5000`)**:
- Jika topik sudah punya model permanen di `assets/registry.json` (misal `AIRLINER`, `MOON`, `EARTH_MOON_SYSTEM`, `CARRIER_DECK`), gunakan model tersebut sesuai konteks.
- Jika aset untuk topik belum ada di `registry.json`, `agent.py` **WAJIB merakit aset 3D baru secara prosedural** lewat `PROCEDURAL_PROP` (baik `archetype` bawaan maupun custom `parts` hingga 12 primitif 3D + warna + animasi) — **DILARANG** jatuh ke aset ruangan generik seperti `MISSION_CONTROL` atau `ISS_HYGIENE_BAY`.
- Sistem **WAJIB melaporkan keterangan** di log & status progress web:
  `Sedang membuat aset 3D baru (prosedural): <nama aset / custom parts> untuk topik "<judul>"...`
- **Batasan Web:** Jalur Web bisa langsung membuat aset 3D baru secara prosedural (`PROCEDURAL_PROP` + custom `parts`), tetapi **tidak menulis file modul `.py` permanen baru** ke `scripts/blender/models/`. Untuk model 3D kompleks permanen yang sangat detail (setara `MOON.py` atau `AIRLINER.py`), gunakan jalur Terminal.

## 2. Jalur Terminal / CLI (Agent + Blender)
Ketika membuat video lewat **Terminal**:
1. Cek `assets/registry.json` sebelum menyusun storyboard.
2. Jika objek utama belum ada atau belum akurat:
   - **Informasikan ke pengguna** aset 3D apa yang sedang dibuat (`"Sedang membuat aset 3D baru: <NAMA_ASET>..."`).
   - Buat modul model 3D baru di `.agents/skills/diorama-explainer-shorts/scripts/blender/models/`.
   - Daftarkan aset beserta `tags` topiknya ke `assets/registry.json`.
   - Render & cek preview/thumbnail aset 3D-nya dulu sebelum merender seluruh video.
3. Jalankan seluruh gerbang kualitas (`G0–G8`) termasuk `lint_scene.py` (`0` aset off-topic) dan `tests/regression/run_all.py`.
