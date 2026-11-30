import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Aviation mobile twin-bottle nitrogen inflation cart with brass regulator & wheels."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_NITROGEN_CART"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_tank = token_mat("livery_gold")
    m_frame = token_mat("iss_rack_teal")
    m_rubber = token_mat("rubber_tire")
    m_dark = token_mat("metal_dark")
    m_brass = token_mat("iss_handrail_gold")
    m_cyan = token_mat("emissive_cyan")

    # Twin pressurized Nitrogen cylinders
    for cx in [-0.20, 0.20]:
        create_primitive(f"N2_Tank_{cx}", "cylinder", size=1.0, location=(cx, 0, 0.82), scale=(0.28, 0.28, 1.18), parent=root, mat=m_tank)
        create_primitive(f"N2_Dome_{cx}", "sphere", size=0.28, location=(cx, 0, 1.41), scale=(1.0, 1.0, 0.9), parent=root, mat=m_tank)
        create_primitive(f"N2_Valve_{cx}", "cylinder", size=0.10, location=(cx, 0, 1.56), scale=(1.0, 1.0, 0.12), parent=root, mat=m_brass)
        create_primitive(f"N2_Dial_{cx}", "cylinder", size=0.09, location=(cx, -0.06, 1.58), rotation=(1.5708, 0, 0), scale=(1.0, 1.0, 0.03), parent=root, mat=m_cyan)

    # Frame & Handle
    create_primitive("Cart_Base", "cube", size=1.0, location=(0, 0, 0.20), scale=(0.82, 0.56, 0.08), parent=root, mat=m_frame, bevel=0.01)
    create_primitive("Cart_Handle", "cube", size=1.0, location=(0, 0.30, 0.92), rotation=(-0.22, 0, 0), scale=(0.58, 0.05, 1.25), parent=root, mat=m_dark)

    # Cart Wheels
    for wx in [-0.42, 0.42]:
        create_primitive(f"Cart_Wheel_{wx}", "cylinder", size=0.28, location=(wx, 0.02, 0.14), rotation=(0, 1.5708, 0), scale=(1.0, 1.0, 0.10), parent=root, mat=m_rubber)

    return {"root": root, "anim_parts": {"cart": root}}
