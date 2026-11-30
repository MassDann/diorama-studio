"""Procedural low-poly diorama sets + props.

Every set draws into two layers: `bg` (behind characters) and `fg` (in front of characters,
used for desks/tables so people can stand "behind" them). Coordinates are STAGE coordinates:
x,y in 0..1 cover the visible frame at zoom 1; the canvas extends 0.15 beyond each edge.
"""
import math
import random
import numpy as np
from PIL import Image
from gfx import Layer, lerp, shade

INK = (52, 38, 32)

_BASE = dict(sky0=(150, 190, 222), sky1=(238, 230, 208), wall=(238, 224, 196), wall_sh=(200, 178, 150),
             roof=(196, 84, 62), road=(118, 118, 122), walk=(170, 164, 156), line=(240, 236, 226),
             sun=(255, 250, 230), sun_at=(0.70, 0.10), win=(96, 82, 78), lit=False,
             wood=(168, 118, 78), floor=(112, 76, 52), tree=(70, 110, 70), board=(96, 104, 64),
             tint=(255, 255, 255, 0), vig=0.18, horizon=0.40)

PALETTES = {
    "day": {},
    "dawn": dict(sky0=(206, 124, 120), sky1=(243, 190, 152), wall=(232, 205, 170), wall_sh=(196, 156, 126),
                 roof=(190, 68, 54), road=(122, 114, 114), walk=(160, 146, 138), sun=(250, 236, 216),
                 sun_at=(0.30, 0.10), tint=(255, 140, 110, 26), vig=0.30),
    "dusk": dict(sky0=(150, 96, 120), sky1=(238, 150, 110), wall=(226, 186, 150), wall_sh=(170, 128, 112),
                 roof=(170, 62, 54), road=(110, 100, 106), walk=(146, 126, 124), sun=(255, 214, 170),
                 sun_at=(0.74, 0.16), tint=(255, 120, 80, 34), vig=0.35),
    "night": dict(sky0=(8, 12, 28), sky1=(28, 40, 74), wall=(54, 66, 98), wall_sh=(32, 40, 66),
                  roof=(72, 42, 58), road=(30, 36, 56), walk=(44, 52, 76), line=(90, 100, 130),
                  sun=(214, 222, 240), sun_at=(0.14, 0.09), win=(250, 214, 130), lit=True, tree=(20, 34, 40),
                  wood=(70, 56, 56), floor=(40, 34, 40), tint=(10, 20, 60, 70), vig=0.75),
    "warm": dict(sky0=(176, 130, 96), sky1=(200, 150, 110), wood=(166, 112, 74), floor=(110, 74, 52),
                 tint=(255, 170, 80, 22), vig=0.42),
    "cool": dict(sky0=(120, 156, 170), sky1=(150, 178, 188), wood=(112, 150, 162), floor=(86, 112, 124),
                 board=(60, 108, 120), tint=(120, 200, 220, 14), vig=0.38),
    "forest": dict(sky0=(214, 196, 120), sky1=(236, 214, 150), wall=(230, 206, 150), tree=(78, 120, 78),
                   wood=(190, 160, 96), floor=(130, 150, 80), tint=(255, 220, 120, 26), vig=0.34),
    "olive": dict(sky0=(200, 170, 120), sky1=(214, 186, 140), wood=(196, 160, 112), floor=(150, 112, 80),
                  board=(104, 112, 62), tint=(255, 200, 120, 18), vig=0.34),
    "space": dict(sky0=(4, 6, 16), sky1=(12, 18, 38), wall=(42, 50, 72), wall_sh=(24, 30, 48),
                  roof=(32, 38, 54), road=(20, 26, 40), walk=(34, 42, 60), line=(70, 90, 120),
                  sun=(255, 255, 255), sun_at=(0.82, 0.12), win=(110, 210, 255), lit=True,
                  tree=(12, 22, 26), wood=(54, 64, 82), floor=(22, 28, 42),
                  tint=(10, 20, 50, 45), vig=0.65),
    "launch_sunrise": dict(sky0=(240, 112, 82), sky1=(255, 206, 132), wall=(224, 192, 162), wall_sh=(176, 144, 124),
                          roof=(184, 64, 44), road=(96, 88, 98), walk=(144, 134, 138), line=(245, 240, 230),
                          sun=(255, 246, 212), sun_at=(0.74, 0.22), win=(255, 232, 152), lit=True,
                          tree=(54, 74, 52), wood=(144, 98, 68), floor=(84, 64, 52),
                          tint=(255, 140, 72, 32), vig=0.32),
    "cabin_dim": dict(sky0=(10, 16, 28), sky1=(18, 28, 48), wall=(58, 68, 84), wall_sh=(38, 46, 58),
                      roof=(40, 48, 64), road=(24, 30, 44), walk=(36, 44, 60), line=(80, 100, 130),
                      sun=(210, 220, 240), sun_at=(0.50, 0.50), win=(120, 220, 255), lit=True,
                      wood=(68, 78, 94), floor=(32, 40, 50),
                      tint=(20, 50, 90, 60), vig=0.68),
    "orbit": dict(sky0=(2, 4, 10), sky1=(8, 14, 28), wall=(38, 46, 68), wall_sh=(20, 26, 42),
                  sun=(255, 255, 255), sun_at=(0.78, 0.14), lit=True,
                  tint=(0, 20, 50, 40), vig=0.55),
}


def get_palette(name):
    p = dict(_BASE)
    p.update(PALETTES.get(name, {}))
    return p


# ---------------------------------------------------------------------------
# perspective helper for the street set
class Persp:
    def __init__(self, layer, hy=0.40, k=0.55, cam=1.2):
        self.a, self.hy, self.k, self.cam = layer.H / layer.W, hy, k, cam

    def P(self, X, Y, z):
        return (0.5 + self.k * X / z * self.a, self.hy + self.k * (self.cam - Y) / z)

    def r(self, v, z):
        return self.k * v / z   # world length -> stage-height units


# ---------------------------------------------------------------------------
# props (anchor = bottom-centre; unit = w stage-widths)
def prop_tank(L, pal, x, y, w, **kw):
    o = L.local(x, y, w)
    for s in (-1, 1):
        o.rect(s * 0.5 - 0.1, -0.34, s * 0.5 + 0.1, 0.0, fill=(48, 52, 42), outline=INK, w=0.012, r=0.05)
    o.rect(-0.42, -0.34, 0.42, -0.06, fill=(98, 110, 72), outline=INK, w=0.014, r=0.04)
    o.poly([(-0.34, -0.34), (-0.26, -0.5), (0.26, -0.5), (0.34, -0.34)], fill=(88, 100, 64), outline=INK, w=0.012)
    o.ellipse(0, -0.56, 0.24, 0.12, fill=(80, 92, 58), outline=INK, w=0.014)
    o.ellipse(0, -0.56, 0.06, 0.05, fill=(30, 30, 28))
    o.rect(-0.3, -0.2, 0.3, -0.16, fill=(70, 80, 52))


def prop_flag(L, pal, x, y, w, **kw):
    """w = pole height. Indonesian red-white flag by default, or customizable colors."""
    o = L.local(x, y, w)
    o.rect(-0.012, -1.0, 0.012, 0.0, fill=(90, 84, 80), outline=INK, w=0.004)
    o.ellipse(0, -1.01, 0.02, 0.02, fill=(230, 190, 70))
    segs = 8
    raw_cols = kw.get("colors", [(206, 32, 40), (248, 246, 240)])
    cols = [tuple(c) if isinstance(c, (list, tuple)) else c for c in raw_cols]
    if len(cols) < 2:
        cols = [cols[0], (248, 246, 240)]
    for half, col in enumerate(cols[:2]):
        top = []
        bot = []
        for i in range(segs + 1):
            fx = 0.014 + 0.62 * i / segs
            wave = math.sin(i * 0.9 + 0.4) * 0.025 * (i / segs)
            y0 = -0.98 + half * 0.16 + wave
            top.append((fx, y0))
            bot.append((fx, y0 + 0.16))
        o.poly(top + bot[::-1], fill=col)
    o.line([(0.014, -0.98), (0.634, -0.98 + math.sin(7.6) * 0.025)], INK, 0.006)


