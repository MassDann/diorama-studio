import json
import os
import importlib
from . import (
    SPACE_STATION,
    MISSION_CONTROL,
    EARTH,
    MOON,
    EARTH_MOON_SYSTEM,
    STARFIELD,
    CAPSULE,
    ISS_HYGIENE_BAY,
    EARTH_SHOWER,
    WATER_POUCH,
    HYGIENE_KIT,
    WATER_BLOB,
    ECLSS_WATER_RECYCLER,
    AIRCRAFT_TIRE,
    LANDING_GEAR,
    NITROGEN_CART,
    AIRLINER,
    RUNWAY,
    HANGAR_BAY,
    CARRIER_DECK,
    PROCEDURAL_PROP,
)

BUILDERS = {
    "SPACE_STATION": SPACE_STATION,
    "MISSION_CONTROL": MISSION_CONTROL,
    "EARTH": EARTH,
    "MOON": MOON,
    "EARTH_MOON_SYSTEM": EARTH_MOON_SYSTEM,
    "STARFIELD": STARFIELD,
    "CAPSULE": CAPSULE,
    "ISS_HYGIENE_BAY": ISS_HYGIENE_BAY,
    "EARTH_SHOWER": EARTH_SHOWER,
    "WATER_POUCH": WATER_POUCH,
    "HYGIENE_KIT": HYGIENE_KIT,
    "WATER_BLOB": WATER_BLOB,
    "ECLSS_WATER_RECYCLER": ECLSS_WATER_RECYCLER,
    "AIRCRAFT_TIRE": AIRCRAFT_TIRE,
    "LANDING_GEAR": LANDING_GEAR,
    "NITROGEN_CART": NITROGEN_CART,
    "AIRLINER": AIRLINER,
    "RUNWAY": RUNWAY,
    "HANGAR_BAY": HANGAR_BAY,
    "CARRIER_DECK": CARRIER_DECK,
    "PROCEDURAL_PROP": PROCEDURAL_PROP,
}

def _load_saved_procedural(key):
    candidates = [
        os.path.join(os.getcwd(), "assets", "registry.json"),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "assets", "registry.json")),
    ]
    for rp in candidates:
        if os.path.exists(rp):
            try:
                entry = json.load(open(rp, "r", encoding="utf-8")).get("assets", {}).get(key)
                if isinstance(entry, dict) and (entry.get("parts") or entry.get("archetype")):
                    return entry
            except Exception:
                pass
    return None

def build_asset(asset_id, name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    key = asset_id.upper()
    if key in BUILDERS:
        return BUILDERS[key].build(name=name, location=location, rotation=rotation, scale=scale, **kwargs)
    saved = _load_saved_procedural(key)
    if saved:
        merged = dict(kwargs)
        if "parts" not in merged and saved.get("parts"):
            merged["parts"] = saved["parts"]
        if "archetype" not in merged and saved.get("archetype"):
            merged["archetype"] = saved["archetype"]
        return PROCEDURAL_PROP.build(name=name or f"Asset_{key}", location=location, rotation=rotation, scale=scale, **merged)
    raise ValueError(f"Asset '{asset_id}' is not registered in models BUILDERS!")
