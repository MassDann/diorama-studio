import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """ISS Hygiene Kit: Velcro strip, no-rinse shampoo & soap bottles, tethered washcloth towel & comb (0.65m x 0.25m x 0.45m)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_HYGIENE_KIT"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_velcro = token_mat("velcro_dark")
    m_white = token_mat("aircraft_white")
    m_cream = token_mat("anchor_cream_1")
    m_teal = token_mat("towel_teal")
    m_terra = token_mat("towel_terracotta")
    m_red = token_mat("livery_red")
    m_navy = token_mat("livery_navy")
    m_chrome = token_mat("metal_chrome")

    # 1. Velcro Mounting Backing Strip (0.65m wide x 0.03m deep x 0.45m tall, base z=0)
    create_primitive("Kit_Board", "cube", size=1.0, location=(0.0, 0.0, 0.225), scale=(0.65, 0.04, 0.45), parent=root, mat=m_cream, bevel=0.008)
    create_primitive("Kit_Velcro", "cube", size=1.0, location=(0.0, 0.022, 0.24), scale=(0.58, 0.015, 0.14), parent=root, mat=m_velcro)

    # 2. No-Rinse Shampoo Bottle (left)
    create_primitive("Shampoo_Body", "cylinder", size=1.0, location=(-0.21, 0.08, 0.21), scale=(0.085, 0.065, 0.22), parent=root, mat=m_white)
    create_primitive("Shampoo_Label", "cylinder", size=1.0, location=(-0.21, 0.08, 0.21), scale=(0.088, 0.068, 0.11), parent=root, mat=m_teal)
    create_primitive("Shampoo_Cap", "cylinder", size=1.0, location=(-0.21, 0.08, 0.34), scale=(0.045, 0.045, 0.045), parent=root, mat=m_teal)

    # 3. No-Rinse Liquid Soap Bottle (mid-left)
    create_primitive("Soap_Body", "cylinder", size=1.0, location=(-0.07, 0.08, 0.19), scale=(0.080, 0.065, 0.19), parent=root, mat=m_cream)
    create_primitive("Soap_Cap", "cylinder", size=1.0, location=(-0.07, 0.08, 0.30), scale=(0.042, 0.042, 0.04), parent=root, mat=m_red)

    # 4. Tethered Washcloth / Towel (right side, folded beveled cloth + metal clip)
    towel = create_primitive("Kit_Towel", "cube", size=1.0, location=(0.14, 0.11, 0.22), scale=(0.20, 0.07, 0.28), parent=root, mat=m_teal, bevel=0.015)
    create_primitive("Towel_Fold", "cube", size=1.0, location=(0.14, 0.135, 0.22), scale=(0.18, 0.04, 0.22), parent=root, mat=m_terra, bevel=0.012)
    create_primitive("Towel_Clip", "cube", size=1.0, location=(0.14, 0.07, 0.38), scale=(0.04, 0.04, 0.06), parent=root, mat=m_chrome)

    # 5. Pocket Comb (far right)
    create_primitive("Comb_Spine", "cube", size=1.0, location=(0.28, 0.07, 0.22), scale=(0.024, 0.018, 0.20), parent=root, mat=m_navy)
    for ti in range(7):
        create_primitive(f"Comb_Tooth_{ti}", "cube", size=1.0, location=(0.26, 0.07, 0.14 + ti * 0.025), scale=(0.032, 0.012, 0.008), parent=root, mat=m_navy)

    return {"root": root, "anim_parts": {"towel": towel}}