def prop_siren(L, pal, x, y, w, pole=1.0, **kw):
    """w = horn span unit; pole = pole height in units of w. Red bow-tie horns on a pole."""
    o = L.local(x, y, w)
    top = -pole
    o.rect(-0.02, top, 0.02, 0.0, fill=(40, 36, 40))
    for s in (-1, 1):
        o.poly([(0, top + 0.07), (0, top + 0.22), (s * 0.5, top + 0.34), (s * 0.5, top - 0.06)],
               fill=(200, 44, 44), outline=INK, w=0.01)
        o.ellipse(s * 0.5, top + 0.14, 0.045, 0.2, fill=(150, 28, 32), outline=INK, w=0.01)
    o.ellipse(0, top + 0.14, 0.07, 0.07, fill=(70, 70, 74))


def prop_radio(L, pal, x, y, w, glow=True, **kw):
    if glow:
        L.translucent_circle(x, y - w * L.ar * 0.35, w * L.ar * 1.0, (255, 214, 120, 38))
    o = L.local(x, y, w)
    o.rect(-0.5, -0.62, 0.5, 0.0, fill=(150, 90, 52), outline=(76, 44, 28), w=0.024, r=0.06)
    o.rect(-0.44, -0.56, 0.44, -0.06, fill=(124, 72, 42), outline=(76, 44, 28), w=0.01, r=0.03)
    o.rect(-0.40, -0.5, 0.04, -0.12, fill=(40, 28, 24), r=0.02)
    for i in range(6):
        yy = -0.46 + i * 0.058
        o.line([(-0.37, yy), (0.01, yy)], (96, 70, 52), 0.012)
    o.rect(0.12, -0.5, 0.4, -0.3, fill=(244, 206, 112), outline=(76, 44, 28), w=0.01, r=0.02)
    o.line([(0.2, -0.48), (0.2, -0.32)], (150, 60, 40), 0.008)
    for cx in (0.19, 0.33):
        o.ellipse(cx, -0.2, 0.045, 0.045, fill=(238, 224, 190), outline=(76, 44, 28), w=0.008)


def prop_tripod(L, pal, x, y, w, **kw):
    o = L.local(x, y, w)
    for dx in (-0.32, 0.0, 0.32):
        o.line([(0, -0.88), (dx, 0.0)], (36, 32, 34), 0.03)
    o.rect(-0.2, -1.16, 0.2, -0.84, fill=(46, 44, 50), outline=INK, w=0.01, r=0.03)
    o.ellipse(0.2, -1.0, 0.06, 0.1, fill=(26, 26, 30), outline=INK, w=0.008)


def prop_globe(L, pal, x, y, w, **kw):
    """Round emblem with meridians; (x, y) = centre, w = diameter in stage-widths."""
    L.circle(x, y, w / 2 * L.ar, None, outline=(214, 232, 232), w=0.006)
    o = L.local(x, y, w / 2)
    o.ellipse(0, 0, 0.45, 1.0, outline=(214, 232, 232), w=0.03)
    o.line([(-1, 0), (1, 0)], (214, 232, 232), 0.03)
    o.line([(0, -1), (0, 1)], (214, 232, 232), 0.03)


def prop_map_table(L, pal, x, y, w, **kw):
    o = L.local(x, y, w)
    o.poly([(-0.5, -0.06), (0.5, -0.06), (0.56, 0.12), (-0.56, 0.12)], fill=(246, 238, 214), outline=(120, 90, 60), w=0.01)
    o.line([(-0.3, 0.0), (0.1, 0.03)], (160, 92, 48), 0.014)
    o.line([(-0.1, 0.07), (0.34, 0.01)], (160, 92, 48), 0.014)


def prop_airplane(L, pal, x, y, w, jet=False, flip=False, **kw):
    """Airplane: classic propeller or modern jet with two-tone shading."""
    o = L.local(x, y, w)
    sx = -1 if flip else 1
    if jet:
        # Jet airliner / transport
        # Fuselage top (bright) and bottom (shaded)
        o.poly([(sx * -0.55, -0.16), (sx * 0.45, -0.16), (sx * 0.58, -0.10), (sx * 0.45, -0.05), (sx * -0.55, -0.05)],
               fill=(238, 242, 248), outline=INK, w=0.008)
        o.poly([(sx * -0.55, -0.05), (sx * 0.45, -0.05), (sx * 0.58, -0.10), (sx * 0.48, 0.0), (sx * -0.55, 0.0)],
               fill=(180, 190, 204), outline=INK, w=0.008)
        # Cockpit windshield
        o.poly([(sx * 0.38, -0.15), (sx * 0.48, -0.13), (sx * 0.44, -0.08), (sx * 0.36, -0.09)], fill=(40, 60, 90))
        # Swept wing
        o.poly([(sx * -0.05, -0.08), (sx * -0.22, 0.18), (sx * -0.08, 0.20), (sx * 0.14, -0.06)],
               fill=(210, 218, 228), outline=INK, w=0.008)
        # Tail fin
        o.poly([(sx * -0.42, -0.16), (sx * -0.58, -0.38), (sx * -0.48, -0.38), (sx * -0.32, -0.16)],
               fill=(210, 50, 50), outline=INK, w=0.008)
        # Engine nacelle
        o.rect(sx * -0.12 - 0.06, 0.05, sx * -0.12 + 0.06, 0.13, fill=(160, 170, 180), outline=INK, w=0.006, r=0.03)
    else:
        # Classic propeller plane
        # Fuselage
        o.poly([(sx * -0.50, -0.18), (sx * 0.38, -0.18), (sx * 0.48, -0.11), (sx * 0.38, -0.04), (sx * -0.50, -0.04)],
               fill=(228, 214, 178), outline=INK, w=0.008)
        o.poly([(sx * -0.50, -0.04), (sx * 0.38, -0.04), (sx * 0.48, -0.11), (sx * 0.42, 0.03), (sx * -0.50, 0.03)],
               fill=(178, 162, 128), outline=INK, w=0.008)
        # Open cockpit & windscreen
        o.poly([(sx * 0.02, -0.18), (sx * 0.10, -0.25), (sx * 0.16, -0.18)], fill=(160, 220, 240), outline=INK, w=0.006)
        # Wings
        o.rect(sx * 0.02 - 0.12, -0.08, sx * 0.02 + 0.12, 0.14, fill=(196, 178, 142), outline=INK, w=0.008, r=0.02)
        # Tail
        o.poly([(sx * -0.40, -0.18), (sx * -0.52, -0.34), (sx * -0.44, -0.34), (sx * -0.34, -0.18)],
               fill=(180, 50, 50), outline=INK, w=0.008)
        # Propeller hub & blurred spinning blades
        o.ellipse(sx * 0.48, -0.11, 0.025, 0.03, fill=(50, 45, 40))
        o.ellipse(sx * 0.48, -0.11, 0.015, 0.22, fill=(240, 240, 250), outline=(120, 120, 130), w=0.004)


