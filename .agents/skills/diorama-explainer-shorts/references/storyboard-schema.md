# Storyboard Schema and Catalogs (Aviation & Space Extended)

Contents: top level · scene · cast · props & animation · sets · palettes · camera · 2.5D depth · captions & clock · extending

## Top level

```json
{
  "title": "free text",
  "size": "720x1280",       // WxH; use 1080x1920 for the final render
  "fps": 30,
  "seed": 7,                // changes crowd jitter / tree / star layout
  "audio": "narration.mp3", // optional, paths relative to this JSON
  "words": "words.json",    // optional word timestamps (see tts.py / align_words.py)
  "music": "bg.mp3", "music_volume": 0.14,   // optional, auto-ducked under narration
  "sfx": [{"file": "sfx/rocket.wav", "at": 12.4, "volume": 0.8}],
  "captions": true,
  "font": "path/to/Montserrat-ExtraBold.ttf", // optional
  "scenes": [ ... ]
}
```

## Scene

| key | meaning |
|---|---|
| `set` | `street` `hall` `room` `meeting` `closeup` `sky` `airfield` `cockpit` `space` `launchpad` `mission_control` `cabin` |
| `palette` | `day` `dawn` `dusk` `night` `warm` `cool` `forest` `olive` `space` `launch_sunrise` `cabin_dim` `orbit` |
| `set_options` | per-set options (below) |
| `label` | text of the cream chip at the top (auto-uppercased). Keep under ~32 chars |
| `clock` | `"07:14"`, `"02:40"`, `["06:00","12:00"]`, or countdown `["T-00:10", "T+00:00"]` |
| `narration` | caption text; `*word*` or `*two words*` highlights yellow |
| `duration` | seconds; only used when there is no audio (otherwise ≈ words / 2.6 per second) |
| `cast` | list of characters / crowds |
| `props` | list of props (static or animated) |
| `camera` | string or object (below) |
| `bob` | idle-bob multiplier for characters (0 = frozen, default 1) |

## Cast

Single character (all keys optional except position):
```json
{"role": "astronaut", "x": 0.4, "y": 0.86, "h": 0.40, "mood": "smile", "arms": "point", "flip": false}
```
- `x`,`y` are **stage coordinates** (0..1 across the visible frame); `y` is where the **feet** stand.
- `h` = full figure height as a fraction of frame height. Defaults to 0.24 (auto-scaled on `street`).
- Draw order is by `y` (lower on screen = in front).
- `role`:
  - Historical / civilian: `civilian` `soldier` `guerilla` `officer` `leader` (black suit + peci) `leader_suit` `delegate` `sultan` (crown) `dutch` (helmet) `observer` (glasses)
  - Aviation & Space: `pilot` (leather jacket + pilot cap with goggles) `astronaut` (white spacesuit + transparent bubble helmet, face visible) `engineer` (shirt, tie, glasses, headset) `controller` (console operator with headset and red tie)
- Overrides: `hat` (`none peci beret cap crown helmet bubble_helmet pilot_cap headset`), `hatcolor`, `body`, `skin` (RGB), `mood` (`neutral angry worried shout smile`), `arms` (`down up point cross`), `glasses`, `tie` (RGB), `sash`, `look` (-1..1 pupil direction), `flip`, `seated` (crop at the hips - for behind desks/tables/cockpit).

Crowd:
```json
{"crowd": {"n": 7, "role": "engineer", "roles": ["engineer","controller"], "x0": 0.1, "x1": 0.9,
           "y": 0.72, "h": 0.26, "mood": "smile"}}
```
On `hall` and `mission_control` sets, use `"row": 0|1|2` instead of `y`/`h`.

## Props & Animation System

Props can be placed statically or animated across the scene:
```json
{"type": "tank", "x": 0.5, "y": 0.6, "w": 0.3, "layer": "bg"}
{"type": "airplane", "x": 0.2, "y": 0.4, "w": 0.3, "jet": true,
 "anim": {"move": [[0.1, 0.45], [0.9, 0.30]], "rotate": [-4, -8], "scale": [1.0, 0.8], "ease": "inout"}}
```

### Prop Catalog

