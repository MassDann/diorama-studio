import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Airport Runway Set (asphalt strip, dashes, runway lights, grassy shoulders, distant control tower)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_RUNWAY"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_asphalt = token_mat("metal_dark")
    m_white = token_mat("aircraft_white")
    m_grass = token_mat("earth_land")
    m_hull = token_mat("metal_hull")
    m_amber = token_mat("emissive_amber")
    m_cyan = token_mat("emissive_cyan")

    # Terrain & Asphalt Runway top surface at z=0
    create_primitive("Runway_Grass", "cube", size=1.0, location=(0, 4.0, -0.15), scale=(48.0, 56.0, 0.28), parent=root, mat=m_grass)
    create_primitive("Runway_Asphalt", "cube", size=1.0, location=(0, 4.0, -0.02), scale=(10.5, 54.0, 0.04), parent=root, mat=m_asphalt)

    # Runway Center Dashes & Threshold Bars
    for ry in range(-12, 26, 6):
        create_primitive(f"Runway_Dash_{ry}", "cube", size=1.0, location=(0, ry, 0.005), scale=(0.45, 2.8, 0.015), parent=root, mat=m_white)
    for tx in [-3.4, -2.2, 2.2, 3.4]:
        create_primitive(f"Runway_Thresh_{tx}", "cube", size=1.0, location=(tx, -4.0, 0.005), scale=(0.45, 3.2, 0.015), parent=root, mat=m_white)

    # Edge Lights
    for ly in range(-6, 24, 5):
        for lx in [-5.1, 5.1]:
            create_primitive(f"Runway_Light_{lx}_{ly}", "sphere", size=0.18, location=(lx, ly, 0.12), scale=(1.0, 1.0, 1.0), parent=root, mat=m_amber)

    # Distant Control Tower on right
    create_primitive("Runway_TowerShaft", "cylinder", size=1.0, location=(11.5, 14.0, 4.5), scale=(2.2, 2.2, 9.0), parent=root, mat=m_hull)
    create_primitive("Runway_TowerCab", "cylinder", size=1.0, location=(11.5, 14.0, 9.5), scale=(3.4, 3.4, 1.6), parent=root, mat=m_cyan)

    return {"root": root, "anim_parts": {"runway": root}}
