import bpy
import math
from ..common import get_style_bible, token_mat, create_primitive

# Detailed stylized low-poly ToonLit domain archetypes (origin z=0, +Y forward/side)
ARCHETYPES = {
    "TURBINE_ENGINE": [
        # High-bypass cutaway turbofan mounted under an aircraft wing pylon + fuselage wall (never sitting on a random ground box!)
        {"shape": "cylinder", "pos": [0, 0.05, 1.28], "rot": [90, 0, 0], "scale": [1.46, 1.46, 1.55], "token": "livery_navy"},
        {"shape": "torus", "pos": [0, -0.72, 1.28], "rot": [90, 0, 0], "scale": [1.48, 1.48, 0.90], "token": "metal_chrome"},
        {"shape": "cylinder", "pos": [0, -0.70, 1.28], "rot": [90, 0, 0], "scale": [1.28, 1.28, 0.14], "token": "metal_dark"},
        {"shape": "cone", "pos": [0, -0.88, 1.28], "rot": [-90, 0, 0], "scale": [0.34, 0.34, 0.44], "token": "livery_red", "anim": "spin"},
        {"shape": "cube", "pos": [0, -0.74, 1.28], "rot": [15, 0, 0], "scale": [1.18, 0.06, 0.15], "token": "metal_chrome", "anim": "spin"},
        {"shape": "cube", "pos": [0, -0.74, 1.28], "rot": [15, 45, 0], "scale": [1.18, 0.06, 0.15], "token": "metal_chrome"},
        {"shape": "cube", "pos": [0, -0.74, 1.28], "rot": [15, 90, 0], "scale": [1.18, 0.06, 0.15], "token": "metal_chrome"},
        {"shape": "cube", "pos": [0, -0.74, 1.28], "rot": [15, 135, 0], "scale": [1.18, 0.06, 0.15], "token": "metal_chrome"},
        # Visible core compressor discs + glowing red combustion chamber + hot exhaust cone
        {"shape": "cylinder", "pos": [0, 0.35, 1.28], "rot": [90, 0, 0], "scale": [0.92, 0.92, 1.45], "token": "metal_hull"},
        {"shape": "cylinder", "pos": [0, 0.35, 1.28], "rot": [90, 0, 0], "scale": [0.76, 0.76, 0.68], "token": "emissive_red", "anim": "pulse"},
        {"shape": "cylinder", "pos": [-0.36, 0.35, 1.28], "rot": [90, 0, 0], "scale": [0.44, 0.54, 0.62], "token": "emissive_warm"},
        {"shape": "cone", "pos": [0, 1.45, 1.28], "rot": [90, 0, 0], "scale": [0.88, 0.88, 0.92], "token": "metal_dark"},
        {"shape": "sphere", "pos": [0, 1.88, 1.28], "scale": [0.36, 0.56, 0.36], "token": "emissive_warm", "anim": "bob"},
        # Swept Under-Wing Pylon + Aircraft Wing Airfoil + Wingtip + Rounded Airliner Nose & Cockpit Context
        {"shape": "cube", "pos": [0, 0.18, 2.22], "rot": [-14, 0, 0], "scale": [0.28, 1.25, 0.68], "token": "metal_hull", "bevel": 0.03},
        {"shape": "cube", "pos": [0.85, 0.35, 2.58], "rot": [0, -4, -12], "scale": [4.20, 1.65, 0.24], "token": "aircraft_white", "bevel": 0.05},
        {"shape": "cube", "pos": [0.85, -0.42, 2.56], "rot": [0, -4, -12], "scale": [4.18, 0.22, 0.18], "token": "metal_chrome", "bevel": 0.02},
        {"shape": "cube", "pos": [-1.22, 0.72, 2.68], "rot": [0, -18, -12], "scale": [0.10, 1.20, 0.44], "token": "livery_red", "bevel": 0.01},
        {"shape": "cylinder", "pos": [2.85, 0.95, 2.85], "rot": [90, 0, 0], "scale": [2.25, 2.25, 3.60], "token": "aircraft_white"},
        {"shape": "sphere", "pos": [2.85, -0.85, 2.85], "scale": [2.25, 2.35, 2.25], "token": "aircraft_white"},
        {"shape": "cube", "pos": [2.85, -1.62, 3.16], "scale": [1.35, 0.55, 0.30], "token": "metal_dark", "bevel": 0.04},
        {"shape": "cube", "pos": [1.74, 0.95, 2.85], "scale": [0.14, 3.55, 0.18], "token": "livery_navy"},
    ],
    "SUBMARINE": [
        # Main hydro-hull + nose sonar cap + tapered stern + conning tower + hydroplanes + dual periscopes + ballast cutaway + propeller
        {"shape": "cylinder", "pos": [0, 0, 1.05], "rot": [0, 90, 0], "scale": [1.15, 1.15, 3.6], "token": "livery_navy"},
        {"shape": "sphere", "pos": [-1.80, 0, 1.05], "scale": [1.15, 1.15, 1.15], "token": "livery_navy"},
        {"shape": "sphere", "pos": [-2.32, 0, 1.05], "scale": [0.46, 0.54, 0.54], "token": "metal_dark"},
        {"shape": "cone", "pos": [2.42, 0, 1.05], "rot": [0, 90, 0], "scale": [1.14, 1.14, 1.35], "token": "metal_dark"},
        {"shape": "cube", "pos": [-0.35, 0, 1.85], "scale": [1.10, 0.42, 0.78], "token": "metal_dark", "bevel": 0.04},
        {"shape": "cube", "pos": [-0.35, 0, 1.85], "scale": [0.36, 1.08, 0.10], "token": "metal_hull"},
        {"shape": "cylinder", "pos": [-0.48, 0, 2.45], "scale": [0.08, 0.08, 0.62], "token": "metal_chrome"},
        {"shape": "cylinder", "pos": [-0.24, 0, 2.34], "scale": [0.06, 0.06, 0.44], "token": "metal_chrome"},
        {"shape": "cube", "pos": [-0.35, 0, 1.92], "scale": [0.74, 0.52, 0.10], "token": "livery_gold"},
        {"shape": "cube", "pos": [2.75, 0, 1.05], "scale": [0.46, 0.08, 1.25], "token": "livery_red"},
        {"shape": "cube", "pos": [2.75, 0, 1.05], "scale": [0.46, 1.25, 0.08], "token": "livery_red"},
        # Visible Ballast Water Tank Cutaway Chamber + Compressed Air Cylinders
        {"shape": "cylinder", "pos": [0.15, -0.44, 0.95], "rot": [0, 90, 0], "scale": [0.58, 0.36, 1.75], "token": "water_blue", "anim": "pulse"},
        {"shape": "cylinder", "pos": [-0.95, -0.44, 1.15], "rot": [0, 90, 0], "scale": [0.22, 0.22, 0.72], "token": "livery_gold"},
        {"shape": "cone", "pos": [3.16, 0, 1.05], "rot": [0, -90, 0], "scale": [0.30, 0.30, 0.32], "token": "livery_gold", "anim": "spin"},
    ],
    "VOLCANO": [
        # Stratified rocky mountain slope + compact outer apron (r<=3.5m so ground crew stays clear) + glowing crater + magma chamber cutaway
        {"shape": "cylinder", "pos": [0, 0, 0.11], "scale": [3.55, 3.55, 0.22], "token": "anchor_warm_brown_6"},
        {"shape": "cone", "pos": [0, 0, 0.95], "scale": [2.75, 2.75, 1.75], "token": "anchor_dark_2"},
        {"shape": "cylinder", "pos": [0, 0, 1.56], "scale": [0.82, 0.82, 0.26], "token": "anchor_dark_3"},
        {"shape": "cylinder", "pos": [0, 0, 1.66], "scale": [0.58, 0.58, 0.10], "token": "emissive_red", "anim": "pulse"},
        # Vertical magma chamber + fiery orange-red lava channel
        {"shape": "sphere", "pos": [0, -0.34, 0.44], "scale": [1.05, 0.78, 0.65], "token": "emissive_red", "anim": "pulse"},
        {"shape": "cylinder", "pos": [0, -0.22, 1.05], "scale": [0.30, 0.30, 1.25], "token": "livery_red"},
        {"shape": "cylinder", "pos": [0.10, -0.62, 1.02], "rot": [26, 0, 0], "scale": [0.20, 0.14, 1.00], "token": "emissive_red"},
        {"shape": "sphere", "pos": [0, 0, 2.25], "scale": [0.62, 0.62, 0.48], "token": "soap_foam", "anim": "bob"},
        {"shape": "sphere", "pos": [0.20, 0.15, 2.68], "scale": [0.82, 0.82, 0.60], "token": "soap_foam"},
    ],
    "ROCKET_BOOSTER": [
        # Launch pad concrete apron + flame trench + red gantry tower + multi-stage orbital rocket + twin SRB boosters + exhaust plume
        {"shape": "cube", "pos": [0, 0.2, 0.12], "scale": [3.80, 3.60, 0.24], "token": "iss_floor_slate", "bevel": 0.02},
        {"shape": "cube", "pos": [-1.25, 0.45, 1.85], "scale": [0.46, 0.46, 3.40], "token": "livery_red", "bevel": 0.02},
        {"shape": "cube", "pos": [-0.68, 0.30, 2.55], "scale": [0.90, 0.20, 0.16], "token": "metal_hull", "bevel": 0.01},
        {"shape": "cylinder", "pos": [0, 0, 1.85], "scale": [0.76, 0.76, 2.45], "token": "aircraft_white"},
        {"shape": "cylinder", "pos": [0, 0, 2.35], "scale": [0.80, 0.80, 0.22], "token": "metal_dark"},
        {"shape": "cylinder", "pos": [0, 0, 1.55], "scale": [0.80, 0.80, 0.20], "token": "livery_navy"},
        {"shape": "cone", "pos": [0, 0, 3.40], "scale": [0.76, 0.76, 0.78], "token": "livery_red"},
        {"shape": "cone", "pos": [0, 0, 0.52], "rot": [180, 0, 0], "scale": [0.48, 0.48, 0.46], "token": "metal_dark"},
        {"shape": "sphere", "pos": [0, 0, 0.28], "scale": [0.34, 0.34, 0.44], "token": "emissive_red", "anim": "pulse"},
        # Twin side SRB boosters + nose cones + exhausts
        {"shape": "cylinder", "pos": [-0.66, 0, 1.42], "scale": [0.36, 0.36, 1.55], "token": "aircraft_white"},
        {"shape": "cylinder", "pos": [0.66, 0, 1.42], "scale": [0.36, 0.36, 1.55], "token": "aircraft_white"},
        {"shape": "cone", "pos": [-0.66, 0, 2.34], "scale": [0.36, 0.36, 0.40], "token": "livery_gold"},
        {"shape": "cone", "pos": [0.66, 0, 2.34], "scale": [0.36, 0.36, 0.40], "token": "livery_gold"},
        {"shape": "cone", "pos": [-0.66, 0, 0.54], "rot": [180, 0, 0], "scale": [0.24, 0.24, 0.30], "token": "metal_dark"},
        {"shape": "cone", "pos": [0.66, 0, 0.54], "rot": [180, 0, 0], "scale": [0.24, 0.24, 0.30], "token": "metal_dark"},
        {"shape": "cube", "pos": [0.46, 0, 2.42], "scale": [0.24, 0.06, 0.24], "token": "metal_chrome"},
        {"shape": "cube", "pos": [-0.46, 0, 2.42], "scale": [0.24, 0.06, 0.24], "token": "metal_chrome"},
    ],
    "REACTOR_CORE": [
        # Concrete PWR base slab + Reactor pressure vessel cutaway + Cherenkov fuel rods + control rods + hot-leg steam pipe + Cooling Tower w/ steam!
        {"shape": "cube", "pos": [0, 0.15, 0.10], "scale": [4.2, 2.6, 0.20], "token": "iss_floor_slate", "bevel": 0.02},
        {"shape": "cylinder", "pos": [-0.85, 0.1, 1.02], "scale": [1.35, 1.35, 1.62], "token": "metal_hull"},
        {"shape": "cylinder", "pos": [-0.85, -0.28, 1.02], "scale": [0.82, 0.65, 1.35], "token": "metal_dark"},
        {"shape": "cylinder", "pos": [-1.08, -0.48, 1.02], "scale": [0.14, 0.14, 1.15], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "cylinder", "pos": [-0.85, -0.52, 1.02], "scale": [0.14, 0.14, 1.15], "token": "emissive_cyan"},
        {"shape": "cylinder", "pos": [-0.62, -0.48, 1.02], "scale": [0.14, 0.14, 1.15], "token": "emissive_cyan"},
        {"shape": "cylinder", "pos": [-0.85, 0.1, 1.88], "scale": [1.45, 1.45, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [-1.05, 0.0, 2.25], "scale": [0.10, 0.10, 0.68], "token": "livery_red"},
        {"shape": "cylinder", "pos": [-0.85, 0.0, 2.30], "scale": [0.10, 0.10, 0.76], "token": "metal_chrome"},
        {"shape": "cylinder", "pos": [-0.65, 0.0, 2.25], "scale": [0.10, 0.10, 0.68], "token": "livery_red"},
        # Hot-leg steam pipe connecting Reactor Vessel -> Steam Generator / Cooling Tower
        {"shape": "cylinder", "pos": [0.15, 0.1, 1.35], "rot": [0, 90, 0], "scale": [0.22, 0.22, 1.35], "token": "livery_red"},
        {"shape": "cylinder", "pos": [0.15, 0.1, 0.68], "rot": [0, 90, 0], "scale": [0.18, 0.18, 1.35], "token": "water_blue"},
        # Iconic Cooling Tower on right side with billowing clean water vapor
        {"shape": "cone", "pos": [1.22, 0.25, 1.25], "scale": [1.28, 1.28, 2.25], "token": "iss_wall_cream"},
        {"shape": "cylinder", "pos": [1.22, 0.25, 2.22], "scale": [0.76, 0.76, 0.35], "token": "metal_dark"},
        {"shape": "sphere", "pos": [1.22, 0.25, 2.65], "scale": [0.58, 0.58, 0.45], "token": "soap_foam", "anim": "bob"},
        {"shape": "sphere", "pos": [1.38, 0.28, 3.05], "scale": [0.78, 0.78, 0.56], "token": "soap_foam"},
    ],
    "BATTERY_CELL": [
        # Cutaway EV Lithium-Ion Pack: Outer dark casing + Anode (gold) + Separator (cyan) + Cathode (red) + + / - Terminals!
        {"shape": "cube", "pos": [0, 0, 0.12], "scale": [2.5, 1.65, 0.24], "token": "iss_floor_slate", "bevel": 0.02},
        {"shape": "cube", "pos": [0, 0.22, 0.96], "scale": [2.15, 0.92, 1.48], "token": "livery_navy", "bevel": 0.04},
        {"shape": "cube", "pos": [-0.55, -0.18, 0.96], "scale": [0.58, 0.62, 1.18], "token": "livery_gold", "bevel": 0.02},
        {"shape": "cube", "pos": [0.0, -0.22, 0.96], "scale": [0.18, 0.66, 1.24], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "cube", "pos": [0.55, -0.18, 0.96], "scale": [0.58, 0.62, 1.18], "token": "livery_red", "bevel": 0.02},
        {"shape": "cylinder", "pos": [-0.62, 0.15, 1.82], "scale": [0.24, 0.24, 0.28], "token": "livery_red"},
        {"shape": "cylinder", "pos": [0.62, 0.15, 1.82], "scale": [0.24, 0.24, 0.28], "token": "metal_chrome"},
        {"shape": "cube", "pos": [0.0, 0.15, 1.80], "scale": [1.15, 0.14, 0.08], "token": "emissive_warm"},
    ],
    "EMALS_TRACK": [
        # Electromagnetic Catapult Cutaway: steel trough + copper-gold stator coils + MVDC busbar + glowing cyan linear rail + red shuttle
        {"shape": "cube", "pos": [0, 0.1, 0.18], "scale": [2.2, 4.6, 0.36], "token": "deck_grey", "bevel": 0.02},
        {"shape": "cube", "pos": [-0.58, 0.1, 0.56], "scale": [0.28, 4.3, 0.42], "token": "livery_navy"},
        {"shape": "cube", "pos": [0.58, 0.1, 0.56], "scale": [0.28, 4.3, 0.42], "token": "livery_navy"},
        {"shape": "cube", "pos": [0, 0.1, 0.48], "scale": [0.75, 4.2, 0.18], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "cylinder", "pos": [-0.36, -1.1, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [-0.36, 0.0, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [-0.36, 1.1, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [0.36, -1.1, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [0.36, 0.0, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [0.36, 1.1, 0.54], "rot": [0, 90, 0], "scale": [0.26, 0.26, 0.22], "token": "livery_gold"},
        {"shape": "cylinder", "pos": [-0.86, 0.1, 0.45], "rot": [90, 0, 0], "scale": [0.18, 0.18, 4.1], "token": "water_blue"},
        {"shape": "cube", "pos": [0, -0.55, 0.80], "scale": [0.46, 0.72, 0.34], "token": "livery_red", "anim": "bob", "bevel": 0.02},
    ],
    "ICE_CRYSTAL": [
        # Hexagonal ice crystal lattice + icy core + floating water/frost facets on clean slate base
        {"shape": "cylinder", "pos": [0, 0, 0.14], "scale": [2.2, 2.2, 0.24], "token": "iss_floor_slate"},
        {"shape": "cone", "pos": [0, 0, 1.35], "scale": [0.95, 0.95, 1.85], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "cone", "pos": [0, 0, 0.75], "rot": [180, 0, 0], "scale": [0.75, 0.75, 0.85], "token": "water_blue"},
        {"shape": "cube", "pos": [-0.72, -0.25, 1.05], "rot": [22, 35, 18], "scale": [0.48, 0.48, 1.15], "token": "water_blue", "bevel": 0.03},
        {"shape": "cube", "pos": [0.72, -0.25, 1.05], "rot": [-22, -35, -18], "scale": [0.48, 0.48, 1.15], "token": "water_blue", "bevel": 0.03},
        {"shape": "cube", "pos": [0, 0.72, 1.12], "rot": [28, 0, 45], "scale": [0.46, 0.46, 1.05], "token": "emissive_cyan", "bevel": 0.03},
        {"shape": "sphere", "pos": [-1.15, 0.25, 1.75], "scale": [0.22, 0.22, 0.22], "token": "soap_foam", "anim": "bob"},
        {"shape": "sphere", "pos": [1.15, -0.15, 1.85], "scale": [0.20, 0.20, 0.20], "token": "soap_foam", "anim": "bob"},
    ],
    "SCIENCE_PRISM": [
        # Neutral scientific showcase pedestal + crystal/atom core (never a jet engine!)
        {"shape": "cylinder", "pos": [0, 0, 0.15], "scale": [1.85, 1.85, 0.28], "token": "iss_floor_slate"},
        {"shape": "cylinder", "pos": [0, 0, 0.42], "scale": [1.15, 1.15, 0.26], "token": "metal_hull"},
        {"shape": "sphere", "pos": [0, 0, 1.35], "scale": [0.68, 0.68, 0.68], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "torus", "pos": [0, 0, 1.35], "rot": [65, 20, 0], "scale": [1.25, 1.25, 0.45], "token": "livery_gold", "anim": "spin"},
        {"shape": "torus", "pos": [0, 0, 1.35], "rot": [-65, -20, 45], "scale": [1.25, 1.25, 0.45], "token": "water_blue"},
    ],
    "BLACK_HOLE": [
        # Event horizon void core + fiery photon ring + tilted glowing accretion disk + gravitational lensing arc + polar plasma jets + infalling stretched matter
        {"shape": "sphere", "pos": [0, 0, 1.45], "scale": [1.18, 1.18, 1.18], "token": "metal_dark"},
        {"shape": "torus", "pos": [0, 0, 1.45], "rot": [16, 10, 0], "scale": [1.52, 1.52, 0.24], "token": "emissive_warm", "anim": "pulse"},
        {"shape": "torus", "pos": [0, 0, 1.45], "rot": [16, 10, 0], "scale": [2.25, 2.25, 0.28], "token": "emissive_red", "anim": "spin"},
        {"shape": "torus", "pos": [0, 0, 1.45], "rot": [16, 10, 0], "scale": [2.95, 2.95, 0.18], "token": "livery_gold"},
        # Gravitational lensing halo arching behind/above event horizon
        {"shape": "torus", "pos": [0, 0.22, 1.45], "rot": [82, 8, 0], "scale": [1.52, 1.52, 0.18], "token": "emissive_warm"},
        # Relativistic polar astrophysical jets (top + bottom)
        {"shape": "cone", "pos": [0, 0, 2.55], "rot": [14, 0, 0], "scale": [0.34, 0.34, 1.65], "token": "emissive_cyan", "anim": "pulse"},
        {"shape": "cone", "pos": [0, 0, 0.38], "rot": [194, 0, 0], "scale": [0.30, 0.30, 1.25], "token": "emissive_cyan"},
        # Spaghettified infalling star/matter stream spiraling toward the event horizon
        {"shape": "sphere", "pos": [-1.55, -0.35, 1.32], "scale": [0.38, 0.20, 0.20], "token": "emissive_warm", "anim": "bob"},
        {"shape": "sphere", "pos": [-1.12, -0.25, 1.38], "scale": [0.28, 0.14, 0.14], "token": "livery_gold"},
        {"shape": "sphere", "pos": [1.45, 0.25, 1.58], "scale": [0.24, 0.24, 0.24], "token": "emissive_cyan", "anim": "bob"},
    ],
}


def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Build detailed domain 3D diorama prop from validated Style Bible archetypes."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_PROCEDURAL_PROP"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    pal = get_style_bible()["palette"]
    arch = str(kwargs.get("archetype", "")).upper()
    raw_parts = kwargs.get("parts")
    if isinstance(raw_parts, list) and len(raw_parts) >= 2:
        parts = raw_parts
    elif arch in ARCHETYPES:
        parts = ARCHETYPES[arch]
    else:
        parts = ARCHETYPES["SCIENCE_PRISM"]

    anim_parts = {}
    for idx, p in enumerate(parts[:24]):
        if not isinstance(p, dict):
            continue
        shape = str(p.get("shape", "cube")).lower()
        if shape not in ("cube", "cylinder", "sphere", "cone", "torus"):
            shape = "cube"
        pos_raw = (p.get("pos") or [0, 0, 0.5])[:3]
        pos = (float(pos_raw[0]), float(pos_raw[1]), max(0.05, float(pos_raw[2])))
        rot_deg = p.get("rot") or [0, 0, 0]
        rot_r = tuple(math.radians(float(v)) for v in rot_deg[:3])
        sc = tuple(max(0.04, float(v)) for v in (p.get("scale") or [0.5, 0.5, 0.5])[:3])
        tok = str(p.get("token", "metal_hull"))
        if tok not in pal:
            tok = "metal_hull"
        mat = token_mat(tok)
        bev = float(p.get("bevel", 0.025 if shape == "cube" else 0.0))

        if shape == "torus":
            bpy.ops.mesh.primitive_torus_add(major_radius=0.5 * sc[0], minor_radius=0.14 * sc[2], major_segments=36, minor_segments=14, location=pos, rotation=rot_r)
            obj = bpy.context.active_object
            obj.name = f"Proc_{idx}_{shape}"
            obj.parent = root
            obj.data.materials.append(mat)
            bpy.ops.object.shade_smooth()
        else:
            out_w = 0.006 if (not tok.startswith("emissive_") and tok != "soap_foam" and min(sc) >= 0.12) else 0.0
            obj = create_primitive(f"Proc_{idx}_{shape}", shape, size=1.0, location=pos, rotation=rot_r, scale=sc, parent=root, mat=mat, bevel=bev, outline=out_w)

        tag = p.get("anim")
        if tag in ("spin", "pulse", "bob") and tag not in anim_parts:
            anim_parts[tag] = obj

    return {"root": root, "anim_parts": anim_parts}
