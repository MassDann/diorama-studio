import bpy
import math
from ..common import token_mat, create_primitive, add_ink_outline

def _add_tire_wheel(root, center_z=0.52, prefix="Tire"):
    """Helper building a high-detail ToonLit 30-ply torus tire + tread ribs + stepped alloy rim + dark lugs + gold thermal plugs + brake assembly."""
    m_rubber = token_mat("rubber_tire", roughness=0.88)
    m_dark = token_mat("metal_dark")
    m_alloy = token_mat("metal_chrome")
    m_hull = token_mat("metal_hull")
    m_red = token_mat("livery_red")
    m_gold = token_mat("livery_gold")
    wheel_rot = (0, 1.5708, 0)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.38, minor_radius=0.145,
        major_segments=48, minor_segments=20,
        location=(0, 0, center_z), rotation=wheel_rot
    )
    tire = bpy.context.active_object
    tire.name = f"{prefix}_Body"
    tire.parent = root
    tire.data.materials.append(m_rubber)
    bpy.ops.object.shade_smooth()
    add_ink_outline(tire, thickness=0.005)

    # Raised circumferential tread ribs cleanly seated at outer 0.525m radius
    for gx in [-0.068, -0.022, 0.022, 0.068]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.514, minor_radius=0.012,
            major_segments=48, minor_segments=10,
            location=(gx, 0, center_z), rotation=wheel_rot
        )
        rib = bpy.context.active_object
        rib.name = f"{prefix}_Rib_{gx}"
        rib.parent = root
        rib.data.materials.append(m_dark)
        bpy.ops.object.shade_smooth()

    # Sidewall shoulder accent rings so front/3-4 angles clearly show tire width & rim separation
    for sx in [-0.125, 0.125]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.285, minor_radius=0.018,
            major_segments=40, minor_segments=10,
            location=(sx, 0, center_z), rotation=wheel_rot
        )
        sw = bpy.context.active_object
        sw.name = f"{prefix}_SideRing_{sx}"
        sw.parent = root
        sw.data.materials.append(m_dark)
        bpy.ops.object.shade_smooth()

    # Recessed stepped alloy rim + outer metallic lip + 6 ventilated cooling ribs
    create_primitive(f"{prefix}_Rim", "cylinder", size=0.50, location=(0, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.36), parent=root, mat=m_hull)
    for rx in [-0.132, 0.132]:
        create_primitive(f"{prefix}_Flange_{rx}", "cylinder", size=0.53, location=(rx, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.032), parent=root, mat=m_alloy, outline=0.004)

    fx = -0.148
    create_primitive(f"{prefix}_Hub", "cylinder", size=0.23, location=(fx, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.055), parent=root, mat=m_alloy, outline=0.004)
    create_primitive(f"{prefix}_AxleNut", "cylinder", size=0.105, location=(fx - 0.022, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.045), parent=root, mat=m_dark, outline=0.003)

    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0)
        create_primitive(f"{prefix}_Spoke_{i}", "cube", size=1.0, location=(fx + 0.006, 0.16 * math.cos(ang), center_z + 0.16 * math.sin(ang)), rotation=(ang, 0, 0), scale=(0.025, 0.14, 0.032), parent=root, mat=m_alloy)

    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0)
        create_primitive(f"{prefix}_Lug_{i}", "cylinder", size=0.038, location=(fx - 0.015, 0.17 * math.cos(ang), center_z + 0.17 * math.sin(ang)), rotation=wheel_rot, scale=(1.0, 1.0, 0.034), parent=root, mat=m_dark)

    # 3 Brass Fusible Thermal Plugs (anti-burst valve detail)
    for i in range(3):
        ang = i * (2.0 * math.pi / 3.0) + 0.4
        create_primitive(f"{prefix}_ThermalPlug_{i}", "cylinder", size=0.048, location=(fx - 0.018, 0.215 * math.cos(ang), center_z + 0.215 * math.sin(ang)), rotation=wheel_rot, scale=(1.0, 1.0, 0.042), parent=root, mat=m_gold, outline=0.003)

    # Slotted Brake Rotor + Bold Hydraulic Red Caliper (visible clearly on brake side & rim arch)
    rotor = create_primitive(f"{prefix}_BrakeRotor", "cylinder", size=0.56, location=(0.165, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.045), parent=root, mat=m_alloy, outline=0.004)
    caliper = create_primitive(f"{prefix}_Caliper", "cube", size=0.24, location=(0.175, 0.02, center_z + 0.22), scale=(0.38, 0.80, 0.42), parent=root, mat=m_red, bevel=0.015, outline=0.004)
    return {"tire": tire, "rotor": rotor, "caliper": caliper}

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """High-detail ToonLit aircraft tire assembly with optional cutaway internal belt/ply reveal."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_AIRCRAFT_TIRE"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    parts = _add_tire_wheel(root, center_z=0.525, prefix="Tire")
    if kwargs.get("chocks", True):
        m_chock = token_mat("livery_gold")
        m_dark = token_mat("metal_dark")
        m_red = token_mat("livery_red")
        # Yellow aviation wheel chocks + rear maintenance axle jack stand so standalone wheel never balances by magic
        for sy, tag in [(-0.41, "Front"), (0.41, "Rear")]:
            create_primitive(f"Tire_Chock_{tag}", "cube", size=1.0, location=(0.0, sy, 0.065), rotation=(0.35 if sy < 0 else -0.35, 0, 0), scale=(0.34, 0.16, 0.13), parent=root, mat=m_chock, bevel=0.015, outline=0.004)
            create_primitive(f"Tire_ChockGrip_{tag}", "cube", size=1.0, location=(0.0, sy + (-0.07 if sy < 0 else 0.07), 0.08), scale=(0.14, 0.04, 0.04), parent=root, mat=m_dark)
        create_primitive("Tire_JackBase", "cylinder", size=1.0, location=(0.24, 0.0, 0.04), scale=(0.34, 0.34, 0.08), parent=root, mat=m_red, outline=0.004)
        create_primitive("Tire_JackPost", "cylinder", size=1.0, location=(0.24, 0.0, 0.28), scale=(0.09, 0.09, 0.48), parent=root, mat=m_dark, outline=0.004)
        create_primitive("Tire_JackAxle", "cylinder", size=1.0, location=(0.12, 0.0, 0.525), rotation=(0, 1.5708, 0), scale=(0.11, 0.11, 0.28), parent=root, mat=token_mat("metal_hull"), outline=0.004)
    if kwargs.get("cutaway"):
        m_steel = token_mat("livery_gold")
        m_nylon = token_mat("emissive_cyan")
        m_bead = token_mat("metal_chrome")
        wheel_rot = (0, 1.5708, 0)
        parts["ply_steel"] = create_primitive("Tire_Ply_SteelBelt", "cylinder", size=0.78, location=(-0.22, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_steel)
        parts["ply_nylon"] = create_primitive("Tire_Ply_NylonCasing", "cylinder", size=0.68, location=(-0.25, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_nylon)
        parts["ply_bead"] = create_primitive("Tire_BeadCore", "cylinder", size=0.56, location=(-0.28, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_bead)
    return {"root": root, "anim_parts": parts}
