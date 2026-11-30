import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Industrial Aircraft Maintenance Hangar Bay with warm overhead lighting, I-beams & safety lines."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_HANGAR_BAY"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_floor = token_mat("iss_floor_slate")
    m_wall = token_mat("iss_wall_cream")
    m_girder = token_mat("livery_red")
    m_gold = token_mat("livery_gold")
    m_teal = token_mat("iss_rack_teal")
    m_cyan = token_mat("emissive_cyan")
    m_warm = token_mat("emissive_warm")

    # Floor slab top at z=0
    create_primitive("Hangar_Floor", "cube", size=1.0, location=(0, 0, -0.05), scale=(14.0, 14.0, 0.10), parent=root, mat=m_floor)
    for sx in [-2.4, 2.4]:
        create_primitive(f"Hangar_Safety_{sx}", "cube", size=1.0, location=(sx, 0, 0.005), scale=(0.18, 12.0, 0.01), parent=root, mat=m_gold)

    # Back Wall + Steel I-Beam Columns
    create_primitive("Hangar_BackWall", "cube", size=1.0, location=(0, 5.2, 3.0), scale=(14.0, 0.4, 6.0), parent=root, mat=m_wall)
    for px in [-5.2, -1.8, 1.8, 5.2]:
        create_primitive(f"Hangar_Beam_{px}", "cube", size=1.0, location=(px, 4.95, 3.0), scale=(0.45, 0.5, 6.0), parent=root, mat=m_girder)

    # Maintenance Diagnostic Workbench
    create_primitive("Hangar_Bench", "cube", size=1.0, location=(2.6, 2.6, 0.48), scale=(1.9, 0.9, 0.96), parent=root, mat=m_teal, bevel=0.02)
    create_primitive("Hangar_Monitor", "cube", size=1.0, location=(2.6, 2.45, 1.22), rotation=(0.15, 0, 0), scale=(0.95, 0.08, 0.55), parent=root, mat=m_cyan)

    # Overhead Warm Industrial Lights (unshadowed fill for speed + crisp key shadow)
    for lx in [-2.2, 2.2]:
        create_primitive(f"Hangar_Lamp_{lx}", "cube", size=1.0, location=(lx, 0.5, 4.2), scale=(1.2, 0.45, 0.10), parent=root, mat=m_warm)
        bpy.ops.object.light_add(type="POINT", location=(lx, 0.5, 3.8))
        lp = bpy.context.active_object
        lp.name = f"Hangar_Fill_{lx}"
        lp.data.energy = 110.0
        lp.data.color = (1.0, 0.86, 0.65)
        lp.data.use_shadow = False
        lp.parent = root

    return {"root": root, "anim_parts": {"hangar": root}}
