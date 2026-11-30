"""Procedural stick-figure characters: round head, heavy-lidded eyes, thin limbs.

A character is a small dict ("spec"). Roles are presets; any key can be overridden:
  role   preset name (see PRESETS)
  hat    none | peci | beret | cap | crown | helmet
  body   (r,g,b) torso colour          hatcolor (r,g,b) for cap/helmet
  skin   (r,g,b)                       mood: neutral | angry | worried | shout | smile
  arms   down | up | point | cross     glasses: bool   tie: (r,g,b)|None   sash: bool
  look   -1..1 pupil direction         flip: bool      cut: local-y to crop at (seated)
"""
import json
from PIL import Image, ImageDraw
from gfx import Local, shade

SS = 3
INK = (52, 38, 32)
SKINS = [(232, 176, 112), (226, 168, 104), (238, 188, 126), (216, 158, 98), (240, 196, 140)]

PRESETS = {
    "civilian": dict(body=(168, 122, 92), hat="none"),
    "soldier": dict(body=(100, 112, 84), hat="beret", sash=True),
    "guerilla": dict(body=(108, 118, 86), hat="beret", sash=True),
    "officer": dict(body=(146, 128, 86), hat="cap", hatcolor=(146, 128, 86)),
    "leader": dict(body=(34, 32, 38), hat="peci", tie=(160, 30, 30)),
    "leader_suit": dict(body=(52, 68, 112), hat="none", tie=(180, 40, 40)),
    "delegate": dict(body=(48, 72, 110), hat="none", tie=(140, 36, 40)),
    "sultan": dict(body=(30, 26, 34), hat="crown"),
    "dutch": dict(body=(104, 116, 100), hat="helmet", hatcolor=(86, 94, 88)),
    "observer": dict(body=(60, 86, 128), hat="none", glasses=True, tie=(200, 200, 210)),
    "pilot": dict(body=(76, 56, 44), hat="pilot_cap", hatcolor=(64, 46, 36), glasses=True),
    "astronaut": dict(body=(236, 238, 244), hat="bubble_helmet", hatcolor=(218, 224, 234)),
    "engineer": dict(body=(242, 244, 246), hat="headset", glasses=True, tie=(40, 44, 52)),
    "controller": dict(body=(222, 226, 232), hat="headset", tie=(180, 48, 48)),
}

DEFAULTS = dict(role="civilian", hat="none", body=(120, 120, 120), hatcolor=(90, 96, 90),
                skin=SKINS[0], mood="neutral", arms="down", glasses=False, tie=None,
                sash=False, look=0.0, flip=False, cut=None)


def build_spec(d):
    spec = dict(DEFAULTS)
    spec.update(PRESETS.get(d.get("role", "civilian"), {}))
    for k, v in d.items():
        if k in DEFAULTS or k == "role":
            spec[k] = tuple(v) if isinstance(v, list) else v
    return spec