def prop_rocket(L, pal, x, y, w, flame=True, flame_flicker=1.0, **kw):
    """Multi-stage Saturn V style rocket with fins, stages, and dynamic exhaust flame."""
    o = L.local(x, y, w)
    # Stage 1 (base): white with black telemetry bands
    o.rect(-0.16, -0.65, 0.16, 0.0, fill=(245, 245, 250), outline=INK, w=0.008)
    o.rect(-0.16, -0.60, 0.16, -0.50, fill=(40, 42, 48))
    # Aerodynamic base fins (4 fins)
    for s in (-1, 1):
        o.poly([(s * 0.16, -0.28), (s * 0.32, 0.02), (s * 0.16, 0.0)], fill=(230, 230, 235), outline=INK, w=0.008)
    # Engine bells (nozzles)
    for s in (-0.09, 0.0, 0.09):
        o.poly([(s - 0.04, 0.0), (s + 0.04, 0.0), (s + 0.06, 0.08), (s - 0.06, 0.08)], fill=(70, 72, 78), outline=INK, w=0.006)
    # Stage 2: white body with interstage ring
    o.rect(-0.15, -1.25, 0.15, -0.65, fill=(240, 242, 246), outline=INK, w=0.008)
    o.rect(-0.15, -1.20, 0.15, -1.14, fill=(40, 42, 48))
    # Stage 3 + Instrument Unit
    o.rect(-0.14, -1.68, 0.14, -1.25, fill=(245, 245, 250), outline=INK, w=0.008)
    # Lunar Module Adapter (tapered cone)
    o.poly([(-0.14, -1.68), (0.14, -1.68), (0.09, -1.95), (-0.09, -1.95)], fill=(235, 238, 242), outline=INK, w=0.008)
    # Command & Service Module (CSM)
    o.rect(-0.09, -2.15, 0.09, -1.95, fill=(215, 220, 230), outline=INK, w=0.007)
    o.poly([(-0.09, -2.15), (0.09, -2.15), (0.0, -2.32)], fill=(200, 205, 215), outline=INK, w=0.007)
    # Launch Escape Tower (LET) lattice needle
    o.line([(0, -2.32), (0, -2.62)], (180, 40, 40), 0.016)
    o.line([(-0.04, -2.48), (0.04, -2.48)], (180, 40, 40), 0.01)
    # Dynamic exhaust flame
    if flame:
        fh = 0.55 * flame_flicker
        # Outer orange glowing bloom
        o.poly([(0, 0.08), (-0.18, 0.08 + fh * 0.6), (0, 0.08 + fh), (0.18, 0.08 + fh * 0.6)], fill=(255, 120, 30))
        # Inner white-hot plasma core
        o.poly([(0, 0.08), (-0.09, 0.08 + fh * 0.4), (0, 0.08 + fh * 0.7), (0.09, 0.08 + fh * 0.4)], fill=(255, 250, 200))


def prop_capsule(L, pal, x, y, w, **kw):
    """Apollo Command and Service Module (CSM) in space."""
    o = L.local(x, y, w)
    # Service Module cylindrical body with two-tone shading
    o.rect(-0.45, -0.45, 0.45, 0.0, fill=(230, 234, 242), outline=INK, w=0.01, r=0.02)
    o.rect(-0.45, -0.22, 0.45, 0.0, fill=(185, 192, 205))
    # Radiator / panel seams
    for xx in (-0.25, 0.0, 0.25):
        o.line([(xx, -0.45), (xx, 0.0)], (150, 160, 175), 0.008)
    # SPS main engine bell
    o.poly([(-0.16, 0.0), (0.16, 0.0), (0.24, 0.25), (-0.24, 0.25)], fill=(65, 68, 75), outline=INK, w=0.01)
    # RCS thruster quads
    for s in (-1, 1):
        o.rect(s * 0.45 - 0.04, -0.30, s * 0.45 + 0.04, -0.22, fill=(80, 84, 90))
    # Command Module cone
    o.poly([(-0.45, -0.45), (0.45, -0.45), (0.12, -0.88), (-0.12, -0.88)], fill=(210, 215, 225), outline=INK, w=0.01)
    o.poly([(-0.45, -0.45), (0.45, -0.45), (0.12, -0.88), (0.0, -0.88), (-0.15, -0.45)], fill=(168, 174, 186))
    # Docking probe tip
    o.rect(-0.03, -0.98, 0.03, -0.88, fill=(120, 125, 135), outline=INK, w=0.008)
    # Small circular cabin window
    o.ellipse(-0.08, -0.62, 0.05, 0.05, fill=(40, 75, 110), outline=INK, w=0.008)


def prop_lunar_module(L, pal, x, y, w, **kw):
    """Apollo Lunar Module (Eagle) with golden descent stage and detailed ascent stage."""
    o = L.local(x, y, w)
    # Descent Stage: octagonal foil body (gold/bronze)
    o.poly([(-0.35, -0.22), (-0.20, -0.38), (0.20, -0.38), (0.35, -0.22),
            (0.35, -0.06), (0.20, 0.0), (-0.20, 0.0), (-0.35, -0.06)],
           fill=(216, 170, 48), outline=(130, 95, 25), w=0.01)
    # Gold foil facet panels with shading
    o.poly([(0.0, -0.38), (0.20, -0.38), (0.35, -0.22), (0.35, -0.06), (0.20, 0.0), (0.0, 0.0)], fill=(185, 140, 32))
    # Descent engine nozzle bell
    o.poly([(-0.10, 0.0), (0.10, 0.0), (0.14, 0.12), (-0.14, 0.12)], fill=(55, 58, 64), outline=INK, w=0.008)
    # 4 Landing Gear Legs with footpads
    for s in (-1, 1):
        # Primary strut angled out
        o.line([(s * 0.28, -0.12), (s * 0.58, 0.18)], (190, 195, 205), 0.016)
        # Secondary support struts
        o.line([(s * 0.12, -0.02), (s * 0.58, 0.18)], (150, 155, 165), 0.01)
        # Dish footpad
        o.ellipse(s * 0.58, 0.18, 0.07, 0.025, fill=(210, 168, 50), outline=INK, w=0.006)
    # Egress ladder on front left leg
    for ld in (0.02, 0.07, 0.12):
        o.line([(-0.46, ld), (-0.38, ld)], (220, 220, 225), 0.008)
    # Ascent Stage: faceted cabin
    o.poly([(-0.28, -0.40), (-0.22, -0.66), (0.22, -0.66), (0.28, -0.40)], fill=(195, 200, 210), outline=INK, w=0.01)
    o.poly([(0.0, -0.66), (0.22, -0.66), (0.28, -0.40), (0.0, -0.40)], fill=(160, 166, 178))
    # Triangular forward windows
    for s in (-1, 1):
        o.poly([(s * 0.06, -0.56), (s * 0.16, -0.56), (s * 0.12, -0.46)], fill=(20, 40, 70), outline=INK, w=0.006)
    # Rendezvous radar antenna on top
    o.line([(0, -0.66), (0, -0.80)], (100, 105, 115), 0.01)
    o.arc(0, -0.80, 0.08, 0.05, 180, 360, (210, 215, 225), 0.012)


def prop_satellite(L, pal, x, y, w, **kw):
    """Satellite with solar panel wings and dish antenna."""
    o = L.local(x, y, w)
    # Main cube bus (gold / foil)
    o.rect(-0.16, -0.22, 0.16, 0.0, fill=(215, 172, 52), outline=(130, 98, 28), w=0.01, r=0.02)
    o.rect(0.0, -0.22, 0.16, 0.0, fill=(180, 140, 35))
    # Solar array boom struts
    for s in (-1, 1):
        o.line([(s * 0.16, -0.11), (s * 0.28, -0.11)], (140, 145, 155), 0.012)
        # Solar panel wing
        px0, px1 = (s * 0.28, s * 0.78) if s > 0 else (s * 0.78, s * 0.28)
        o.rect(px0, -0.26, px1, 0.04, fill=(26, 68, 140), outline=(220, 225, 235), w=0.008)
        # Solar cell grid lines
        for gx in np.linspace(px0, px1, 4)[1:-1]:
            o.line([(gx, -0.26), (gx, 0.04)], (180, 200, 230), 0.006)
        o.line([(px0, -0.11), (px1, -0.11)], (180, 200, 230), 0.006)
    # Dish antenna on top
    o.line([(0, -0.22), (0, -0.34)], (130, 135, 145), 0.01)
    o.arc(0, -0.34, 0.12, 0.06, 180, 360, (230, 235, 245), 0.012)


