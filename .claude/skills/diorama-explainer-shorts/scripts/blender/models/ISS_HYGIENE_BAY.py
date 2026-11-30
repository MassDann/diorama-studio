import bpy
import math
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Modular ISS Cabin & Hygiene Bay (4.3m dia x 6.7m length along +Y, open -Y camera entry)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_ISS_HYGIENE_BAY"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_wall = token_mat("iss_wall_cream")
    m_tan = token_mat("iss_panel_tan")
    m_slate = token_mat("iss_floor_slate")
    m_teal = token_mat("iss_rack_teal")
    m_gold = token_mat("iss_handrail_gold")
    m_hull = token_mat("metal_hull")
    m_dark = token_mat("metal_dark")
    m_velcro = token_mat("velcro_dark")
    m_glass = token_mat("glass_clear", alpha=0.22, rim=0.25)
    m_cyan = token_mat("emissive_cyan")
    m_green = token_mat("emissive_green")
    m_amber = token_mat("emissive_amber")

    m_warm = token_mat("emissive_warm")

    # Module span: X in [-2.15, 2.15] (4.3m), Y in [-3.35, 3.35] (6.7m), Z in [0, 4.3m]
    # 1. Floor Deck Grating + Warm Trim Strip
    create_primitive("ISS_DeckFloor", "cube", size=1.0, location=(0.0, 0.0, 0.07), scale=(3.4, 6.7, 0.14), parent=root, mat=m_slate)
    create_primitive("ISS_DeckEdgeL", "cube", size=1.0, location=(-1.55, 0.0, 0.145), scale=(0.24, 6.6, 0.03), parent=root, mat=m_tan)
    create_primitive("ISS_DeckEdgeR", "cube", size=1.0, location=(1.55, 0.0, 0.145), scale=(0.24, 6.6, 0.03), parent=root, mat=m_tan)
    for fy in [-1.2, 1.15, 1.9]:
        create_primitive(f"ISS_FootLoop_{fy}", "torus", size=0.28, location=(0.0, fy, 0.16), rotation=(1.5708, 0, 0), scale=(1.0, 0.25, 0.45), parent=root, mat=m_gold)

    # 2. Curved Side & Cant Ceiling Pressure Hull Panels + Overhead Warm LED Light Strips!
    for side, sx in [("L", -1.95), ("R", 1.95)]:
        create_primitive(f"ISS_SideWall_{side}", "cube", size=1.0, location=(sx, 0.0, 1.85), scale=(0.24, 6.7, 2.6), parent=root, mat=m_wall, bevel=0.04)
        create_primitive(f"ISS_CantWall_{side}", "cube", size=1.0, location=(sx * 0.72, 0.0, 3.55), rotation=(0, -0.68 if sx < 0 else 0.68, 0), scale=(0.22, 6.7, 1.65), parent=root, mat=m_tan)
    create_primitive("ISS_CeilingDeck", "cube", size=1.0, location=(0.0, 0.0, 4.18), scale=(2.3, 6.7, 0.24), parent=root, mat=m_wall)
    for ly in [-1.5, 0.6, 2.2]:
        create_primitive(f"ISS_LightFixture_{ly}", "cube", size=1.0, location=(0.0, ly, 3.92), scale=(0.95, 0.26, 0.08), parent=root, mat=m_warm)
        bpy.ops.object.light_add(type="POINT", location=(0.0, ly, 3.45))
        lp = bpy.context.active_object
        lp.name = f"ISS_CabinLamp_{ly}"
        lp.data.energy = 85.0
        lp.data.color = (1.0, 0.85, 0.62)
        lp.data.shadow_soft_size = 0.55
        lp.data.use_shadow = False
        lp.parent = root

    # Structural Rib Rings (5 frames spaced along Y)
    for ry in [-2.8, -1.4, 0.0, 1.4, 2.8]:
        create_primitive(f"ISS_RibL_{ry}", "cube", size=1.0, location=(-1.78, ry, 1.9), scale=(0.14, 0.16, 2.4), parent=root, mat=m_hull)
        create_primitive(f"ISS_RibR_{ry}", "cube", size=1.0, location=(1.78, ry, 1.9), scale=(0.14, 0.16, 2.4), parent=root, mat=m_hull)
        create_primitive(f"ISS_RibTop_{ry}", "cube", size=1.0, location=(0.0, ry, 3.98), scale=(2.2, 0.16, 0.18), parent=root, mat=m_hull)

    # 3. Back End Bulkhead (+Y = 3.25m) with Large Recessed Cupola Earth Porthole
    create_primitive("ISS_BulkL", "cube", size=1.0, location=(-1.28, 3.25, 2.0), scale=(1.55, 0.20, 4.0), parent=root, mat=m_wall)
    create_primitive("ISS_BulkR", "cube", size=1.0, location=(1.28, 3.25, 2.0), scale=(1.55, 0.20, 4.0), parent=root, mat=m_wall)
    create_primitive("ISS_BulkBot", "cube", size=1.0, location=(0.0, 3.25, 0.85), scale=(1.1, 0.20, 1.7), parent=root, mat=m_teal)
    create_primitive("ISS_BulkTop", "cube", size=1.0, location=(0.0, 3.25, 3.45), scale=(1.1, 0.20, 1.4), parent=root, mat=m_wall)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.58, minor_radius=0.075, major_segments=24, minor_segments=10, location=(0.0, 3.24, 2.22), rotation=(1.5708, 0, 0))
    porthole = bpy.context.active_object
    porthole.name = "ISS_PortholeFrame"
    porthole.parent = root
    porthole.data.materials.append(m_hull)
    bpy.ops.object.shade_smooth()
    create_primitive("ISS_PortholeGlass", "cylinder", size=1.0, location=(0.0, 3.26, 2.22), rotation=(1.5708, 0, 0), scale=(1.04, 1.04, 0.03), parent=root, mat=m_glass)

    # 4. Gold Anodized Mobility Handrails
    for side, hx in [("L", -1.66), ("R", 1.66)]:
        for hz in [0.95, 1.75]:
            create_primitive(f"ISS_Rail_{side}_{hz}", "cylinder", size=1.0, location=(hx, 0.2, hz), rotation=(1.5708, 0, 0), scale=(0.045, 0.045, 4.2), parent=root, mat=m_gold)

    # 5. Avionics Telemetry Rack (Left Wall) + Flexible Cable Bundling
    rack = create_primitive("ISS_AvionicsRack", "cube", size=1.0, location=(-1.42, 1.15, 1.32), scale=(0.68, 1.15, 2.25), parent=root, mat=m_teal, bevel=0.02)
    create_primitive("ISS_Screen1", "cube", size=1.0, location=(-1.06, 1.15, 1.68), scale=(0.04, 0.65, 0.42), parent=root, mat=m_cyan)
    create_primitive("ISS_Screen2", "cube", size=1.0, location=(-1.06, 0.92, 1.22), scale=(0.04, 0.26, 0.16), parent=root, mat=m_green)
    create_primitive("ISS_AlertLED", "cube", size=1.0, location=(-1.06, 1.34, 1.22), scale=(0.04, 0.20, 0.16), parent=root, mat=m_amber)
    create_primitive("ISS_HoseL", "cylinder", size=1.0, location=(-1.12, 2.15, 1.45), rotation=(0.35, 0, 0), scale=(0.055, 0.055, 1.6), parent=root, mat=m_hull)

    # 6. Right Wall Storage Lockers + Floating Hygiene Soft-Cargo Bag + Velcro Mount
    create_primitive("ISS_LockerBank", "cube", size=1.0, location=(1.44, 1.25, 1.25), scale=(0.62, 1.4, 2.1), parent=root, mat=m_hull, bevel=0.02)
    create_primitive("ISS_VelcroPad", "cube", size=1.0, location=(1.12, 0.95, 1.45), scale=(0.03, 0.85, 0.62), parent=root, mat=m_velcro)
    create_primitive("ISS_CargoBag1", "cube", size=1.0, location=(1.02, -0.35, 1.32), rotation=(0.08, 0.05, 0.1), scale=(0.24, 0.44, 0.36), parent=root, mat=m_tan, bevel=0.04)
    create_primitive("ISS_CargoBagStrap", "cube", size=1.0, location=(1.02, -0.35, 1.32), rotation=(0.08, 0.05, 0.1), scale=(0.26, 0.46, 0.05), parent=root, mat=m_gold)

    return {"root": root, "anim_parts": {"avionics": rack, "porthole": porthole}}
