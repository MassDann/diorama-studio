import bpy
from ..common import token_mat, create_primitive
from .AIRCRAFT_TIRE import _add_tire_wheel

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Complete dual-wheel commercial landing gear strut with oleo piston, scissor torque links, and pressure gauge."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_LANDING_GEAR"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_hull = token_mat("metal_hull")
    m_chrome = token_mat("metal_chrome")
    m_dark = token_mat("metal_dark")
    m_cream = token_mat("anchor_cream_1")
    m_red = token_mat("emissive_red")

    # Left & Right dual tires mounted on common axle
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    bogie = bpy.context.active_object
    bogie.name = "Gear_Bogie"
    bogie.parent = root

    wheels = []
    for side, wx in [("L", -0.34), ("R", 0.34)]:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(wx, 0, 0))
        wp = bpy.context.active_object
        wp.name = f"Gear_WheelPos_{side}"
        wp.parent = bogie
        w_parts = _add_tire_wheel(wp, center_z=0.525, prefix=f"Gear_{side}")
        wheels.append(wp)

    # Axle Beam
    create_primitive("Gear_AxleBeam", "cylinder", size=0.18, location=(0, 0, 0.525), rotation=(0, 1.5708, 0), scale=(1.0, 1.0, 0.92), parent=bogie, mat=m_hull)

    # Oleo-Pneumatic Chrome Shock Piston + Upper Main Strut
    piston = create_primitive("Gear_OleoPiston", "cylinder", size=1.0, location=(0, 0, 1.02), scale=(0.15, 0.15, 0.88), parent=root, mat=m_chrome)
    create_primitive("Gear_UpperStrut", "cylinder", size=1.0, location=(0, 0, 1.82), scale=(0.24, 0.24, 1.15), parent=root, mat=m_hull)
    create_primitive("Gear_DragBrace", "cylinder", size=1.0, location=(0, 0.38, 1.85), rotation=(0.55, 0, 0), scale=(0.10, 0.10, 1.05), parent=root, mat=m_hull)

    # Scissor Torque Links
    create_primitive("Gear_ScissorUp", "cube", size=1.0, location=(0, -0.22, 1.48), rotation=(0.65, 0, 0), scale=(0.08, 0.36, 0.08), parent=root, mat=m_hull)
    create_primitive("Gear_ScissorLo", "cube", size=1.0, location=(0, -0.22, 1.22), rotation=(-0.65, 0, 0), scale=(0.08, 0.36, 0.08), parent=root, mat=m_hull)

    # 200 PSI Inspection Dial
    create_primitive("Gear_GaugeBody", "cylinder", size=0.22, location=(-0.18, -0.18, 1.65), rotation=(1.2, 0, -0.4), scale=(1.0, 1.0, 0.06), parent=root, mat=m_dark)
    create_primitive("Gear_GaugeFace", "cylinder", size=0.18, location=(-0.19, -0.20, 1.65), rotation=(1.2, 0, -0.4), scale=(1.0, 1.0, 0.02), parent=root, mat=m_cream)
    needle = create_primitive("Gear_GaugeNeedle", "cube", size=0.08, location=(-0.20, -0.21, 1.65), rotation=(1.2, 0, 0.5), scale=(0.02, 0.08, 0.02), parent=root, mat=m_red)

    return {"root": root, "anim_parts": {"bogie": bogie, "piston": piston, "wheels": wheels, "needle": needle}}