def prop_planet(L, pal, x, y, w, kind="earth", **kw):
    """Celestial sphere (Earth/Mars) with two-tone shading and soft atmosphere."""
    o = L.local(x, y, w)
    r = 0.5
    if kind == "mars":
        base_col, dark_col = (195, 82, 52), (120, 45, 30)
    else:
        # Earth: deep blue oceans
        base_col, dark_col = (32, 90, 175), (14, 38, 80)
    # Outer atmospheric rim glow
    L.translucent_circle(x, y - w * L.ar * 0.5, w * L.ar * 0.54, (120, 200, 255, 45))
    # Planet disk
    o.ellipse(0, -r, r, r, fill=base_col)
    if kind != "mars":
        # Green / tan continents
        o.poly([(-0.25, -0.65), (-0.05, -0.72), (0.15, -0.62), (0.05, -0.45), (-0.18, -0.48)], fill=(68, 140, 72))
        o.poly([(-0.35, -0.38), (-0.15, -0.32), (-0.08, -0.18), (-0.28, -0.20)], fill=(76, 155, 80))
        # White polar cap and cloud swirls
        o.chord(0, -r, r * 0.95, r * 0.95, 220, 320, fill=(245, 250, 255))
        o.arc(0, -0.48, 0.35, 0.15, 190, 330, (255, 255, 255), 0.024)
        o.arc(-0.1, -0.30, 0.30, 0.12, 190, 330, (255, 255, 255), 0.020)
    # Spherical terminator shadow (crescent shade)
    o.chord(0, -r, r, r, 0, 180, fill=dark_col)
    o.ellipse(0, -r, r * 0.35, r, fill=dark_col)


def prop_moon(L, pal, x, y, w, **kw):
    """Moon disk with grey regolith, maria patches, craters and two-tone shading."""
    o = L.local(x, y, w)
    r = 0.5
    # Base lunar regolith
    o.ellipse(0, -r, r, r, fill=(215, 218, 224))
    # Dark lunar maria (basalt plains)
    o.ellipse(-0.12, -0.60, 0.16, 0.14, fill=(160, 165, 174))
    o.ellipse(0.14, -0.52, 0.18, 0.15, fill=(155, 160, 170))
    o.ellipse(-0.05, -0.34, 0.22, 0.16, fill=(150, 156, 166))
    # Impact craters with subtle rim highlights
    for cx, cy, cr in [(-0.22, -0.42, 0.04), (0.22, -0.32, 0.05), (0.02, -0.72, 0.03)]:
        o.ellipse(cx, cy, cr, cr, fill=(140, 144, 152), outline=(240, 242, 248), w=0.006)
    # Two-tone spherical shadow
    o.chord(0, -r, r, r, 0, 180, fill=(30, 32, 38))
    o.ellipse(0, -r, r * 0.32, r, fill=(30, 32, 38))


def prop_space_station(L, pal, x, y, w, **kw):
    """Orbital space station with solar wings and modules."""
    o = L.local(x, y, w)
    # Central truss backbone
    o.rect(-0.65, -0.16, 0.65, -0.12, fill=(170, 175, 185), outline=INK, w=0.006)
    # Living and lab modules
    for mx in (-0.14, 0.14):
        o.rect(mx - 0.08, -0.28, mx + 0.08, 0.0, fill=(230, 235, 245), outline=INK, w=0.008, r=0.02)
    # Solar array wings on outer truss
    for s in (-1, 1):
        for sy in (-0.36, 0.08):
            o.rect(s * 0.38, sy, s * 0.62, sy + 0.16, fill=(28, 72, 150), outline=(210, 220, 235), w=0.006)


def prop_windsock(L, pal, x, y, w, **kw):
    """Airport orange-and-white striped windsock on tall pole."""
    o = L.local(x, y, w)
    # Metal mast
    o.rect(-0.015, -1.0, 0.015, 0.0, fill=(120, 125, 130), outline=INK, w=0.004)
    # Swivel ring
    o.ellipse(0, -1.0, 0.04, 0.04, fill=(80, 85, 90))
    # Tapered conical striped windsock extending rightwards
    stripes = [(240, 100, 30), (250, 250, 250), (240, 100, 30), (250, 250, 250), (240, 100, 30)]
    n = len(stripes)
    for i, col in enumerate(stripes):
        x0, x1 = 0.03 + 0.52 * i / n, 0.03 + 0.52 * (i + 1) / n
        h0, h1 = 0.14 * (1.0 - 0.5 * (i / n)), 0.14 * (1.0 - 0.5 * ((i + 1) / n))
        y_top0, y_top1 = -1.0 - h0 / 2, -1.0 - h1 / 2
        y_bot0, y_bot1 = -1.0 + h0 / 2, -1.0 + h1 / 2
        o.poly([(x0, y_top0), (x1, y_top1), (x1, y_bot1), (x0, y_bot0)], fill=col, outline=INK, w=0.004)


def prop_console(L, pal, x, y, w, **kw):
    """Mission control workstation console with CRT monitor and telemetry indicators."""
    o = L.local(x, y, w)
    # Console housing desk
    o.rect(-0.45, -0.55, 0.45, 0.0, fill=(75, 82, 92), outline=INK, w=0.01, r=0.03)
    o.rect(-0.45, -0.20, 0.45, 0.0, fill=(58, 64, 72))
    # CRT monitor bezel
    o.rect(-0.35, -0.50, 0.35, -0.22, fill=(35, 38, 44), outline=(100, 106, 118), w=0.008, r=0.02)
    # Glowing phosphor screen (green telemetry)
    o.rect(-0.30, -0.47, 0.30, -0.25, fill=(18, 52, 32), outline=(40, 120, 60), w=0.006)
    # Telemetry vector lines & text bars
    o.line([(-0.25, -0.42), (-0.12, -0.42), (-0.05, -0.32), (0.12, -0.32), (0.24, -0.38)], (80, 220, 110), 0.008)
    o.rect(-0.25, -0.29, -0.05, -0.27, fill=(80, 220, 110))
    o.rect(0.02, -0.29, 0.22, -0.27, fill=(80, 220, 110))
    # Bank of indicator lights
    for i, col in enumerate([(220, 50, 50), (240, 200, 40), (50, 210, 80), (50, 180, 220)]):
        o.ellipse(-0.30 + i * 0.12, -0.14, 0.03, 0.03, fill=col)
    # Keyboard panel
    o.rect(0.12, -0.16, 0.40, -0.04, fill=(45, 48, 54), outline=INK, w=0.006)


def prop_radar_dish(L, pal, x, y, w, **kw):
    """Ground tracking station parabolic radar dish on pedestal."""
    o = L.local(x, y, w)
    # Pedestal mount base
    o.poly([(-0.22, 0.0), (0.22, 0.0), (0.12, -0.32), (-0.12, -0.32)], fill=(110, 115, 125), outline=INK, w=0.01)
    o.rect(-0.06, -0.46, 0.06, -0.32, fill=(140, 145, 155), outline=INK, w=0.008)
    # Parabolic dish reflector tilted up
    o.poly([(-0.48, -0.78), (0.48, -0.78), (0.28, -0.42), (-0.28, -0.42)], fill=(225, 230, 240), outline=INK, w=0.01)
    o.poly([(0.0, -0.78), (0.48, -0.78), (0.28, -0.42), (0.0, -0.42)], fill=(185, 190, 202))
    # Feed horn tripod support
    o.line([(-0.32, -0.72), (0.0, -0.92)], (80, 84, 92), 0.008)
    o.line([(0.32, -0.72), (0.0, -0.92)], (80, 84, 92), 0.008)
    o.ellipse(0.0, -0.92, 0.04, 0.04, fill=(60, 65, 72))


