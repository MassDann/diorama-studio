# Lessons Learned — Diorama Explainer Shorts Production

> **WAJIB DIBACA DI AWAL SETIAP SESI BARU DAN DIJADIKAN CHECKLIST SEBELUM RENDER.**

Format tiap entri: **Gejala -> Penyebab -> Aturan Baru -> Tes yang Mencegahnya**

---

## Siklus Perbaikan "Topic-Fidelity & Zero-Bug" (`2026-11-29`)

### L-001 — Footage Generik ISS & Aviasi Bocor ke Topik Bulan (`B-001`)
- **Gejala:** Video bertema Bulan (`20261128_1420`) hanya menampilkan ISS (`SPACE_STATION`), `ISS_HYGIENE_BAY`, dan `MISSION_CONTROL` dalam 3 setup berulang tanpa objek Bulan sama sekali.
- **Penyebab:** Asset registry tidak memiliki tag topik serta tidak ada model 3D `MOON` & `EARTH_MOON_SYSTEM`, sementara fallback `agent.py` mengelompokkan seluruh topik luar angkasa ke preset ISS.
- **Aturan Baru:** Setiap aset di `assets/registry.json` wajib bertag topik (`moon`, `aviation`, `iss`, `netral`); `lint_scene.py` menolak aset di luar tag topik beat; minimal 12 setup unik per 90 dtk, max 2x ulang per kombinasi set+hero+kamera, dan dilarang menutup video non-ruangan di ruangan generik.
- **Tes yang Mencegahnya:** `tests/regression/test_regressions.py::check_b001_topic_footage` dan `tests/regression/run_all.py` (cek 3 topik berbeda `F08`, `F01`, `F06`).

### L-002 — Teks Mentah Wikipedia, Daftar Pustaka, dan Kata Inggris Bocor ke Naskah (`B-002`, `B-003`, `B-004`)
- **Gejala:** Narasi & caption memuat `== Rujukan ==`, `Makarov, Valeri V.; et al.`, frasa Inggris mentah, tanda kurung `(gravitational`, serta judul disisipkan di tengah kalimat (`...menurut data rekayasa modern?`).
- **Penyebab:** Generator naskah langsung memotong kalimat dari ringkasan sumber mentah Wikipedia tanpa *claim ledger* terstruktur dan tanpa linter kata/tanda baca sebelum TTS.
- **Aturan Baru:** Wajib membangun Dossier Fase 0 (`scope.md`, `sources.json`, `dossier.json`, `CEK_MANUSIA.md`) terlebih dahulu (`>=10` halaman HTTP 200 dari `>=5` domain berbeda, `>=3` Tier 1), mengaudit via `scripts/lint_dossier.py` (Gerbang G0), memetakan 100% kalimat di `script_map.md`, dan meluluskan `scripts/lint_script.py` (Gerbang G1) sebelum TTS.
- **Tes yang Mencegahnya:** `scripts/lint_dossier.py`, `scripts/lint_script.py`, dan `check_b002_b003_b004_script`.

### L-003 — Chip Terpotong & Pemilihan Kata Acak/Algoritmis (`B-005`, `B-006`, `B-007`)
- **Gejala:** Label chip atas terpotong menjadi `"KENAPA KITA SELALU MELIH"` dan diisi potongan kata acak (`SELALU`, `VALERI`, `RESONANCES`), sementara highlight kuning dipilih algoritma posisi kata tengah.
- **Penyebab:** `agent.py` memotong string `[:24]`, sedangkan `ui.py` tidak mendukung *wrapping* 2 baris di dalam chip dengan padding terukur.
- **Aturan Baru:** Label chip wajib diambil utuh dari daftar `LABEL CHIP` dossier (`<=32` karakter), diukur lebar teksnya, dikecilkan bertahap (min `14px`) lalu dibungkus 2 baris bila perlu (DILARANG memotong karakter). Highlight kuning hanya berasal dari tanda `*bintang*` editorial (`<=2` frasa/kalimat).
- **Tes yang Mencegahnya:** `check_b005_b006_chips`, `check_b007_highlights`, dan `ui.chip_layout_metrics` test padding `>= 8px`.

