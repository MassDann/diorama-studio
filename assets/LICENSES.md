# Asset Licenses & Provenance

Seluruh aset eksternal dan font yang digunakan dalam proyek ini 100% gratis, bebas royalti, dan berlisensi Public Domain / CC0 / OFL. Semua insignia/logo asli dihapus dan diganti marka generik.

| Asset ID / Name | Source & URL | License | Download Date | Modifications |
| :--- | :--- | :--- | :--- | :--- |
| `SPACE_STATION` (`International Space Station (ISS) (A).glb`) | NASA 3D Resources — [github.com/nasa/NASA-3D-Resources](https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/International%20Space%20Station%20(ISS)%20(A)) | Public Domain (NASA / US Gov) | 2026-11-25 | Remapped materials to `ToonLit` tokens, stripped textures/insignia, normalized scale/origin (`109 m` span, `+Y` forward, `+Z` up). |
| `MISSION_CONTROL` (`JSC Mission Control Room.glb`) | NASA 3D Resources — [github.com/nasa/NASA-3D-Resources](https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/JSC%20Mission%20Control%20Room) | Public Domain (NASA / US Gov) | 2026-11-25 | Remapped consoles & projection wall to `ToonLit` + `emissive_cyan`/`emissive_green`, normalized scale/origin. |
| `Montserrat` Font (`Montserrat-ExtraBold.ttf`, `Montserrat[wght].ttf`) | Google Fonts — [github.com/google/fonts/tree/main/ofl/montserrat](https://github.com/google/fonts/tree/main/ofl/montserrat) | SIL Open Font License (OFL 1.1) | 2026-11-23 | Used unmodified for top label chips and karaoke captions. |
| Procedural Assets (`EARTH`, `STARFIELD`, `CAPSULE`, `ISS_HYGIENE_BAY`, `EARTH_SHOWER`, `WATER_POUCH`, `HYGIENE_KIT`, `WATER_BLOB`, `ECLSS_WATER_RECYCLER`) & Cast Characters | Generated via Blender Python (`scripts/blender/models/*.py`) | Project Original (Procedural Code) | 2026-11-25 | Parametric geometry built from official NASA dimension specs, shaded with `ToonLit`. |
