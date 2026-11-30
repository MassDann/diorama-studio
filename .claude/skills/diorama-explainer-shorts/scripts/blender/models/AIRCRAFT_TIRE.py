import bpy
import math
from ..common import token_mat, create_primitive

def _add_tire_wheel(root, center_z=0.52, prefix="Tire"):
    """Helper building a stylized 30-ply torus tire + alloy rim + lug nuts + 3 brass fusible thermal plugs."""
    m_rubber = token_mat("rubber_tire", roughness=0.88)
    m_dark = token_mat("metal_dark")
    m_alloy = token_mat("metal_chrome")
    m_hull = token_mat("metal_hull")
    m_red = token_mat("livery_red")
    m_gold = token_mat("livery_gold")
    wheel_rot = (0, 1.5708, 0)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.38, minor_radius=0.145,
        major_segments=24, minor_segments=12,
        location=(0, 0, center_z), rotation=wheel_rot
    )
    tire = bpy.context.active_object
    tire.name = f"{prefix}_Body"
    tire.parent = root
    tire.data.materials.append(m_rubber)
    bpy.ops.object.shade_smooth()

    for gx in [-0.075, -0.025, 0.025, 0.075]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.38, minor_radius=0.150,
            major_segments=24, minor_segments=8,
            location=(gx, 0, center_z), rotation=wheel_rot
        )
        rib = bpy.context.active_object
        rib.name = f"{prefix}_Rib_{gx}"
        rib.parent = root
        rib.data.materials.append(m_dark)

    create_primitive(f"{prefix}_Rim", "cylinder", size=0.50, location=(0, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.42), parent=root, mat=m_alloy)
    for rx in [-0.13, 0.13]:
        create_primitive(f"{prefix}_Flange_{rx}", "cylinder", size=0.52, location=(rx, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.03), parent=root, mat=m_hull)

    fx = -0.15
    create_primitive(f"{prefix}_Hub", "cylinder", size=0.22, location=(fx, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.05), parent=root, mat=m_alloy)
    create_primitive(f"{prefix}_AxleNut", "cylinder", size=0.10, location=(fx - 0.02, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_dark)

    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0)
        create_primitive(f"{prefix}_Lug_{i}", "cylinder", size=0.036, location=(fx - 0.01, 0.17 * math.cos(ang), center_z + 0.17 * math.sin(ang)), rotation=wheel_rot, scale=(1.0, 1.0, 0.03), parent=root, mat=m_alloy)

    # 3 Brass Fusible Thermal Plugs (anti-burst valve detail)
    for i in range(3):
        ang = i * (2.0 * math.pi / 3.0) + 0.4
        create_primitive(f"{prefix}_ThermalPlug_{i}", "cylinder", size=0.044, location=(fx - 0.015, 0.21 * math.cos(ang), center_z + 0.21 * math.sin(ang)), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_gold)

    # Brake disc & red caliper behind rim
    rotor = create_primitive(f"{prefix}_BrakeRotor", "cylinder", size=0.56, location=(0.16, 0, center_z), rotation=wheel_rot, scale=(1.0, 1.0, 0.045), parent=root, mat=m_hull)
    caliper = create_primitive(f"{prefix}_Caliper", "cube", size=0.24, location=(0.18, 0.04, center_z + 0.22), scale=(0.35, 0.75, 0.40), parent=root, mat=m_red, bevel=0.01)
    return {"tire": tire, "rotor": rotor, "caliper": caliper}

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """High-detail ToonLit aircraft tire assembly with optional cutaway internal belt/ply reveal."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_AIRCRAFT_TIRE"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    parts = _add_tire_wheel(root, center_z=0.525, prefix="Tire")
    if kwargs.get("cutaway"):
        m_steel = token_mat("livery_gold")
        m_nylon = token_mat("emissive_cyan")
        m_bead = token_mat("metal_chrome")
        wheel_rot = (0, 1.5708, 0)
        parts["ply_steel"] = create_primitive("Tire_Ply_SteelBelt", "cylinder", size=0.78, location=(-0.22, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_steel)
        parts["ply_nylon"] = create_primitive("Tire_Ply_NylonCasing", "cylinder", size=0.68, location=(-0.25, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_nylon)
        parts["ply_bead"] = create_primitive("Tire_BeadCore", "cylinder", size=0.56, location=(-0.28, 0, 0.525), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=m_bead)
    return {"root": root, "anim_parts": parts}