### L-004 — Karakter Membelakangi Kamera, Terpotong Tepi Frame, & "Cincin Emas" di Kaki (`B-008`, `B-009`, `B-010`)
- **Gejala:** Kontroler menghadap menjauhi kamera sehingga hanya terlihat oval polos + headset; `ISS_FootLoop_0.3` emas muncul tepat di bawah sepatu aktor sehingga tampak seperti cincin emas; aktor berdiri di luar batas horizontal `9:16` saat `lens=50mm` dan `y=-3.5`; karakter berdiri diam di banyak shot.
- **Penyebab:** Koordinat `x = -1.15` melampaui horizontal FOV `9:16` (`±0.70m` pada 50mm/`3.5m`), `rot=22` membelakangi kamera, warna bayangan `anchor_dark_3` bernuansa cokelat-oranye di atas torus emas lantai ISS, dan minim variasi `action`.
- **Aturan Baru:** Hitung batas FOV horizontal `9:16` sebelum menempatkan aktor & hero berdampingan; gunakan wajah lengkap & `yaw <= 60°` terhadap kamera; `get_contact_shadow_mat()` memakai hitam netral `(0,0,0)` terdesaturasi tanpa cincin emas di kaki; `idle <= 15%` shot.
- **Tes yang Mencegahnya:** `check_b008_b009_b010_characters` + `verify_contact_shadow_pixel` + inspeksi `PASSENGER_A` turnaround & `preview_sheet.png`.

### L-005 — Warna Terlalu Pucat/Terbakar & CTA Menimpa Subjek (`B-012`, `B-013`)
- **Gejala:** Video antariksa sebelumnya bersaturasi `0.301` (`<0.36`) dan `p95=0.82` (`>0.75`); kartu CTA `LIKE/SUBSCRIBE` muncul besar di tengah-bawah (`y=0.665*H`) menimpa subjek karakter.
- **Penyebab:** Latar ruang angkasa gelap tanpa gradasi biru kosmik menurunkan saturasi sementara gain putih melampaui `0.75`; CTA ditaruh di tengah panggung selama `3.5s`.
- **Aturan Baru:** Kalibrasi `setup_compositor()` (curve shoulder `p95 <= 0.74`, jaga `sat ∈ [0.36, 0.48]`, `lum ∈ [0.30, 0.42]`, `p5 <= 0.11`); tampilkan CTA hanya **3,0 dtk terakhir** di **zona aman bawah-kanan** di bawah garis caption (`cap_y = 0.745*H`, `0` overlap bbox).
- **Tes yang Mencegahnya:** `check_b012_color` + `check_b013_overlay_bboxes`.

### L-006 — Kontrol Durasi 90 dtk (±5%) & Verifikasi Whisper Caption Sync (`B-011`, `B-014`)
- **Gejala:** Video hanya 53 dtk (`<85.5 dtk`), dan beberapa token punctuation/Inggris merusak pencocokan kata caption.
- **Penyebab:** Naskah terlalu pendek (~120 kata), dan `tts_gemini.py` belum mengunci `target_duration` dari storyboard serta membatasi durasi tahan per kata.
- **Aturan Baru:** Naskah 90 dtk wajib ~210–220 kata dalam 20–26 shot (`3.5–5.0s` rata-rata); `tts_gemini.py` menyesuaikan tempo ke `target_duration ± 5%` dan membatasi durasi tiap token `<= 0.95s`; `qa_video.py` mengukur sinkronisasi akhir dengan `faster-whisper` (`>=90%` kata dalam `±0.25s`, nol kata tertahan `>1.2s`).
- **Tes yang Mencegahnya:** `check_b011_rhythm` dan `check_b014_caption_sync`.

### L-007 — Blok `replace` Tak-Seimbang di `align_chunk_words` Menyebabkan Drift `-0.35s` Setelah Jeda Kalimat (`B-014`)
- **Gejala:** Pada klip uji 1 (`clip1_hook`), kata awal kalimat kedua (`"Pola"`) muncul `0.352s` lebih cepat daripada audio asli dan menurunkan akurasi sync di bawah `90%`.
- **Penyebab:** Whisper kerap menggabungkan dua kata pendek Bahasa Indonesia (mis. `"kawah sisi"` -> `"kawasisi"`) sehingga `SequenceMatcher` menghasilkan `tag == "replace"` dengan panjang tak sama (`i2-i1 != j2-j1`). Kode lama mengabaikan seluruh blok `replace` itu sehingga pengisi celah menarik waktu mulai dari akhir kata sebelum jeda kalimat (`0.25s` ke belakang).
- **Aturan Baru:** Setiap blok `replace` tak-kosong di `align_chunk_words()` wajib mengunci rentang akustik `[asr_words[j1]["start"], asr_words[j2-1]["end"]]` dan mendistribusikannya proporsional terhadap panjang karakter token, sedangkan `qa_video.py` & `test_regressions.py` wajib memakai Whisper model `base` (bukan `tiny`).
- **Tes yang Mencegahnya:** `check_b014_caption_sync` (`94,0%` pada `out/final.mp4`).

