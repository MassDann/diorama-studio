import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """NASA-style collapsible hygiene/beverage water squeeze pouch (0.18m x 0.08m x 0.28m, <=2k tris)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_WATER_POUCH"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_foil = token_mat("metal_hull")
    m_rim = token_mat("metal_chrome")
    m_navy = token_mat("livery_navy")
    m_red = token_mat("livery_red")
    m_glass = token_mat("glass_clear", alpha=0.30, rim=0.28)
    m_water = token_mat("water_blue")
    m_bright = token_mat("water_bright")

    # Oriented +Y front label face, +Z up, base resting at z=0
    # 1. Foil Pillow Body (0.16m x 0.065m x 0.18m) - low-poly stylized sphere within 2k budget
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=16, ring_count=10, location=(0.0, 0.0, 0.10))
    pb = bpy.context.active_object
    pb.name = "Pouch_Body"
    pb.scale = (0.165, 0.072, 0.195)
    pb.parent = root
    pb.data.materials.append(m_foil)
    bpy.ops.object.shade_smooth()
    # Heat-sealed perimeter flange (0.18m x 0.012m x 0.20m)
    create_primitive("Pouch_Seam", "cube", size=1.0, location=(0.0, 0.0, 0.10), scale=(0.18, 0.012, 0.20), parent=root, mat=m_rim, bevel=0.003)

    # 2. Generic Label Band (no NASA logo!)
    create_primitive("Pouch_Label", "cube", size=1.0, location=(0.0, 0.0, 0.105), scale=(0.11, 0.076, 0.085), parent=root, mat=m_navy, bevel=0.004)
    create_primitive("Pouch_Stripe", "cube", size=1.0, location=(0.0, 0.0, 0.125), scale=(0.112, 0.078, 0.018), parent=root, mat=m_red)

    # 3. Nozzle Collar + Clear Dispensing Straw Tube + Blue Clamp Valve (up to z=0.28m)
    create_primitive("Pouch_Collar", "cylinder", size=1.0, location=(0.0, 0.0, 0.205), scale=(0.032, 0.032, 0.025), parent=root, mat=m_rim)
    create_primitive("Pouch_Straw", "cylinder", size=1.0, location=(0.0, 0.008, 0.242), rotation=(-0.18, 0, 0), scale=(0.016, 0.016, 0.075), parent=root, mat=m_glass)
    create_primitive("Pouch_Clamp", "cube", size=1.0, location=(0.0, 0.006, 0.232), scale=(0.042, 0.026, 0.016), parent=root, mat=m_water, bevel=0.003)

    # 4. Glistening Water Droplet at Nozzle Tip
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.014, location=(0.0, 0.016, 0.278))
    drop = bpy.context.active_object
    drop.name = "Pouch_TipDrop"
    drop.parent = root
    drop.data.materials.append(m_bright)
    bpy.ops.object.shade_smooth()

    return {"root": root, "anim_parts": {"droplet": drop}}
