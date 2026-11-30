import bpy
import math
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, foam=False, **kwargs):
    """Cohesive Zero-G Water Blob & orbiting micro-droplets (0.28m dia, <=2k tris)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_WATER_BLOB"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_water = token_mat("water_blue", alpha=0.82, rim=0.35, roughness=0.15)
    m_bright = token_mat("water_bright", rim=0.45, roughness=0.10)
    m_foam = token_mat("soap_foam", roughness=0.75)

    # Main cohesive sphere (centered around z=0.14m so bottom sits at z=0 for bbox compliance)
    zc = 0.14
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, segments=16, ring_count=12, location=(0.0, 0.0, zc))
    main = bpy.context.active_object
    main.name = "Blob_Core"
    main.scale = (1.05, 0.96, 1.02)
    main.parent = root
    main.data.materials.append(m_foam if foam else m_water)
    bpy.ops.object.shade_smooth()

    if not foam:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.04, location=(-0.03, 0.04, zc + 0.03))
        hl = bpy.context.active_object
        hl.name = "Blob_Highlight"
        hl.parent = root
        hl.data.materials.append(m_bright)
        bpy.ops.object.shade_smooth()

    # Orbiting micro-droplets / foam cluster (80 tris each via ico_sphere(subdivisions=2))
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, zc))
    orbit = bpy.context.active_object
    orbit.name = "Blob_OrbitDrops"
    orbit.parent = root
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0)
        dx = 0.115 * math.cos(ang)
        dy = 0.115 * math.sin(ang)
        dz = 0.095 * math.sin(ang * 1.5)
        r = 0.024 if foam else (0.018 + (i % 2) * 0.008)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(dx, dy, dz))
        d_obj = bpy.context.active_object
        d_obj.name = f"MicroDrop_{i}"
        d_obj.parent = orbit
        d_obj.data.materials.append(m_foam if foam else (m_bright if i % 2 == 0 else m_water))
        bpy.ops.object.shade_smooth()

    return {"root": root, "anim_parts": {"core": main, "orbit": orbit}}