### L-008 — `ColorBalance Lift` Rendah pada Latar Biru Kosmik Melonjakkan Saturasi HSV (`B-012`)
- **Gejala:** Penurunan `cb.lift` ke `(0.83, 0.84, 0.86)` membuat `luminance_mean` anjlok ke `0.266` sementara `saturation_mean` melonjak ke `0.554` (`> 0.48`).
- **Penyebab:** `lift` mengurangkan kanal RGB secara linear sehingga kanal R pada langit biru tua mendekati nol sementara kanal B tetap tinggi, memicu `(B - R)/B -> ~0.95` dalam metrik saturasi HSV. Selain itu, overlay putih/krem menambah `+0.02` pada `luminance_p95`.
- **Aturan Baru:** Untuk menurunkan `p5` dan `p95`, jaga `cb.lift` dekat netral (`0.94`), kendalikan saturasi lewat `CompositorNodeHueSat` (`~0.64`), dan pangkas `p95` khusus di bahu kurva RGB (`(0.68, 0.56)` -> `(1.0, 0.62)`) setelah memverifikasi 8 sampel shot representatif (`fps=1`) sebelum render penuh 90 dtk.
- **Tes yang Mencegahnya:** `check_b012_color` (`sat=0.391`, `lum=0.366`, `p5=0.094`, `p95=0.742` pada `out/final.mp4`).

### L-009 — Aturan Build-First: Dilarang Memakai Footage/Aset Asal Bila Aset Topik Belum Tersedia (`B-001`)
- **Gejala:** `_fallback_v3_storyboard()` dan `_sanitize_storyboard_v3()` di `agent.py` sebelumnya memaksa topik luar angkasa non-ISS maupun topik umum masuk ke `SPACE_STATION`, `ISS_HYGIENE_BAY`, atau `MISSION_CONTROL`, serta menghapus custom `parts` pada `PROCEDURAL_PROP`.
- **Penyebab:** Jalan pintas memakai aset eksisting agar storyboard cepat terisi walaupun tidak sesuai konteks kalimat/topik.
- **Aturan Baru (Build-First):** Jika aset 3D spesifik konteks belum ada di `assets/registry.json`, **buat model/modul 3D baru di `scripts/blender/models/` + daftarkan di `assets/registry.json` lebih dulu** (atau gunakan `PROCEDURAL_PROP` custom `parts` spesifik konteks pada jalur otomatis) dan DILARANG KERAS menambal dengan aset ISS/Mission Control/Aviasi yang tidak nyambung.
- **Tes yang Mencegahnya:** `tests/regression/test_regressions.py::run_unit_checks` memverifikasi `_fallback_v3_storyboard` bebas aset ISS/Mission Control untuk topik Bulan & topik non-ISS (`gunung berapi`, `lubang hitam`).

## L-010: Bahaya Substring Match Tanpa Batas Kata (`ban` di `lubang`, `es` di `fotosintesis`, `aki` di `kaki`) (2026-12-03)
- **Gejala:** Topik **"Apa yang Terjadi Jika Kita Jatuh ke Lubang Hitam?"** terklasifikasi sebagai topik **aviasi**, mengambil riset Wikipedia **Boeing 777 & Aircraft tire**, dan merender pesawat Boeing alih-alih lubang hitam. Hal serupa terjadi pada `"es"` di `"fotosintesis"` dan risiko `"aki"` di `"kaki"`.
- **Penyebab:** Pengecekan kata kunci di `agent.py` menggunakan substring polos (`"ban" in tl`, `"es" in tl`, `tok in hay`) yang cocok ke potongan kata lain, ditambah duplikasi logika klasifikasi di 4 fungsi berbeda.
- **Aturan Baru:** Seluruh deteksi kata kunci topik **WAJIB** menggunakan satu helper tunggal `_classify_topic()` & `_has_kw()` berbasis batas kata penuh (`\b...\b`), dilarang menduplikasi daftar kata kunci substring, dan `av_allowed` tidak boleh dipicu hanya oleh satu kata kiasan di narasi.
- **Tes yang Mencegahnya:** `tests/regression/test_regressions.py` kini menguji matriks multi-topik anti-pembajakan (`Lubang Hitam`, `Fotosintesis`, `Sayap Burung`, `Kaki Kucing`, `Perbandingan Gravitasi`, `Es Kristal`, `Pesawat Mengerem`, `Gunung Berapi`, `Kapal Selam`, `Kapal Induk`).
