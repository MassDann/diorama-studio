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

    # Oleo-Pneumatic Chrome Shock Piston + Upper Main Strut + Collar Rings
    piston = create_primitive("Gear_OleoPiston", "cylinder", size=1.0, location=(0, 0, 1.02), scale=(0.15, 0.15, 0.88), parent=root, mat=m_chrome, outline=0.004)
    create_primitive("Gear_UpperStrut", "cylinder", size=1.0, location=(0, 0, 1.82), scale=(0.24, 0.24, 1.15), parent=root, mat=m_hull, outline=0.005)
    create_primitive("Gear_CollarLower", "cylinder", size=1.0, location=(0, 0, 1.28), scale=(0.28, 0.28, 0.08), parent=root, mat=m_dark, outline=0.004)
    create_primitive("Gear_CollarUpper", "cylinder", size=1.0, location=(0, 0, 2.15), scale=(0.29, 0.29, 0.09), parent=root, mat=m_dark, outline=0.004)
    create_primitive("Gear_DragBrace", "cylinder", size=1.0, location=(0, 0.38, 1.85), rotation=(0.55, 0, 0), scale=(0.10, 0.10, 1.05), parent=root, mat=m_hull, outline=0.004)

    # Hydraulic Brake Lines + Taxi Light Pod on Front Strut
    m_gold = token_mat("livery_gold")
    m_warm = token_mat("emissive_warm")
    for sx in (-0.11, 0.11):
        create_primitive(f"Gear_HydLine_{sx}", "cylinder", size=1.0, location=(sx, -0.10, 1.45), scale=(0.022, 0.022, 1.20), parent=root, mat=m_gold)
    create_primitive("Gear_TaxiLightHousing", "cylinder", size=1.0, location=(0, -0.15, 1.98), rotation=(1.5708, 0, 0), scale=(0.14, 0.14, 0.10), parent=root, mat=m_dark, outline=0.004)
    create_primitive("Gear_TaxiLightLens", "cylinder", size=1.0, location=(0, -0.20, 1.98), rotation=(1.5708, 0, 0), scale=(0.11, 0.11, 0.03), parent=root, mat=m_warm)

    # Scissor Torque Links
    create_primitive("Gear_ScissorUp", "cube", size=1.0, location=(0, -0.22, 1.48), rotation=(0.65, 0, 0), scale=(0.08, 0.36, 0.08), parent=root, mat=m_hull, bevel=0.01, outline=0.004)
    create_primitive("Gear_ScissorLo", "cube", size=1.0, location=(0, -0.22, 1.22), rotation=(-0.65, 0, 0), scale=(0.08, 0.36, 0.08), parent=root, mat=m_hull, bevel=0.01, outline=0.004)

    # Attached Aircraft Belly / Fuselage & Open Wheel-Well Bay overhead (so landing gear never floats alone!)
    if kwargs.get("attached_airframe", True):
        m_white = token_mat("aircraft_white")
        m_navy = token_mat("livery_navy")
        m_lred = token_mat("livery_red")
        # Aircraft underside belly / wing-root box above strut (z = 2.42 .. 3.55m)
        create_primitive("Gear_AirframeBelly", "cylinder", size=1.0, location=(0, 0.10, 3.12), rotation=(1.5708, 0, 0), scale=(2.85, 1.38, 3.60), parent=root, mat=m_white, outline=0.005)
        create_primitive("Gear_AirframeWingStub", "cube", size=1.0, location=(0, 0.15, 2.76), scale=(4.60, 2.20, 0.36), parent=root, mat=m_white, bevel=0.06, outline=0.004)
        create_primitive("Gear_BellyStripe", "cube", size=1.0, location=(0, 0.12, 2.94), scale=(4.64, 1.65, 0.10), parent=root, mat=m_navy)
        # Recessed Wheel-Well Bay + Retraction Actuator + Open Hinged Bay Doors
        create_primitive("Gear_WheelBay", "cube", size=1.0, location=(0, 0.05, 2.52), scale=(1.15, 1.35, 0.24), parent=root, mat=m_dark)
        create_primitive("Gear_RetractActuator", "cylinder", size=1.0, location=(0.24, 0.18, 2.28), rotation=(0.42, -0.35, 0), scale=(0.075, 0.075, 0.72), parent=root, mat=m_chrome)
        for sx, rot_y in [("L", -1.28), ("R", 1.28)]:
            dx = -0.62 if sx == "L" else 0.62
            create_primitive(f"Gear_BayDoor_{sx}", "cube", size=1.0, location=(dx, 0.0, 2.24), rotation=(0, rot_y, 0), scale=(0.56, 1.18, 0.055), parent=root, mat=m_white, bevel=0.01, outline=0.004)
            create_primitive(f"Gear_BayDoorEdge_{sx}", "cube", size=1.0, location=(dx, -0.59, 2.24), rotation=(0, rot_y, 0), scale=(0.56, 0.03, 0.065), parent=root, mat=m_lred)

    # 200 PSI Inspection Dial
    create_primitive("Gear_GaugeBody", "cylinder", size=0.22, location=(-0.18, -0.18, 1.65), rotation=(1.2, 0, -0.4), scale=(1.0, 1.0, 0.06), parent=root, mat=m_dark)
    create_primitive("Gear_GaugeFace", "cylinder", size=0.18, location=(-0.19, -0.20, 1.65), rotation=(1.2, 0, -0.4), scale=(1.0, 1.0, 0.02), parent=root, mat=m_cream)
    needle = create_primitive("Gear_GaugeNeedle", "cube", size=0.08, location=(-0.20, -0.21, 1.65), rotation=(1.2, 0, 0.5), scale=(0.02, 0.08, 0.02), parent=root, mat=m_red)

    return {"root": root, "anim_parts": {"bogie": bogie, "piston": piston, "wheels": wheels, "needle": needle}}
