import bpy
import math
from ..common import token_mat, create_primitive


def _build_carrier_jet(prefix, loc, yaw_deg, root, m_hull, m_navy, m_glass, m_dark, m_gold):
    """Stylized swept-wing twin-tail carrier fighter jet with ink outlines (Story Motion qSPLHlrF6DE style)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    jet = bpy.context.active_object
    jet.name = prefix
    jet.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    jet.parent = root

    zf = 0.66
    # Sleek chined fuselage + sharp nose cone + cockpit canopy + twin intakes + twin engines
    create_primitive(f"{prefix}_Body", "cylinder", size=1.0, location=(0, 0.0, zf), rotation=(1.5708, 0, 0), scale=(0.72, 0.46, 2.85), parent=jet, mat=m_hull, outline=0.015)
    create_primitive(f"{prefix}_Nose", "cone", size=1.0, location=(0, 2.02, zf - 0.02), rotation=(-1.5708, 0, 0), scale=(0.66, 0.44, 1.25), parent=jet, mat=m_hull, outline=0.015)
    create_primitive(f"{prefix}_Canopy", "sphere", size=1.0, location=(0, 1.05, zf + 0.24), scale=(0.36, 0.92, 0.30), parent=jet, mat=m_glass, outline=0.010)
    create_primitive(f"{prefix}_NozzleL", "cylinder", size=1.0, location=(-0.18, -1.52, zf), rotation=(1.5708, 0, 0), scale=(0.24, 0.24, 0.36), parent=jet, mat=m_dark, outline=0.010)
    create_primitive(f"{prefix}_NozzleR", "cylinder", size=1.0, location=(0.18, -1.52, zf), rotation=(1.5708, 0, 0), scale=(0.24, 0.24, 0.36), parent=jet, mat=m_dark, outline=0.010)

    # Swept delta wings + horizontal stabs + twin canted vertical tail fins
    for side, wx, yaw in [("L", -1.25, 0.44), ("R", 1.25, -0.44)]:
        create_primitive(f"{prefix}_Wing_{side}", "cube", size=1.0, location=(wx, -0.22, zf - 0.04), rotation=(0, 0, yaw), scale=(2.15, 0.92, 0.07), parent=jet, mat=m_hull, bevel=0.015, outline=0.012)
        create_primitive(f"{prefix}_TailStab_{side}", "cube", size=1.0, location=(wx * 0.56, -1.28, zf), rotation=(0, 0, yaw), scale=(0.95, 0.46, 0.055), parent=jet, mat=m_hull, outline=0.010)
        fx = -0.34 if side == "L" else 0.34
        create_primitive(f"{prefix}_VFin_{side}", "cube", size=1.0, location=(fx, -1.24, zf + 0.42), rotation=(0.32, -0.24 if side == "L" else 0.24, 0), scale=(0.06, 0.62, 0.72), parent=jet, mat=m_navy, outline=0.010)

    # Tricycle landing gear + bright yellow catapult shuttle chocks
    for gx, gy in [(0.0, 1.32), (-0.52, -0.35), (0.52, -0.35)]:
        create_primitive(f"{prefix}_Gear_{gx}", "cylinder", size=1.0, location=(gx, gy, 0.32), scale=(0.08, 0.08, 0.42), parent=jet, mat=m_dark)
        create_primitive(f"{prefix}_Wheel_{gx}", "cylinder", size=0.28, location=(gx, gy, 0.14), rotation=(0, 1.5708, 0), scale=(1.0, 1.0, 0.14), parent=jet, mat=m_dark, outline=0.008)
    create_primitive(f"{prefix}_Shuttle", "cube", size=1.0, location=(0, 1.48, 0.07), scale=(0.32, 0.42, 0.14), parent=jet, mat=m_gold, outline=0.008)
    return jet


def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Aircraft Carrier Flight Deck w/ EMALS Catapult + Island Tower + Jets (or MVDC Control Console mode)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_CARRIER_DECK"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_deck = token_mat("deck_grey")
    m_ocean = token_mat("ocean_water")
    m_hull = token_mat("metal_hull")
    m_slate = token_mat("iss_floor_slate")
    m_teal = token_mat("iss_rack_teal")
    m_dark = token_mat("metal_dark")
    m_navy = token_mat("livery_navy")
    m_glass = token_mat("glass_dark")
    m_gold = token_mat("livery_gold")
    m_yellow = token_mat("helmet_yellow")
    m_red = token_mat("livery_red")
    m_white = token_mat("aircraft_white")
    m_tan = token_mat("iss_panel_tan")
    m_cyan = token_mat("emissive_cyan")
    m_green = token_mat("emissive_green")
    m_warm = token_mat("emissive_warm")
    m_gauge = token_mat("teeth_white")

    mode = str(kwargs.get("mode", "deck")).lower()
    if mode == "console":
        # Stylized Story Motion MVDC Control Room w/ tiled deck, telemetry wall & tactile launch console (hq2.jpg)
        create_primitive("CD_ConFloor", "cube", size=1.0, location=(0, 0, -0.05), scale=(12.0, 12.0, 0.10), parent=root, mat=m_teal)
        for gi in range(-4, 5):
            create_primitive(f"CD_TileX_{gi}", "cube", size=1.0, location=(0, gi * 1.1, 0.004), scale=(11.0, 0.03, 0.01), parent=root, mat=m_dark)
            create_primitive(f"CD_TileY_{gi}", "cube", size=1.0, location=(gi * 1.1, 0, 0.004), scale=(0.03, 11.0, 0.01), parent=root, mat=m_dark)
        create_primitive("CD_BackWall", "cube", size=1.0, location=(0, 3.6, 2.2), scale=(12.0, 0.25, 4.6), parent=root, mat=m_teal)
        create_primitive("CD_SideWallL", "cube", size=1.0, location=(-4.2, 0.0, 2.2), scale=(0.25, 10.0, 4.6), parent=root, mat=m_teal)
        for ci, cx in enumerate([-2.2, 0.0, 2.1]):
            create_primitive(f"CD_Cab_{ci}", "cube", size=1.0, location=(cx, 3.35, 1.65), scale=(1.55, 0.35, 2.75), parent=root, mat=m_slate, outline=0.014)
            create_primitive(f"CD_CabScr_{ci}", "cube", size=1.0, location=(cx, 3.16, 2.05), scale=(1.15, 0.04, 0.72), parent=root, mat=m_green if ci != 1 else m_cyan, outline=0.008)
            for di, dx in enumerate([-0.38, 0.0, 0.38]):
                create_primitive(f"CD_Dot_{ci}_{di}", "cube", size=1.0, location=(cx + dx, 3.16, 1.35), scale=(0.14, 0.04, 0.14), parent=root, mat=m_gold if di == 0 else m_red)

        # Sloped hero MVDC launch console in foreground (-Y side facing operator at y=-0.78 looking +Y)
        create_primitive("CD_DeskBase", "cube", size=1.0, location=(0.0, 0.15, 0.45), scale=(3.4, 0.92, 0.90), parent=root, mat=m_teal, bevel=0.02, outline=0.015)
        create_primitive("CD_DeskSlope", "cube", size=1.0, location=(0.0, 0.12, 0.94), rotation=(-0.22, 0, 0), scale=(3.45, 0.95, 0.12), parent=root, mat=m_slate, outline=0.012)
        create_primitive("CD_ScreenL", "cube", size=1.0, location=(-0.82, 0.18, 1.03), rotation=(-0.22, 0, 0), scale=(0.76, 0.56, 0.04), parent=root, mat=m_dark, outline=0.008)
        create_primitive("CD_ScreenL_Bar", "cube", size=1.0, location=(-0.82, 0.18, 1.055), rotation=(-0.22, 0, 0), scale=(0.62, 0.42, 0.02), parent=root, mat=m_green)
        create_primitive("CD_ScreenR", "cube", size=1.0, location=(0.82, 0.18, 1.03), rotation=(-0.22, 0, 0), scale=(0.76, 0.56, 0.04), parent=root, mat=m_dark, outline=0.008)
        create_primitive("CD_ScreenR_Bar", "cube", size=1.0, location=(0.82, 0.18, 1.055), rotation=(-0.22, 0, 0), scale=(0.62, 0.42, 0.02), parent=root, mat=m_cyan)
        # Circular MVDC dial gauges + central tactile launch knob raised cleanly ABOVE sloped console surface (hq2.jpg)
        for gx, gm in [(-0.22, m_gold), (0.42, m_red)]:
            create_primitive(f"CD_Gauge_{gx}", "cylinder", size=1.0, location=(gx, -0.02, 1.055), rotation=(-0.22, 0, 0), scale=(0.34, 0.34, 0.04), parent=root, mat=m_gauge, outline=0.008)
            create_primitive(f"CD_GaugeArc_{gx}", "cylinder", size=1.0, location=(gx, -0.02, 1.072), rotation=(-0.22, 0, 0), scale=(0.24, 0.24, 0.025), parent=root, mat=gm)
            create_primitive(f"CD_GaugeNeedle_{gx}", "cube", size=1.0, location=(gx, -0.02, 1.088), rotation=(-0.22, 0, 0.55 if gx < 0 else -0.45), scale=(0.028, 0.12, 0.015), parent=root, mat=m_dark)
        lever = create_primitive("CD_LaunchKnob", "cylinder", size=1.0, location=(0.06, -0.10, 1.10), rotation=(-0.22, 0, 0), scale=(0.16, 0.16, 0.14), parent=root, mat=m_dark, outline=0.008)
        create_primitive("CD_LaunchKnobCap", "cylinder", size=1.0, location=(0.06, -0.10, 1.17), rotation=(-0.22, 0, 0), scale=(0.12, 0.12, 0.03), parent=root, mat=m_red)
        return {"root": root, "anim_parts": {"lever": lever}}

    # 1. Vast Endless Naval Sea + Carrier Steel Hull Side + Wide Flight Deck
    create_primitive("CD_OceanSea", "plane", size=340.0, location=(0, 30.0, -2.6), parent=root, mat=m_ocean, smooth=False)
    create_primitive("CD_HullSide", "cube", size=1.0, location=(0, 6.0, -1.45), scale=(16.8, 52.0, 2.7), parent=root, mat=m_navy, outline=0.025)
    create_primitive("CD_FlightDeck", "cube", size=1.0, location=(0, 6.0, -0.10), scale=(17.6, 52.0, 0.20), parent=root, mat=m_deck, outline=0.022)

    # 2. Catapult Safety Yellow Stripes, White Parking Box Markings & Glowing EMALS Track (hq1.jpg & hqdefault.jpg)
    for sx in [-3.4, -1.0, 0.8]:
        create_primitive(f"CD_YellowLine_{sx}", "cube", size=1.0, location=(sx, 8.0, 0.008), scale=(0.20, 44.0, 0.014), parent=root, mat=m_yellow)
    # Glowing EMALS magnetic induction groove running along catapult 1 & catapult 2
    emals_track = create_primitive("CD_EMALS_Rail", "cube", size=1.0, location=(-2.2, 8.5, 0.012), scale=(0.34, 34.0, 0.018), parent=root, mat=m_cyan)
    create_primitive("CD_EMALS_Rail2", "cube", size=1.0, location=(1.8, 10.5, 0.012), scale=(0.28, 30.0, 0.018), parent=root, mat=m_cyan)
    create_primitive("CD_WhiteBox", "cube", size=1.0, location=(-4.6, -2.5, 0.006), scale=(1.9, 1.9, 0.012), parent=root, mat=m_white)
    create_primitive("CD_WhiteBoxIn", "cube", size=1.0, location=(-4.6, -2.5, 0.009), scale=(1.55, 1.55, 0.014), parent=root, mat=m_deck)

    # Painted/Extruded Yellow Ground Directional Arrow right on deck (hqdefault.jpg)
    create_primitive("CD_GroundArrowStem", "cube", size=1.0, location=(-2.2, -5.2, 0.014), scale=(0.34, 1.9, 0.02), parent=root, mat=m_yellow, outline=0.008)
    create_primitive("CD_GroundArrowTip", "cone", size=1.0, location=(-2.2, -3.9, 0.016), rotation=(-1.5708, 0, 0), scale=(0.82, 0.14, 0.72), parent=root, mat=m_yellow, outline=0.008)

    # 3. Carrier Island Superstructure Tower (+X right aft edge, multi-tier + balconies + radar masts + ink outlines)
    create_primitive("CD_IslandBase", "cube", size=1.0, location=(6.8, 16.0, 2.2), scale=(3.4, 9.2, 4.4), parent=root, mat=m_hull, outline=0.024)
    create_primitive("CD_IslandBalcony", "cube", size=1.0, location=(5.0, 15.8, 3.85), scale=(0.8, 8.6, 0.45), parent=root, mat=m_navy, outline=0.015)
    create_primitive("CD_IslandTier2", "cube", size=1.0, location=(6.8, 16.2, 5.4), scale=(2.8, 5.6, 2.2), parent=root, mat=m_hull, outline=0.022)
    create_primitive("CD_IslandStripe", "cube", size=1.0, location=(6.8, 16.2, 4.25), scale=(2.9, 5.8, 0.36), parent=root, mat=m_navy)
    create_primitive("CD_BridgeGlass", "cube", size=1.0, location=(6.4, 14.2, 5.85), scale=(2.5, 2.8, 0.68), parent=root, mat=m_glass, outline=0.012)
    create_primitive("CD_IslandMast", "cylinder", size=1.0, location=(6.8, 16.8, 7.6), scale=(0.45, 0.45, 2.4), parent=root, mat=m_slate, outline=0.015)
    create_primitive("CD_IslandMast2", "cylinder", size=1.0, location=(6.8, 18.2, 7.1), scale=(0.30, 0.30, 1.8), parent=root, mat=m_slate, outline=0.012)
    create_primitive("CD_RadarDish", "cube", size=1.0, location=(6.8, 16.8, 8.9), scale=(1.55, 0.35, 0.55), parent=root, mat=m_white, outline=0.014)

    # 4. Raised Angled Jet Blast Deflectors + Twin Fighter Jets staged for Catapult Launch!
    for bx, by in [(-2.2, 6.2), (1.8, 8.4)]:
        create_primitive(f"CD_BlastDef_{bx}", "cube", size=1.0, location=(bx, by, 0.55), rotation=(0.48, 0, 0), scale=(2.3, 0.14, 1.35), parent=root, mat=m_dark, outline=0.015)
        create_primitive(f"CD_DefTrim_{bx}", "cube", size=1.0, location=(bx, by, 1.10), rotation=(0.48, 0, 0), scale=(2.32, 0.16, 0.12), parent=root, mat=m_gold)

    jet_hero = _build_carrier_jet("CD_Jet_Hero", (-2.2, 10.6, 0.0), 0.0, root, m_hull, m_navy, m_glass, m_dark, m_gold)
    _build_carrier_jet("CD_Jet_Wing", (1.8, 12.6, 0.0), 0.0, root, m_hull, m_navy, m_glass, m_dark, m_gold)

    # 5. Scale Deck Clutter (prominently visible in wide establishing shot hqdefault.jpg!): Yellow Deck Tractor, Crates, Drums & Mini Crew
    create_primitive("CD_TractorBody", "cube", size=1.0, location=(2.2, -0.8, 0.52), rotation=(0, 0, -0.45), scale=(1.35, 2.25, 0.68), parent=root, mat=m_yellow, bevel=0.03, outline=0.015)
    create_primitive("CD_TractorCab", "cube", size=1.0, location=(2.0, -0.4, 0.98), rotation=(0, 0, -0.45), scale=(0.95, 0.85, 0.42), parent=root, mat=m_dark, outline=0.010)
    for tx, ty in [(-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)]:
        create_primitive(f"CD_TWheel_{tx}_{ty}", "cylinder", size=0.44, location=(2.2 + tx * 0.85, -0.8 + ty * 0.85, 0.22), rotation=(0, 1.5708, -0.45), scale=(1.0, 1.0, 0.22), parent=root, mat=m_dark, outline=0.008)

    # Distant miniature catapult deck officers in yellow/green vests for authentic scale (hqdefault.jpg)
    for cx, cy in [(-3.8, 4.2), (0.2, 7.2)]:
        create_primitive(f"CD_ScaleCrewB_{cx}", "cylinder", size=1.0, location=(cx, cy, 0.75), scale=(0.28, 0.28, 0.95), parent=root, mat=m_yellow, outline=0.008)
        create_primitive(f"CD_ScaleCrewH_{cx}", "sphere", size=0.38, location=(cx, cy, 1.38), parent=root, mat=m_yellow, outline=0.008)

    create_primitive("CD_Crate1", "cube", size=1.0, location=(-5.6, -1.8, 0.42), scale=(0.88, 0.88, 0.84), parent=root, mat=m_tan, outline=0.014)
    create_primitive("CD_Crate2", "cube", size=1.0, location=(-5.4, -0.8, 0.34), scale=(0.70, 0.70, 0.68), parent=root, mat=m_tan, outline=0.014)
    create_primitive("CD_DrumRed", "cylinder", size=1.0, location=(-5.2, -3.5, 0.38), scale=(0.48, 0.48, 0.76), parent=root, mat=m_red, outline=0.012)
    create_primitive("CD_DrumBlue", "cylinder", size=1.0, location=(-5.8, -3.3, 0.38), scale=(0.48, 0.48, 0.76), parent=root, mat=m_navy, outline=0.012)

    return {"root": root, "anim_parts": {"jet": jet_hero, "emals": emals_track}}
