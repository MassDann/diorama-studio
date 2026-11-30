import bpy
import math
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Stylized low-poly twin-engine airliner (+Y forward) with seamless tapered nose/tail, backward-swept fin, cabin windows & translucent fuel-dump spray."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_AIRLINER"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_white = token_mat("aircraft_white")
    m_navy = token_mat("livery_navy")
    m_red = token_mat("livery_red")
    m_gold = token_mat("livery_gold")
    m_hull = token_mat("metal_hull")
    m_dark = token_mat("metal_dark")
    m_glass = token_mat("glass_dark")
    m_rubber = token_mat("rubber_tire")
    m_chrome = token_mat("metal_chrome")
    m_win = token_mat("emissive_warm")
    m_mist = token_mat("water_bright", mat_name="TL_FuelMist", alpha=0.40, roughness=0.95, rim=0.08)

    flying = bool(kwargs.get("flying", False))
    fuel_dump = bool(kwargs.get("fuel_dump", False))
    zc = 2.8 if flying else 1.58

    # Fuselage (y: -3.0..+3.2) + flush coaxial tapered nose cone (+3.2..+4.75) & tail cone (-3.0..-4.9)
    create_primitive("Plane_Fuselage", "cylinder", size=1.0, location=(0, 0.10, zc), rotation=(1.5708, 0, 0), scale=(1.18, 1.22, 6.2), parent=root, mat=m_white)
    create_primitive("Plane_NoseCone", "cone", size=1.0, location=(0, 3.96, zc), rotation=(-1.5708, 0, 0), scale=(1.18, 1.22, 1.56), parent=root, mat=m_white)
    create_primitive("Plane_RadomeTip", "sphere", size=0.42, location=(0, 4.62, zc - 0.02), scale=(1.0, 1.25, 0.92), parent=root, mat=m_navy)
    create_primitive("Plane_TailCone", "cone", size=1.0, location=(0, -3.92, zc + 0.04), rotation=(1.5708, 0, 0), scale=(1.18, 1.18, 1.92), parent=root, mat=m_white)

    # Crisp Livery Cheatlines + Wing-Root Belly Fairing
    create_primitive("Plane_Cheatline", "cylinder", size=1.0, location=(0, 0.12, zc + 0.03), rotation=(1.5708, 0, 0), scale=(1.205, 0.22, 6.05), parent=root, mat=m_navy)
    create_primitive("Plane_GoldTrim", "cylinder", size=1.0, location=(0, 0.12, zc + 0.14), rotation=(1.5708, 0, 0), scale=(1.20, 0.06, 6.00), parent=root, mat=m_gold)
    create_primitive("Plane_BellyFairing", "cube", size=1.0, location=(0, 0.15, zc - 0.52), scale=(1.02, 2.7, 0.34), parent=root, mat=m_hull, bevel=0.05)

    # Cockpit Windshield + Cabin Windows Row
    for side, wx in [("L", -0.26), ("R", 0.26)]:
        create_primitive(f"Plane_Windshield_{side}", "cube", size=1.0, location=(wx, 3.68, zc + 0.25), rotation=(0.45, 0.0, -0.24 if side == "L" else 0.24), scale=(0.42, 0.44, 0.20), parent=root, mat=m_glass, bevel=0.015)
    for wy_i in range(8):
        wy = 2.65 - wy_i * 0.62
        for side_x in (-0.59, 0.59):
            create_primitive(f"Plane_Win_{side_x}_{wy_i}", "cube", size=1.0, location=(side_x, wy, zc + 0.15), scale=(0.04, 0.19, 0.15), parent=root, mat=m_win)

    # Swept Main Wings (swept back -Y, positive dihedral upward, red winglets + fuel jettison nozzles)
    for side, sx, yaw, roll in [("L", -2.50, 0.34, 0.07), ("R", 2.50, -0.34, -0.07)]:
        create_primitive(f"Plane_Wing_{side}", "cube", size=1.0, location=(sx, -0.08, zc - 0.14), rotation=(0.0, roll, yaw), scale=(4.5, 1.28, 0.12), parent=root, mat=m_hull, bevel=0.02)
        wx_tip = -4.55 if side == "L" else 4.55
        create_primitive(f"Plane_Winglet_{side}", "cube", size=1.0, location=(wx_tip, -0.82, zc + 0.22), rotation=(0.18, -0.22 if side == "L" else 0.22, yaw), scale=(0.07, 0.52, 0.62), parent=root, mat=m_red)
        nozzle_x = -4.28 if side == "L" else 4.28
        create_primitive(f"Plane_DumpNozzle_{side}", "cylinder", size=1.0, location=(nozzle_x, -0.96, zc - 0.02), rotation=(1.5708, 0, 0), scale=(0.09, 0.09, 0.45), parent=root, mat=m_dark)

    # Horizontal & Backward-Swept Vertical Tail Stabilizers (+0.42 rad tilts top edge toward -Y tail!)
    for side, hx, yaw in [("L", -1.12, 0.30), ("R", 1.12, -0.30)]:
        create_primitive(f"Plane_HStab_{side}", "cube", size=1.0, location=(hx, -3.95, zc + 0.18), rotation=(0, 0.04 if side == "L" else -0.04, yaw), scale=(1.95, 0.74, 0.08), parent=root, mat=m_hull, bevel=0.015)
    create_primitive("Plane_TailFin", "cube", size=1.0, location=(0, -3.85, zc + 1.12), rotation=(0.42, 0, 0), scale=(0.11, 1.30, 1.82), parent=root, mat=m_navy, bevel=0.02)
    create_primitive("Plane_FinStripe", "cube", size=1.0, location=(0, -3.94, zc + 1.18), rotation=(0.42, 0, 0), scale=(0.125, 0.44, 1.44), parent=root, mat=m_red)

    # Twin Underwing Turbofans on Pylons + Spinning Nose Cones
    spinners = []
    for ex in (-1.88, 1.88):
        create_primitive(f"Plane_Pylon_{ex}", "cube", size=1.0, location=(ex, 0.52, zc - 0.34), scale=(0.15, 0.82, 0.36), parent=root, mat=m_hull)
        create_primitive(f"Plane_Engine_{ex}", "cylinder", size=1.0, location=(ex, 0.65, zc - 0.62), rotation=(1.5708, 0, 0), scale=(0.72, 0.72, 1.52), parent=root, mat=m_white)
        create_primitive(f"Plane_Intake_{ex}", "cylinder", size=1.0, location=(ex, 1.38, zc - 0.62), rotation=(1.5708, 0, 0), scale=(0.62, 0.62, 0.14), parent=root, mat=m_dark)
        sp = create_primitive(f"Plane_Spinner_{ex}", "cone", size=1.0, location=(ex, 1.46, zc - 0.62), rotation=(-1.5708, 0, 0), scale=(0.23, 0.23, 0.22), parent=root, mat=m_red)
        spinners.append(sp)

    if not flying:
        for gx, gy in [(0.0, 2.95), (-1.18, -0.15), (1.18, -0.15)]:
            create_primitive(f"Plane_Strut_{gx}", "cylinder", size=1.0, location=(gx, gy, 0.68), scale=(0.12, 0.12, 0.96), parent=root, mat=m_chrome)
            for wx in ((-0.16, 0.16) if gx != 0.0 else (-0.11, 0.11)):
                create_primitive(f"Plane_Wheel_{gx}_{wx}", "cylinder", size=0.44, location=(gx + wx, gy, 0.22), rotation=(0, 1.5708, 0), scale=(1.0, 1.0, 0.16), parent=root, mat=m_rubber)
    else:
        root.rotation_euler.x += math.radians(4.5)

    # Soft translucent atomized fuel-vapor spray streaming from both wingtip nozzles
    vapor_plumes = []
    if fuel_dump:
        for side_x in (-4.28, 4.28):
            s_dir = -1.0 if side_x < 0 else 1.0
            for k in range(7):
                vy = -1.32 - k * 0.58
                vx = side_x + s_dir * 0.05 * k
                vz = zc - 0.03 - k * 0.025
                sc = 0.11 + k * 0.085
                pf = create_primitive(f"Plane_FuelMist_{side_x}_{k}", "sphere", size=1.0, location=(vx, vy, vz), scale=(sc, sc * 2.1, sc * 0.75), parent=root, mat=m_mist)
                vapor_plumes.append(pf)

    return {"root": root, "anim_parts": {"airliner": root, "spinners": spinners, "vapor_plumes": vapor_plumes}}