PROPS = {
    "tank": ("bg", prop_tank), "flag": ("fg", prop_flag), "siren": ("fg", prop_siren),
    "radio": ("fg", prop_radio), "tripod": ("bg", prop_tripod), "globe": ("bg", prop_globe),
    "map": ("fg", prop_map_table),
    "airplane": ("bg", prop_airplane), "rocket": ("bg", prop_rocket), "capsule": ("bg", prop_capsule),
    "lunar_module": ("bg", prop_lunar_module), "satellite": ("bg", prop_satellite),
    "planet": ("bg", prop_planet), "moon": ("bg", prop_moon), "space_station": ("bg", prop_space_station),
    "windsock": ("fg", prop_windsock), "console": ("fg", prop_console), "radar_dish": ("bg", prop_radar_dish),
}


# ---------------------------------------------------------------------------
# sets
def set_street(bg, fg, pal, opt):
    hy = opt.get("horizon", pal["horizon"])
    p = Persp(bg, hy=hy)
    rng = random.Random(opt.get("seed", 3))
    bg.vgrad(-0.15, hy + 0.03, pal["sky0"], pal["sky1"])
    sx, sy = pal["sun_at"]
    bg.circle(sx, sy, 0.055, pal["sun"])
    if pal["lit"]:
        bg.translucent_circle(sx, sy, 0.09, (214, 222, 240, 40))
    bg.rect(-0.15, hy, 1.15, 1.15, pal["walk"])
    # road + curbs
    bg.poly([p.P(-0.7, 0, 0.45), p.P(-0.7, 0, 60), p.P(0.7, 0, 60), p.P(0.7, 0, 0.45)], pal["road"])
    for s in (-1, 1):
        bg.line([p.P(s * 0.7, 0, 0.45), p.P(s * 0.7, 0, 60)], shade(pal["walk"], 0.78), 0.006)
    # far skyline band + trees
    far = lerp(pal["wall"], pal["sky1"], 0.62)
    bg.rect(0.30, hy - 0.025, 0.70, hy + 0.004, far)
    for i in range(9):
        cx = 0.30 + i * 0.05
        bg.circle(cx, hy - 0.012, 0.022, lerp(pal["tree"], pal["sky1"], 0.4))
    # buildings, far -> near
    zed = [0.8, 1.4, 2.2, 3.3, 4.7, 6.5, 8.7, 11.0, 13.4]
    XF = 1.25
    for side in (-1, 1):
        heights = [rng.choice([1.8, 2.1, 2.4, 2.0]) for _ in zed[:-1]]
        for i in reversed(range(len(zed) - 1)):
            z0, z1, h = zed[i], zed[i + 1], heights[i]
            fog = min(0.55, max(0.0, (z0 - 3.0) / 22.0))
            wall = lerp(pal["wall"] if side < 0 else pal["wall_sh"], pal["sky1"], fog)
            Xf = side * XF
            bg.poly([p.P(Xf, 0, z0), p.P(Xf, 0, z1), p.P(Xf, h, z1), p.P(Xf, h, z0)], wall)
            bg.poly([p.P(Xf, 0, z0), p.P(Xf, 0, z1), p.P(Xf, 0.22, z1), p.P(Xf, 0.22, z0)], shade(wall, 0.85))
            for c in range(3):
                za = z0 + (z1 - z0) * (c + 0.22) / 3
                zb = z0 + (z1 - z0) * (c + 0.78) / 3
                for r_ in range(2):
                    v0 = 0.30 + r_ * 0.38
                    v1 = v0 + 0.26
                    col = pal["win"]
                    if pal["lit"] and rng.random() < 0.35:
                        col = (250, 214, 130)
                    col = lerp(col, pal["sky1"], fog)
                    bg.poly([p.P(Xf, h * v0, za), p.P(Xf, h * v0, zb), p.P(Xf, h * v1, zb), p.P(Xf, h * v1, za)], col)
            roof = lerp(pal["roof"], pal["sky1"], fog)
            bg.poly([p.P(Xf, h, z0), p.P(Xf, h, z1), p.P(Xf * 1.4, h + 0.4, z1), p.P(Xf * 1.4, h + 0.4, z0)], roof)
            bg.line([p.P(Xf, h, z0), p.P(Xf, h, z1)], shade(roof, 0.7), 0.004)
    # landmark (Tugu-like monument) at the end of the street
    if opt.get("landmark", "tugu") == "tugu":
        z = 14.5
        col = lerp((246, 240, 228), pal["sky1"], 0.25)
        bg.poly([p.P(-0.45, 0, z), p.P(0.45, 0, z), p.P(0.45, 0.45, z), p.P(-0.45, 0.45, z)], shade(col, 0.9))
        bg.poly([p.P(-0.22, 0.45, z), p.P(0.22, 0.45, z), p.P(0.1, 3.5, z), p.P(-0.1, 3.5, z)], col)
        bg.poly([p.P(0.0, 0.45, z), p.P(0.22, 0.45, z), p.P(0.1, 3.5, z), p.P(0.0, 3.5, z)], shade(col, 0.88))
        cx, cy = p.P(0, 3.72, z)
        bg.circle(cx, cy, p.r(0.17, z), (226, 182, 70), outline=INK, w=0.002)
    # dashed centre line
    z = 0.62
    while z < 30:
        zz = z + 0.5
        bg.poly([p.P(-0.035, 0, z), p.P(0.035, 0, z), p.P(0.035, 0, zz), p.P(-0.035, 0, zz)], pal["line"])
        z += 1.1
    return dict(persp=p, horizon=hy)


def set_hall(bg, fg, pal, opt):
    wall, floor = pal["wood"], pal["floor"]
    bg.vgrad(-0.15, 0.50, shade(wall, 1.08), wall)
    bg.rect(-0.15, 0.50, 1.15, 1.15, floor)
    bg.rect(-0.15, 0.48, 1.15, 0.51, shade(wall, 0.72))
    bg.rect(-0.12, 0.08, 0.64, 0.30, pal["board"], outline=shade(pal["board"], 0.7), w=0.006)
    prop_globe(bg, pal, 0.30, 0.19, 0.20)
    bg.rect(-0.2, 0.10, 0.06, 0.38, (214, 228, 232))
    bg.rect(0.94, 0.10, 1.2, 0.38, (214, 228, 232))
    rows = opt.get("rows", HALL_ROWS)
    for i, (y, _h) in enumerate(rows):
        bg.rect(-0.15, y - 0.03, 1.15, y + 0.5, shade(floor, 1.0 - 0.07 * (len(rows) - i)))
    for i, (y, _h) in enumerate(rows):
        dh = 0.035 + 0.012 * i
        fg.rect(-0.2, y, 1.2, y + dh, (150, 98, 62))
        fg.rect(-0.2, y, 1.2, y + dh * 0.3, (186, 130, 84))
        fg.rect(-0.2, y + dh, 1.2, y + dh + 0.025, shade(floor, 0.62))
    return dict(rows=rows)


HALL_ROWS = [(0.50, 0.12), (0.645, 0.16), (0.82, 0.20)]   # (desk top y, person height)


