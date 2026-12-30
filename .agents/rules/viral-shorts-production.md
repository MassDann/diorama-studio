# Viral Shorts & Reels Production Rules — Diorama Studio v4 (HTML5 Three.js + Gemini TTS)

Dokumen ini selaras dengan aturan utama repositori di [RULE.md](file:///c:/Code/remo/RULE.md).

---

## 1. Alur Cerita & Struktur Retensi YouTube Shorts
1. **Mengalir Tanpa Kartu Bab Kaku:** Dilarang menulis teks meta seperti `"SECTION 01"`, `"HOOK"`, `"TWIST RETENSI"`, atau `"OUTRO CTA"` pada layar maupun narasi.
2. **Tiga Titik Retensi Wajib:**
   - **Pembuka (3 Detik Pertama):** Kalimat kontras/mengejutkan yang langsung memancing rasa penasaran.
   - **Tengah Video:** Transisi pemicu penasaran sebelum mengungkap alasan ilmiah utama.
   - **Penutup:** Ajakan lisan natural khas YouTube Shorts (*"Mau tahu fakta sains keren lainnya? Langsung like dan subscribe channel ini sekarang!"* — jangan menyebut nama channel di dalam narasi suara).
3. **100% Bahasa Indonesia & Fakta Terverifikasi:** Seluruh narasi, header editorial, `addCallout3D`, dan `addDataCard3D` wajib Bahasa Indonesia bersih tanpa istilah Inggris bocor, tanpa tanda kurung `()`/`[]`, dan bersumber dari riset multi-sumber (`OpenAlex`, `arXiv`, `NASA`, `Wikipedia`).

---

## 2. Standar Mutlak Visual 3D (Zero-3D-Bug & Anti-Polos)
1. **100% Sesuai Konteks Fisik Topik:**
   - Jangan pernah menaruh aset yang tidak relevan dengan kalimat/topik.
   - Perhatikan konteks induk fisik benda: mesin turbofan (`addCutawayEngine`) menempel di bawah sayap/pylon pesawat (bukan tabung telanjang di aspal); jendela kabin (`addCabinWindow`) dan kursi penumpang (`addCabinSeat`) berada di dalam `env: "cabin_interior"` (bukan di jalan aspal bandara).
   - Jika topik baru belum memiliki helper bawaan, rakit model 3D kustom di `setup_js` dengan **minimal 10–16 sub-mesh berlapis** (`metalMat`, `glassMat`, `mat`, `glowMat`) di atas `addPedestal` atau lantai (`snapToFloor`). Sensor WebGL otomatis menolak objek polos `< 5` sub-mesh (`LOW_DETAIL_3D`).
2. **Fisika `THREE.Box3` Wajib Lulus:**
   - **Nol Tenggelam / Nol Melayang Salah:** Roda pesawat, kaki karakter, kursi, konsol radar, dan objek darat wajib menapak presisi di `floorY`.
   - **Nol Tabrakan 3D:** Objek utama, karakter Roblox, kartu data, dan objek langit (`addSun`, `addStormCloud`) tidak boleh saling menembus.
   - **Nol Terpotong Layar 9:16:** Jarak kamera otomatis menyesuaikan lebar gabungan `THREE.Box3` agar seluruh subjek masuk utuh di dalam frame `1080×1920`.

---

## 3. Tipografi HUD, Karakter Roblox & Audio
1. **HUD Bersih (Anti "AI Slop"):** Header kiri-atas memakai gaya **Editorial Minimalist** (garis aksen vertikal + teks bersih tanpa kotak pill berlapis-lapis dan tanpa emoji di dalam kanvas 3D).
2. **Caption Karaoke Bebas Tumpuk:** Kata aktif membesar secara terukur dengan perhitungan `slotW` penuh dan pemecahan otomatis 2 baris untuk kata panjang.
3. **Karakter Modern Roblox R6/R15:** Wajah hidup (berkedip & mulut bergerak saat bicara), rambut 3D rapi di atas mata, pakaian bertekstur, dan bayangan kontak gradien hitam lembut.
4. **Audio Broadcast:** Narator default **Orus** (`gemini-3.1-flash-tts-preview`), tempo seimbang `2.20–2.32 kata/dtk`, loudness `-14 ± 1 LUFS`, `0` digital silence.