def _draw(spec, h_px):
    u = h_px * SS
    Wi, Hi = int(0.84 * u), int(1.12 * u)
    img = Image.new("RGBA", (Wi, Hi), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    L = Local(d, Wi / 2, 1.10 * u, u)           # origin at the feet, y up is negative
    body, skin = spec["body"], spec["skin"]
    leg = (58, 44, 40)

    # legs + shoes
    for s in (-1, 1):
        L.line([(s * 0.045, -0.36), (s * 0.055, -0.03)], leg, 0.024)
        L.ellipse(s * 0.07, -0.012, 0.05, 0.022, fill=(36, 28, 26))
    # arms (thin ink lines) drawn before torso so sleeves tuck under it
    arms = spec["arms"]
    shoulder = -0.66
    ends = {"L": (-0.13, -0.40), "R": (0.13, -0.40)}
    if arms == "up":
        ends["R"] = (0.21, -0.90)
    elif arms == "point":
        ends["R"] = (0.31, -0.63)
    elif arms == "cross":
        ends = {"L": (0.04, -0.52), "R": (-0.04, -0.52)}
    L.line([(-0.09, shoulder), ends["L"]], INK, 0.022)
    L.line([(0.09, shoulder), ends["R"]], INK, 0.022)
    # torso
    L.rect(-0.10, -0.70, 0.10, -0.33, fill=body, outline=INK, w=0.012, r=0.035)
    if spec["sash"]:
        L.line([(-0.085, -0.68), (0.085, -0.38)], (236, 232, 220), 0.018)
        L.line([(0.085, -0.68), (-0.085, -0.38)], (236, 232, 220), 0.018)
    if spec["tie"]:
        L.poly([(-0.018, -0.69), (0.018, -0.69), (0.026, -0.52), (0, -0.47), (-0.026, -0.52)], fill=spec["tie"])
    # hands
    for k in ("L", "R"):
        L.ellipse(ends[k][0], ends[k][1], 0.018, 0.018, fill=skin, outline=INK, w=0.006)

    # head
    hy = -0.83
    L.ellipse(-0.15, hy + 0.01, 0.022, 0.03, fill=skin, outline=INK, w=0.008)
    L.ellipse(0.15, hy + 0.01, 0.022, 0.03, fill=skin, outline=INK, w=0.008)
    L.ellipse(0, hy, 0.15, 0.145, fill=skin, outline=INK, w=0.012)

    # hair when bareheaded
    if spec["hat"] == "none":
        L.pie(0, hy, 0.15, 0.145, 195, 345, (44, 30, 24))

    # eyes
    mood = spec["mood"]
    look = spec["look"] * 0.014
    for s in (-1, 1):
        ex = s * 0.058
        L.ellipse(ex, hy - 0.005, 0.043, 0.049, fill=(252, 250, 246), outline=INK, w=0.008)
        L.ellipse(ex + look, hy + 0.0, 0.019, 0.021, fill=(24, 20, 20))
        L.chord(ex, hy - 0.005, 0.043, 0.049, 180, 360, skin)           # heavy lid
        L.line([(ex - 0.046, hy - 0.005), (ex + 0.046, hy - 0.005)], INK, 0.013)
        out_y, in_y = {"angry": (-0.925, -0.885), "worried": (-0.885, -0.925),
                       "shout": (-0.93, -0.93), "smile": (-0.915, -0.915)}.get(mood, (-0.905, -0.9))
        L.line([(ex + s * 0.045, out_y), (ex - s * 0.03, in_y)], INK, 0.016)
    # mouth
    if mood == "shout":
        L.ellipse(0, hy + 0.095, 0.03, 0.036, fill=(110, 40, 40), outline=INK, w=0.008)
    elif mood == "worried":
        L.line([(-0.03, hy + 0.10), (-0.01, hy + 0.088), (0.01, hy + 0.10), (0.03, hy + 0.088)], INK, 0.011)
    elif mood == "smile":
        L.arc(0, hy + 0.055, 0.04, 0.04, 20, 160, INK, 0.011)
    else:
        L.line([(-0.028, hy + 0.095), (0.028, hy + 0.095)], INK, 0.011)

    if spec["glasses"]:
        for s in (-1, 1):
            L.ellipse(s * 0.058, hy - 0.005, 0.052, 0.054, outline=INK, w=0.01)
        L.line([(-0.006, hy - 0.005), (0.006, hy - 0.005)], INK, 0.01)

    # hats
    hat = spec["hat"]
    hc = spec["hatcolor"]
    if hat == "peci":
        L.poly([(-0.145, -0.93), (-0.14, -1.0), (-0.105, -1.065), (0.105, -1.065), (0.14, -1.0), (0.145, -0.93)],
               fill=(30, 26, 28), outline=INK, w=0.008)
    elif hat == "beret":
        L.ellipse(0.025, -1.035, 0.175, 0.062, fill=(176, 38, 42), outline=INK, w=0.008)
        L.ellipse(0.025, -1.098, 0.013, 0.013, fill=(150, 30, 34))
    elif hat == "cap":
        L.rect(-0.145, -1.03, 0.145, -0.93, fill=hc, outline=INK, w=0.008, r=0.02)
        L.ellipse(0.0, -0.935, 0.155, 0.026, fill=shade(hc, 0.7), outline=INK, w=0.006)
    elif hat == "crown":
        L.poly([(-0.11, -0.97), (-0.115, -1.075), (-0.055, -1.02), (0, -1.095), (0.055, -1.02), (0.115, -1.075),
                (0.11, -0.97)], fill=(232, 186, 52), outline=INK, w=0.008)
        L.ellipse(0, -1.0, 0.014, 0.014, fill=(190, 40, 50))
    elif hat == "helmet":
        L.chord(0, -0.965, 0.175, 0.125, 180, 360, hc)
        L.line([(-0.185, -0.965), (0.185, -0.965)], INK, 0.02)
    elif hat == "bubble_helmet":
        # White neck seal ring
        L.rect(-0.12, -0.73, 0.12, -0.69, fill=(210, 216, 226), outline=INK, w=0.008, r=0.02)
        # Transparent bubble helmet (face remains visible inside)
        L.ellipse(0, hy, 0.175, 0.17, outline=(225, 235, 248), w=0.014)
        # Glass reflection shine arc on upper-left
        L.arc(-0.04, hy - 0.04, 0.11, 0.095, 200, 290, (255, 255, 255), 0.012)
    elif hat == "pilot_cap":
        L.chord(0, hy - 0.02, 0.155, 0.13, 180, 360, hc)
        # Ear flaps
        L.rect(-0.16, hy - 0.02, -0.12, hy + 0.07, fill=hc, outline=INK, w=0.006, r=0.01)
        L.rect(0.12, hy - 0.02, 0.16, hy + 0.07, fill=hc, outline=INK, w=0.006, r=0.01)
        # Pilot goggles on forehead
        L.line([(-0.15, hy - 0.05), (0.15, hy - 0.05)], (40, 30, 24), 0.012)
        L.ellipse(-0.06, hy - 0.05, 0.044, 0.034, fill=(180, 215, 230), outline=(180, 140, 60), w=0.01)
        L.ellipse(0.06, hy - 0.05, 0.044, 0.034, fill=(180, 215, 230), outline=(180, 140, 60), w=0.01)
    elif hat == "headset":
        # Headband across top
        L.arc(0, hy - 0.04, 0.155, 0.15, 195, 345, (38, 42, 50), 0.014)
        # Ear pads
        L.rect(-0.175, hy - 0.04, -0.135, hy + 0.05, fill=(48, 52, 60), outline=INK, w=0.006, r=0.02)
        L.rect(0.135, hy - 0.04, 0.175, hy + 0.05, fill=(48, 52, 60), outline=INK, w=0.006, r=0.02)
        # Boom mic
        L.line([(0.14, hy + 0.02), (0.07, hy + 0.07), (0.02, hy + 0.08)], (30, 32, 38), 0.008)
        L.ellipse(0.015, hy + 0.08, 0.016, 0.014, fill=(20, 20, 24))

    if spec["cut"] is not None:
        img = img.crop((0, 0, Wi, int(1.10 * u + spec["cut"] * u)))
    if spec["flip"]:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return img.resize((max(1, img.width // SS), max(1, img.height // SS)), Image.LANCZOS)


_CACHE = {}


def get_sprite(spec, h_px):
    key = json.dumps(spec, sort_keys=True, default=str) + f"@{int(h_px)}"
    if key not in _CACHE:
        _CACHE[key] = _draw(spec, int(h_px))
    return _CACHE[key]