def set_room(bg, fg, pal, opt):
    wall = pal["wood"]
    bg.vgrad(-0.15, 0.72, shade(wall, 1.06), shade(wall, 0.90))
    for i in range(-2, 14):
        bg.line([(i * 0.09, -0.15), (i * 0.09, 0.72)], shade(wall, 0.80), 0.004)
    bg.rect(-0.15, 0.72, 1.15, 1.15, pal["floor"])
    for yy in (0.79, 0.88, 0.99):
        bg.line([(-0.15, yy), (1.15, yy)], shade(pal["floor"], 0.78), 0.004)
    bg.rect(-0.15, 0.70, 1.15, 0.73, shade(wall, 0.66))
    if opt.get("window", True):
        bg.rect(0.05, 0.12, 0.31, 0.46, (92, 60, 40))
        bg.rect(0.07, 0.14, 0.29, 0.44, lerp(pal["sky1"], (230, 240, 250), 0.6))
        bg.line([(0.18, 0.14), (0.18, 0.44)], (92, 60, 40), 0.008)
        bg.line([(0.07, 0.29), (0.29, 0.29)], (92, 60, 40), 0.008)
    if opt.get("lamp", True):
        lx = opt.get("lamp_x", 0.58)
        bg.line([(lx, -0.15), (lx, 0.10)], (40, 30, 26), 0.004)
        bg.poly([(lx - 0.05, 0.10), (lx + 0.05, 0.10), (lx + 0.09, 0.17), (lx - 0.09, 0.17)], (222, 156, 62), outline=INK, w=0.004)
        bg.translucent_poly([(lx - 0.08, 0.17), (lx + 0.08, 0.17), (lx + 0.42, 0.78), (lx - 0.42, 0.78)], (255, 214, 120, 34))
    tx = opt.get("table_x", 0.62)
    if opt.get("table", True):
        fg.rect(tx - 0.30, 0.70, tx + 0.30, 0.73, (196, 140, 92), outline=INK, w=0.004)
        for s in (-1, 1):
            fg.rect(tx + s * 0.27 - 0.012, 0.73, tx + s * 0.27 + 0.012, 0.88, (110, 72, 46))
        if opt.get("radio", True):
            prop_radio(fg, pal, tx, 0.70, 0.24)
    return {}


def set_meeting(bg, fg, pal, opt):
    backdrop = opt.get("backdrop", "wall")
    if backdrop == "forest":
        bg.vgrad(-0.15, 0.58, pal["sky0"], pal["sky1"])
        bg.rect(-0.15, 0.50, 1.15, 1.15, pal["floor"])
        rng = random.Random(opt.get("seed", 5))
        xs = sorted(rng.uniform(-0.1, 1.1) for _ in range(9))
        for i, x in enumerate(xs):
            base = rng.uniform(0.46, 0.58)
            hgt = rng.uniform(0.22, 0.36)
            col = shade(pal["tree"], rng.uniform(0.8, 1.1))
            bg.rect(x - 0.012, base - 0.03, x + 0.012, base, (92, 66, 44))
            for t in range(3):
                top = base - hgt + t * hgt * 0.22
                w = 0.07 + 0.03 * t
                bg.poly([(x, top), (x - w, top + hgt * 0.42), (x + w, top + hgt * 0.42)], col)
    else:
        bg.vgrad(-0.15, 0.62, shade(pal["wood"], 1.05), shade(pal["wood"], 0.92))
        bg.rect(-0.15, 0.55, 1.15, 1.15, pal["floor"])
        bg.rect(0.08, 0.05, 0.92, 0.29, pal["board"])
        bg.rect(0.08, 0.27, 0.92, 0.29, shade(pal["board"], 0.8))
    fg.poly([(0.0, 0.64), (1.0, 0.64), (1.12, 0.73), (-0.12, 0.73)], (170, 112, 72), outline=INK, w=0.004)
    fg.rect(-0.12, 0.73, 1.12, 0.86, (128, 82, 52))
    fg.rect(-0.2, 0.86, 1.2, 0.90, shade(pal["floor"], 0.7))
    prop_map_table(fg, pal, 0.5, 0.675, 0.62)
    return {"table_top": 0.66}


def set_closeup(bg, fg, pal, opt):
    wall = pal["wood"]
    bg.vgrad(-0.15, 1.15, shade(wall, 1.0), shade(wall, 0.82))
    for i in range(-2, 14):
        bg.line([(i * 0.09, -0.15), (i * 0.09, 1.15)], shade(wall, 0.78), 0.004)
    kind = opt.get("object", "radio")
    if kind == "radio":
        prop_radio(bg, pal, 0.5, 0.86, 0.92)
    return {}


def set_sky(bg, fg, pal, opt):
    """Sky diorama with sun, multi-layered parallax low-poly clouds, and distant mountains."""
    bg.vgrad(-0.15, 1.15, pal["sky0"], pal["sky1"])
    sx, sy = pal["sun_at"]
    bg.circle(sx, sy, 0.058, pal["sun"])
    if pal.get("lit"):
        bg.translucent_circle(sx, sy, 0.10, (255, 240, 200, 45))
    # Distant mountain ridge (low-poly jagged peaks)
    far_mt = lerp((90, 105, 120), pal["sky1"], 0.55)
    near_mt = lerp((70, 85, 95), pal["sky1"], 0.35)
    bg.poly([(-0.15, 0.95), (-0.05, 0.82), (0.12, 0.88), (0.28, 0.78), (0.44, 0.86),
             (0.60, 0.76), (0.78, 0.85), (0.95, 0.80), (1.15, 0.92), (1.15, 1.15), (-0.15, 1.15)], far_mt)
    bg.poly([(-0.15, 0.98), (0.08, 0.89), (0.22, 0.96), (0.38, 0.87), (0.54, 0.95),
             (0.72, 0.88), (0.88, 0.94), (1.15, 0.89), (1.15, 1.15), (-0.15, 1.15)], near_mt)
    # 3 layers of low-poly clouds
    rng = random.Random(opt.get("seed", 7))
    for layer_idx, (y_base, num_clouds, r_cloud, col) in enumerate([
        (0.24, 4, 0.045, (245, 248, 255, 160)),
        (0.46, 5, 0.065, (250, 252, 255, 200)),
        (0.68, 4, 0.085, (255, 255, 255, 235)),
    ]):
        for _ in range(num_clouds):
            cx = rng.uniform(-0.1, 1.1)
            cy = y_base + rng.uniform(-0.06, 0.06)
            for dx, dy, dr in [(-0.04, 0.01, 0.8), (0.0, -0.01, 1.0), (0.04, 0.01, 0.85)]:
                bg.translucent_circle(cx + dx, cy + dy, r_cloud * dr, col)
    return {}


def set_airfield(bg, fg, pal, opt):
    """Airfield with perspective runway, dashed centerline, hangar, tower, and windsock."""
    hy = opt.get("horizon", 0.40)
    p = Persp(bg, hy=hy)
    bg.vgrad(-0.15, hy + 0.02, pal["sky0"], pal["sky1"])
    sx, sy = pal["sun_at"]
    bg.circle(sx, sy, 0.055, pal["sun"])
    # Airfield terrain
    bg.rect(-0.15, hy, 1.15, 1.15, (132, 142, 116))
    # Perspective asphalt runway
    bg.poly([p.P(-0.65, 0, 0.45), p.P(-0.65, 0, 50), p.P(0.65, 0, 50), p.P(0.65, 0, 0.45)], (68, 72, 78))
    for s in (-1, 1):
        bg.line([p.P(s * 0.65, 0, 0.45), p.P(s * 0.65, 0, 50)], (145, 148, 138), 0.006)
    # Threshold piano keys
    for i in range(-5, 6):
        x0, x1 = i * 0.09, i * 0.09 + 0.05
        bg.poly([p.P(x0, 0, 0.55), p.P(x1, 0, 0.55), p.P(x1, 0, 0.95), p.P(x0, 0, 0.95)], (245, 245, 250))
    # Dashed runway center line
    z = 1.2
    while z < 35:
        zz = z + 0.9
        bg.poly([p.P(-0.03, 0, z), p.P(0.03, 0, z), p.P(0.03, 0, zz), p.P(-0.03, 0, zz)], (245, 245, 250))
        z += 1.8
    # Distant hangar on left
    z_h = 16.0
    h_col = lerp((175, 180, 190), pal["sky1"], 0.45)
    bg.poly([p.P(-2.8, 0, z_h), p.P(-1.4, 0, z_h), p.P(-1.4, 1.2, z_h), p.P(-2.8, 1.2, z_h)], h_col)
    bg.poly([p.P(-2.8, 1.2, z_h), p.P(-1.4, 1.2, z_h), p.P(-2.1, 1.8, z_h)], shade(h_col, 0.88))
    # Distant control tower on right
    z_t = 18.0
    t_col = lerp((210, 215, 225), pal["sky1"], 0.45)
    bg.poly([p.P(1.8, 0, z_t), p.P(2.2, 0, z_t), p.P(2.2, 2.8, z_t), p.P(1.8, 2.8, z_t)], t_col)
    bg.poly([p.P(1.65, 2.8, z_t), p.P(2.35, 2.8, z_t), p.P(2.25, 3.4, z_t), p.P(1.75, 3.4, z_t)], (110, 175, 215))
    # Windsock
    prop_windsock(fg, pal, 0.86, 0.82, 0.18)
    return dict(persp=p, horizon=hy)