| type | default layer | parameters | notes |
|---|---|---|---|
| `airplane` | bg | `jet: bool`, `flip: bool` | Classic propeller plane or sleek jet airliner with two-tone shading |
| `rocket` | bg | `flame: bool`, `flame_flicker: float` | Multi-stage Saturn V rocket with fins, stages, and dynamic exhaust flame |
| `capsule` | bg | | Apollo Command & Service Module (CSM) with SPS engine & docking probe |
| `lunar_module`| bg | | Apollo Lunar Module (Eagle) with golden foil descent stage, 4 landing legs & ascent cabin |
| `satellite` | bg | | Satellite with golden bus body and blue photovoltaic solar array wings |
| `planet` | bg | `kind: "earth"\|"mars"` | Celestial sphere with continents, two-tone terminator shading, atmospheric rim glow |
| `moon` | bg | | Lunar sphere with dark maria patches, impact craters, and spherical two-tone shadow |
| `space_station`| bg | | Modular space station with truss, pressurized modules, and solar arrays |
| `windsock` | fg | | Airport windsock with orange and white tapered cone |
| `console` | fg | | Mission control workstation terminal with glowing CRT monitor and indicator light banks |
| `radar_dish` | bg | | Ground telemetry tracking parabolic dish on pedestal |
| `flag` | fg | `colors: [[r,g,b],[r,g,b]]` | Waving flag (defaults to red-white; accepts custom colors) |
| `tank` | bg | | Front view low-poly military tank |
| `siren` | fg | `pole: float` | Air raid siren horns |
| `radio` | fg | `glow: bool` | Vintage glowing vacuum tube radio |
| `tripod` | bg | | Film/photo camera on tripod |
| `globe` | bg | | Line-art globe emblem |
| `map` | fg | | Strategic map on table |

### Animation Schema (`anim`)
- `move`: `[[x0, y0], [x1, y1]]` (linear or eased motion across stage coordinates).
- `rotate`: `[rot0, rot1]` or `rot` (degrees, visual clockwise/counter-clockwise).
- `scale`: `[s0, s1]` or `s` (zoom/scale factor).
- `ease`: `"inout"` (cosine smooth easing) or `"linear"`.

## Sets and Options

- `sky` – Full sky diorama with gradient, sun/moon, multi-layered low-poly parallax clouds, and distant jagged mountain ridges with atmospheric haze.
- `airfield` – Perspective runway (`Persp`), dashed centerline, threshold piano keys, aircraft hangar, control tower, windsock.
- `cockpit` – Cockpit interior looking through dual front windshields at the sky, glareshield dashboard with circular altimeter, attitude indicator, compass dials, twin pilot seats.
- `space` – Cosmic void with deterministic starfield (150 stars), colorful soft nebula gas clouds, distant Earth/Moon sphere, and orbital trajectory curve.
- `launchpad` – Launch mount apron, massive red steel Launch Umbilical Tower (LUT) with truss cross-bracing and swing arms, flame trench smoke billows.
- `mission_control` – Houston style flight control room with massive front world projection screen (orbital tracks + telemetry readouts) and tiered console rows (`"row": 0|1|2`).
- `cabin` – Spacecraft capsule interior with curved ribbed bulkheads and a large circular observation porthole viewing Earth or the Moon in deep space.
- `street` – Perspective colonial street with buildings, monument, road.
- `hall` – Tiered assembly hall with globe emblem.
- `room` – Wooden interior with window, lamp, table.
- `meeting` – War room table with map.
- `closeup` – Close focus wall.

## 2.5D Depth System
Notice: this is **2.5D procedural projection**, not a 3D polygonal mesh:
1. **Contact Shadows**: Soft translucent dark ellipses (`alpha=65-70`) rendered directly under character feet and ground props.
2. **Two-Tone Shading**: Solid surfaces feature crisp light-facing and shadow-facing color splits (planets, rockets, airplanes, lunar lander).
3. **Atmospheric Haze**: Distant mountains, runways, and skyline elements are blended into sky colors via `lerp(col, sky, factor)`.
4. **Parallax Motion**: Background layers, foreground elements, and actors move at different relative screen rates as camera pushes or pans.

## Palettes (Mood → Look)
- `space` – Deep void sky `(4, 6, 16)`, cosmic navy, cyan window highlights, heavy vignette.
- `launch_sunrise` – Fiery golden dawn sky `(240, 112, 82)` to `(255, 206, 132)` with warm morning glow.
- `cabin_dim` – Moody low-light capsule interior with electric cyan gauge glow.
- `orbit` – Pitch black cosmic space with stark white solar illumination.
- `day` `dawn` `dusk` `night` `warm` `cool` `forest` `olive`.

## Camera
- `push_in` `pull_out` `pan_left` `pan_right` `pan_up` `pan_down` `static` `custom`.

## Captions and Clock
- **Clock**: supports `"07:14"`, countdown `["T-00:10", "T+00:00"]`, minute-second `["02:40", "03:15"]`, and legacy `["06:00", "12:00"]`.
- **Captions**: SATU kata per saat (one word at a time) in Montserrat ExtraBold, white with navy outline, highlighted keywords in yellow (`*word*`).
