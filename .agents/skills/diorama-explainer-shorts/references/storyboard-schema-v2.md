# Storyboard Schema v2.0 (True 3D Blender Engine)

Format skema storyboard v2 dirancang untuk engine 3D prosedural Blender EEVEE (`build_scene.py`) dan overlay UI (`overlay.py`).

## 1. Struktur Root
```json
{
  "title": "Kenapa Ban Pesawat Gak Meledak Pas Landing?",
  "version": "2.0.0",
  "audio": "narration.mp3",
  "words": "words.json",
  "bgm": {
    "file": "audio/space_pad.wav",
    "volume": 0.12,
    "ducking": 0.08
  },
  "shots": [
    {
      "id": "shot_01",
      "duration": 4.2,
      "narration": "Pesawat seberat 400 ton menghantam aspal di kecepatan *260 kilometer per jam*.",
      "set": "airfield",
      "palette": "dusk",
      "camera": {
        "preset": "wide_high_angle",
        "dolly": [ [0, -12, 6], [0, -10, 5] ],
        "target": [0, 0, 1.2],
        "fov": 45
      },
      "lighting": {
        "mood": "dusk",
        "sun_energy": 3.0,
        "sun_rotation": [0.8, 0.3, -0.6]
      },
      "actors": [
        {
          "role": "pilot",
          "pos": [-1.5, 0, 0],
          "action": "walk",
          "scale": 1.0
        }
      ],
      "props": [
        {
          "type": "airplane",
          "pos": [0, 0, 0],
          "anim": { "move": [[-5, 8, 1], [2, 0, 0]] }
        }
      ],
      "label_events": [
        { "at": 0.0, "text": "BEBAN MAUT PENDARATAN" }
      ],
      "sfx_cues": [
        { "at": 0.1, "file": "audio/whoosh_transition.wav", "volume": 0.35 }
      ]
    }
  ]
}
```

## 2. Fitur Baru v2
1. **`label_events` per Kalimat**: Label chip krem membulat tidak lagi terkunci per adegan, tetapi dapat berganti di tengah shot tepat saat kalimat baru diucapkan (`pop-in 0.15s`).
2. **Kamera Perspektif 3D & Dolly**: Kamera memiliki posisi awal, posisi akhir (dolly-in 3-8% / pan), target bidik, dan FOV.
3. **Rig Aktor Prosedural**: Aktor memiliki status aksi (`idle`, `walk`, `crouch`, `point`, `talk`, `react`).
4. **Lighting 3D**: Low-angle sun dengan bayangan panjang, point light interior ~2700K dengan kolam cahaya di lantai, dan emissive glow pada dial konsol.
5. **Kompatibilitas Mundur**: Jika storyboard v1 dimasukkan, adaptor v2 otomatis mengonversinya menjadi daftar shot v2.