def set_cockpit(bg, fg, pal, opt):
    """Cockpit view: front windshields looking at sky/clouds, dashboard with dials, dual pilot seats."""
    # Outer view
    bg.vgrad(-0.15, 0.70, pal["sky0"], pal["sky1"])
    sx, sy = pal.get("sun_at", (0.5, 0.2))
    bg.circle(sx, sy, 0.065, pal["sun"])
    # Cloud puffs in background
    for cx, cy in [(0.22, 0.30), (0.78, 0.25), (0.45, 0.42)]:
        bg.translucent_circle(cx, cy, 0.09, (255, 255, 255, 120))
    # Cockpit ceiling & side pillars in fg
    fg.poly([(-0.15, -0.15), (1.15, -0.15), (1.15, 0.08), (-0.15, 0.08)], (38, 42, 50))
    fg.poly([(-0.15, 0.08), (0.06, 0.08), (0.02, 0.65), (-0.15, 0.65)], (45, 50, 60))
    fg.poly([(0.94, 0.08), (1.15, 0.08), (1.15, 0.65), (0.98, 0.65)], (45, 50, 60))
    # Center windshield divider strut
    fg.rect(0.48, 0.08, 0.52, 0.62, (34, 38, 46), outline=INK, w=0.004)
    # Glareshield / dashboard
    fg.poly([(-0.15, 0.60), (1.15, 0.60), (1.15, 0.82), (-0.15, 0.82)], (56, 62, 72), outline=INK, w=0.006)
    fg.rect(-0.15, 0.82, 1.15, 1.15, (40, 44, 52))
    # Left & right instrument dial clusters
    for base_x in (0.24, 0.76):
        fg.rect(base_x - 0.16, 0.64, base_x + 0.16, 0.80, (28, 32, 38), outline=(70, 76, 88), w=0.006, r=0.02)
        # Circular dials
        for dx, dy in [(-0.10, 0.69), (0.0, 0.69), (0.10, 0.69), (-0.05, 0.75), (0.05, 0.75)]:
            fg.circle(base_x + dx, dy, 0.018, (18, 20, 24), outline=(180, 185, 195), w=0.003)
            # Artificial horizon indicator (top blue, bottom brown)
            if dx == 0.0 and dy == 0.69:
                fg.circle(base_x + dx, dy, 0.016, (40, 120, 200))
    # Pilot seats
    for sx in (0.14, 0.86):
        fg.rect(sx - 0.10, 0.74, sx + 0.10, 0.96, (72, 54, 46), outline=INK, w=0.006, r=0.03)
        fg.rect(sx - 0.07, 0.65, sx + 0.07, 0.74, (60, 44, 38), outline=INK, w=0.006, r=0.02)
    return dict(dashboard_y=0.62)


def set_space(bg, fg, pal, opt):
    """Deep space diorama with deterministic starfield, nebula haze, and celestial bodies."""
    bg.vgrad(-0.15, 1.15, pal["sky0"], pal["sky1"])
    rng = random.Random(opt.get("seed", 42))
    # Starfield: 150 stars
    for _ in range(150):
        sx = rng.uniform(-0.1, 1.1)
        sy = rng.uniform(-0.1, 1.1)
        sr = rng.choice([0.0018, 0.0025, 0.0038])
        scol = rng.choice([(255, 255, 255), (220, 235, 255), (255, 245, 210), (200, 240, 255)])
        bg.circle(sx, sy, sr, scol)
    # Subtle nebula glow
    bg.translucent_circle(0.35, 0.40, 0.32, (120, 50, 180, 22))
    bg.translucent_circle(0.68, 0.65, 0.28, (30, 120, 190, 20))
    # Optional celestial body in backdrop
    body = opt.get("body", "earth")
    if body == "earth":
        prop_planet(bg, pal, opt.get("body_x", 0.72), opt.get("body_y", 0.38), opt.get("body_w", 0.38), kind="earth")
    elif body == "moon":
        prop_moon(bg, pal, opt.get("body_x", 0.72), opt.get("body_y", 0.38), opt.get("body_w", 0.32))
    # Orbital trajectory dotted line
    for t in np.linspace(0.1, 0.9, 14):
        arc_x = 0.05 + 0.90 * t
        arc_y = 0.78 - 0.28 * math.sin(t * math.pi)
        bg.circle(arc_x, arc_y, 0.0035, (160, 220, 255))
    return {}


def set_launchpad(bg, fg, pal, opt):
    """Rocket launchpad with perspective apron, red gantry umbilical tower, and launch smoke."""
    hy = opt.get("horizon", 0.50)
    bg.vgrad(-0.15, hy + 0.02, pal["sky0"], pal["sky1"])
    sx, sy = pal["sun_at"]
    bg.circle(sx, sy, 0.065, pal["sun"])
    # Launch pad concrete apron
    bg.rect(-0.15, hy, 1.15, 1.15, (115, 118, 124))
    for yy in (hy + 0.12, hy + 0.26, hy + 0.42):
        bg.line([(-0.15, yy), (1.15, yy)], (90, 92, 98), 0.004)
    # Launch mount platform
    bg.poly([(0.30, hy), (0.70, hy), (0.75, hy + 0.14), (0.25, hy + 0.14)], (85, 88, 95), outline=INK, w=0.008)
    # Red Gantry Umbilical Tower (LUT) on left
    tx0, tx1 = 0.26, 0.36
    bg.rect(tx0, -0.05, tx1, hy, fill=(195, 45, 40), outline=INK, w=0.008)
    # Truss cross-bracing
    y_step = 0.075
    cy = -0.05
    while cy < hy - 0.02:
        bg.line([(tx0, cy), (tx1, cy + y_step)], (140, 28, 25), 0.006)
        bg.line([(tx1, cy), (tx0, cy + y_step)], (140, 28, 25), 0.006)
        cy += y_step
    # Swing arms reaching toward center
    for sy in (0.08, 0.20, 0.32):
        bg.rect(tx1, sy, tx1 + 0.12, sy + 0.022, fill=(130, 135, 145), outline=INK, w=0.004)
    # Hammerhead crane on top
    bg.rect(tx0 - 0.04, -0.09, tx1 + 0.08, -0.05, fill=(210, 50, 45), outline=INK, w=0.006)
    # Launch steam / flame exhaust billows
    for cx, cy, cr in [(0.40, hy + 0.08, 0.08), (0.50, hy + 0.06, 0.10), (0.60, hy + 0.09, 0.085),
                       (0.32, hy + 0.12, 0.095), (0.68, hy + 0.11, 0.09)]:
        bg.translucent_circle(cx, cy, cr, (245, 248, 255, 210))
    return dict(horizon=hy)


