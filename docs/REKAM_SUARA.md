# Panduan Rekaman Suara Manusia (Human Voiceover Master Standard)

> **Catatan Kualitas**: Sebagai AI, saya tidak memiliki telinga biologis untuk menilai nuansa vokal emosional manusia secara subjektif. Kualitas audio dievaluasi murni melalui pengukuran standar industri (EBU R128 Loudness, True Peak, LRA, Spectral Analysis). Untuk kualitas bioskop tertinggi yang melampaui Text-to-Speech (TTS), gunakan rekaman suara manusia asli mengikuti pedoman ini.

---

## 1. Karakter Suara & Gaya Tutur
- **Profil Narator**: Pria dewasa berbobot, tenang, berwibawa, dan investigatif (gaya dokumenter sejarah/sains tempo cepat seperti National Geographic / Vox / Anatomi ID).
- **Tempo Bicara**: **2,4 – 2,6 kata per detik**. Jangan terlalu lambat (akan membosankan) dan jangan terburu-buru (kehilangan artikulasi). Durasi total naskah ~220–240 kata untuk 90–100 detik.
- **Dinamika & Penekanan**: Berikan penekanan tegas (*punchy emphasis*) pada setiap kata kunci yang ditandai bintang `*seperti ini*` di naskah.

---

## 2. Pengaturan Perangkat & Ruangan
- **Mikrofon**: Condenser atau Dynamic (Shure SM7B, Rode NT1, atau sekelasnya) dengan pop filter.
- **Jarak Mikrofon**: Dekat (10–15 cm dari bibir) dengan teknik *proximity effect* ringan untuk menangkap ketebalan frekuensi rendah vokal (~100–250 Hz).
- **Format File Master**: WAV 48.000 Hz, 24-bit PCM, Mono.

---

## 3. Rantai Efek Audio (DSP Chain)
1. **High-Pass Filter (Low Cut)**: Potong frekuensi sub-bass di bawah **70 Hz** untuk menghilangkan getaran lantai dan plosive "P"/"B".
2. **Noise Gate**: Terapkan threshold ringan (-48 dB) agar ruangan hening mutlak saat jeda antar kalimat.
3. **Kompresi**: Ratio **3:1**, Attack **15 ms**, Release **120 ms** untuk meratakan dinamika vokal agar konsisten dan bertenaga.
4. **Presence Equalizer**: Boost halus **+2.5 dB di frekuensi 3.000 Hz (Q=1.2)** agar vokal terdengar tajam dan menembus instrumen latar.
5. **Mastering Loudness**: Normalisasi akhir ke **-14 LUFS (±1 LUFS)** dengan True Peak maksimum **-2.5 dBTP**.

---

## 4. Cara Mengintegrasikan ke Pipeline Video
1. Simpan rekaman audio ke: `out/narration.mp3` atau `out/narration.wav`.
2. Jalankan sinkronisasi kata otomatis dengan Faster-Whisper:
   ```bash
   python .agents/skills/diorama-explainer-shorts/scripts/align_words.py out/narration.wav --lang id --model base --out out/words.json
   ```
3. Render video 3D:
   ```bash
   python make_video.py out/storyboard.json -o out/final.mp4 --size 1080x1920 --ss 2
   ```
