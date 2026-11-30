import bpy
import math
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Crew Dragon-class Capsule + Trunk (4.0m dia x 8.1m length along +Y forward, 4.0m H)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_CAPSULE"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_white = token_mat("aircraft_white")
    m_dark = token_mat("metal_dark")
    m_glass = token_mat("glass_dark")
    m_navy = token_mat("livery_navy")
    m_red = token_mat("livery_red")
    m_solar = token_mat("solar_panel_blue")
    m_gold = token_mat("livery_gold")

    # Oriented +Y forward, centered horizontally, base z=0..4.0m (center Z=2.0m)
    zc = 2.0
    # 1. Pressurized Conical Capsule (y = 0.05 .. +3.35m)
    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=2.0, radius2=0.85, depth=3.2, location=(0.0, 1.65, zc), rotation=(-1.5708, 0, 0))
    cap = bpy.context.active_object
    cap.name = "Capsule_Body"
    cap.parent = root
    cap.data.materials.append(m_white)
    bpy.ops.object.shade_smooth()

    # 2. Hinged Nosecone Cap (y = +3.25 .. +4.05m)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, segments=20, ring_count=12, location=(0.0, 3.25, zc))
    nose = bpy.context.active_object
    nose.name = "Capsule_NoseCap"
    nose.scale = (1.0, 0.95, 1.0)
    nose.parent = root
    nose.data.materials.append(m_dark)
    bpy.ops.object.shade_smooth()

    # 3. Heatshield Ring at capsule aft
    create_primitive("Capsule_Heatshield", "cylinder", size=1.0, location=(0.0, 0.05, zc), rotation=(1.5708, 0, 0), scale=(4.0, 4.0, 0.25), parent=root, mat=m_dark)

    # 4. Generic Livery Stripes + Tinted Side Windows (no brand logos)
    create_primitive("Capsule_Stripe", "cylinder", size=1.0, location=(0.0, 0.75, zc), rotation=(1.5708, 0, 0), scale=(3.68, 3.68, 0.22), parent=root, mat=m_navy)
    create_primitive("Capsule_RedAccent", "cylinder", size=1.0, location=(0.0, 0.92, zc), rotation=(1.5708, 0, 0), scale=(3.58, 3.58, 0.08), parent=root, mat=m_red)
    for sx in [-1.25, 1.25]:
        create_primitive(f"Capsule_Window_{sx}", "cube", size=1.0, location=(sx, 1.85, zc + 0.55), rotation=(0.35, 0, 0.35 if sx > 0 else -0.35), scale=(0.48, 0.55, 0.22), parent=root, mat=m_glass, bevel=0.03)

    # 5. Unpressurized Cylindrical Trunk (y = -4.05 .. -0.05m -> total Y span = 8.10m)
    create_primitive("Capsule_Trunk", "cylinder", size=1.0, location=(0.0, -2.05, zc), rotation=(1.5708, 0, 0), scale=(3.85, 3.85, 4.0), parent=root, mat=m_white)
    # Solar panels covering top/sides of trunk
    create_primitive("Capsule_Solar", "cylinder", size=1.0, location=(0.0, -2.05, zc + 0.12), rotation=(1.5708, 0, 0), scale=(3.90, 3.70, 3.6), parent=root, mat=m_solar)

    # 6. 4 Aerodynamic Trunk Stabilizer Fins
    for ang_deg in [45, 135, 225, 315]:
        rad = math.radians(ang_deg)
        fx = 1.98 * math.cos(rad)
        fz = zc + 1.98 * math.sin(rad)
        create_primitive(f"Capsule_Fin_{ang_deg}", "cube", size=1.0, location=(fx, -2.15, fz), rotation=(0, -rad + 1.5708, 0), scale=(0.10, 3.6, 0.55), parent=root, mat=m_white)

    # 7. 4 SuperDraco Thruster Pods (around capsule shoulder)
    for ang_deg in [0, 90, 180, 270]:
        rad = math.radians(ang_deg)
        tx = 1.80 * math.cos(rad)
        tz = zc + 1.80 * math.sin(rad)
        create_primitive(f"Capsule_Pod_{ang_deg}", "cube", size=1.0, location=(tx, 0.55, tz), rotation=(0, -rad + 1.5708, 0), scale=(0.36, 0.65, 0.28), parent=root, mat=m_gold, bevel=0.03)

    return {"root": root, "anim_parts": {"nosecap": nose}}