def set_mission_control(bg, fg, pal, opt):
    """Mission control center with giant front trajectory projection and tiered console rows."""
    wall, floor = (24, 28, 38), (34, 38, 48)
    bg.vgrad(-0.15, 0.48, wall, shade(wall, 0.8))
    bg.rect(-0.15, 0.48, 1.15, 1.15, floor)
    # Giant front display screen (World map & telemetry)
    bg.rect(0.06, 0.04, 0.94, 0.38, (12, 22, 36), outline=(65, 72, 85), w=0.01, r=0.02)
    # World map continents representation
    bg.poly([(0.18, 0.15), (0.28, 0.12), (0.34, 0.20), (0.24, 0.25)], (24, 65, 55))
    bg.poly([(0.52, 0.12), (0.76, 0.10), (0.80, 0.22), (0.60, 0.24)], (24, 65, 55))
    # Orbital trajectory sinusoidal path
    pts = []
    for t in np.linspace(0.08, 0.92, 20):
        pts.append((t, 0.22 - 0.10 * math.sin((t - 0.1) * 2 * math.pi)))
    bg.line(pts, (80, 220, 140), 0.006)
    # Screen Telemetry readout header
    bg.rect(0.10, 0.06, 0.38, 0.09, (18, 45, 75))
    bg.rect(0.62, 0.06, 0.90, 0.09, (18, 45, 75))
    # Tiered rows of console desks (like hall pattern)
    rows = opt.get("rows", [(0.48, 0.12), (0.64, 0.16), (0.82, 0.20)])
    for i, (y, _h) in enumerate(rows):
        bg.rect(-0.15, y - 0.03, 1.15, y + 0.5, shade(floor, 1.0 - 0.06 * (len(rows) - i)))
    for i, (y, _h) in enumerate(rows):
        dh = 0.04 + 0.012 * i
        fg.rect(-0.2, y, 1.2, y + dh, (58, 64, 76), outline=INK, w=0.004)
        # CRT monitors along console desk
        for mx in np.linspace(0.05, 0.95, 5):
            fg.rect(mx - 0.055, y - 0.045, mx + 0.055, y + 0.005, (30, 34, 42), outline=(80, 88, 100), w=0.004, r=0.01)
            fg.rect(mx - 0.045, y - 0.04, mx + 0.045, y - 0.002, (16, 48, 30))
    return dict(rows=rows)


def set_cabin(bg, fg, pal, opt):
    """Spacecraft interior cabin with circular porthole window revealing Earth/Moon in deep space."""
    wall = (54, 60, 72)
    bg.vgrad(-0.15, 1.15, wall, shade(wall, 0.82))
    # Structural bulkhead ribs and rivets
    for xx in (-0.05, 0.25, 0.75, 1.05):
        bg.line([(xx, -0.15), (xx, 1.15)], (40, 45, 54), 0.008)
    for yy in (0.15, 0.72, 0.95):
        bg.line([(-0.15, yy), (1.15, yy)], (40, 45, 54), 0.006)
    # Big circular observation porthole in center
    px, py, pr = 0.50, 0.40, 0.24
    # View into space through window
    bg.circle(px, py, pr * bg.ar, (6, 10, 24))
    # Stars in window
    rng = random.Random(opt.get("seed", 99))
    for _ in range(25):
        bg.circle(px + rng.uniform(-0.16, 0.16), py + rng.uniform(-0.16, 0.16), 0.003, (255, 255, 255))
    # Celestial body in window view
    body = opt.get("body", "earth")
    if body == "moon":
        prop_moon(bg, pal, px + 0.04, py + 0.06, 0.28)
    else:
        prop_planet(bg, pal, px + 0.04, py + 0.06, 0.32, kind="earth")
    # Porthole bezel frame with bolts in fg
    fg.circle(px, py, pr * fg.ar, None, outline=(150, 156, 168), w=0.024)
    fg.circle(px, py, (pr + 0.02) * fg.ar, None, outline=INK, w=0.004)
    # Instrument panel switches and handrails along bottom
    fg.rect(-0.15, 0.76, 1.15, 1.15, (42, 48, 58), outline=INK, w=0.006)
    fg.line([(-0.10, 0.79), (1.10, 0.79)], (210, 180, 60), 0.012)
    return dict(window=(px, py, pr))


SETS = {
    "street": set_street, "hall": set_hall, "room": set_room, "meeting": set_meeting, "closeup": set_closeup,
    "sky": set_sky, "airfield": set_airfield, "cockpit": set_cockpit, "space": set_space,
    "launchpad": set_launchpad, "mission_control": set_mission_control, "cabin": set_cabin,
}


def make_overlay(pal, W, H):
    tint = Image.new("RGBA", (W, H), tuple(pal["tint"]))
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    a = np.clip((r - 0.30) / 0.70, 0, 1) ** 1.7 * pal["vig"] * 255
    v = np.zeros((H, W, 4), dtype=np.uint8)
    v[..., 3] = a.astype(np.uint8)
    return Image.alpha_composite(tint, Image.fromarray(v, "RGBA"))


def render_prop_sprite(pr, pal, W, H, Q=1.25, SS=2):
    """Render an individual prop into an isolated RGBA sprite with anchor offset."""
    t = pr["type"]
    if t not in PROPS:
      raise ValueError(f"unknown prop '{t}'")
    default_layer, fn = PROPS[t]
    w_rel = pr.get("w", 0.3)
    canv = Layer(W, H, Q, SS)
    kw = {k: v for k, v in pr.items() if k not in ("type", "x", "y", "w", "layer", "z", "X", "size", "anim")}
    fn(canv, pal, 0.5, 0.5, w_rel, **kw)
    img = canv.finish()
    bbox = img.getbbox()
    if bbox:
        p_x0, p_y0, p_x1, p_y1 = bbox
        pad = 4
        p_x0 = max(0, p_x0 - pad)
        p_y0 = max(0, p_y0 - pad)
        p_x1 = min(img.width, p_x1 + pad)
        p_y1 = min(img.height, p_y1 + pad)
        sp = img.crop((p_x0, p_y0, p_x1, p_y1))
        ax = int(round((0.5 + 0.15) * W * Q))
        ay = int(round((0.5 + 0.15) * H * Q))
        anc = (ax - p_x0, ay - p_y0)
        layer = pr.get("layer", default_layer)
        return sp, anc, layer
    return None, (0, 0), default_layer


def build_layers(sc, W, H, Q=1.25, SS=2):
    """Return (bg_rgb, fg_rgba_or_None, overlay_rgba, info) for one scene dict."""
    pal = get_palette(sc.get("palette", "day"))
    bg, fg = Layer(W, H, Q, SS), Layer(W, H, Q, SS)
    name = sc.get("set", "street")
    if name not in SETS:
        raise ValueError(f"unknown set '{name}'. choose from {sorted(SETS)}")
    opt = dict(sc.get("set_options", {}))
    info = SETS[name](bg, fg, pal, opt)
    info["set"], info["pal"] = name, pal
    anim_props = []
    for pr in sc.get("props", []):
        t = pr["type"]
        if t not in PROPS:
            raise ValueError(f"unknown prop '{t}'. choose from {sorted(PROPS)}")
        default_layer, fn = PROPS[t]
        if "anim" in pr:
            sp, anc, layer_name = render_prop_sprite(pr, pal, W, H, Q, SS)
            if sp is not None:
                anim_props.append(dict(pr=pr, sprite=sp, anchor=anc, layer=layer_name))
            continue
        layer = fg if pr.get("layer", default_layer) == "fg" else bg
        x, y, w = pr.get("x", 0.5), pr.get("y", 0.7), pr.get("w", 0.3)
        if "z" in pr and name == "street":
            p = info["persp"]
            x, y = p.P(pr.get("X", 0.0), 0, pr["z"])
            w = p.k * pr.get("size", 1.5) / pr["z"] * p.a
        fn(layer, pal, x, y, w, **{k: v for k, v in pr.items() if k not in ("type", "x", "y", "w", "layer", "z", "X", "size")})
    info["anim_props"] = anim_props
    bg_img = bg.finish().convert("RGB")
    fg_img = fg.finish()
    if fg_img.getbbox() is None:
        fg_img = None
    return bg_img, fg_img, make_overlay(pal, W, H), info
