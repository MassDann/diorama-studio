import bpy
import math
from ..common import token_mat

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Deterministic low-poly starfield (<=500 tris) using Style Bible emissive tokens."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_STARFIELD"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_warm = token_mat("emissive_warm")
    m_cyan = token_mat("emissive_cyan")

    stars = []
    # 24 icospheres (20 tris each = 480 tris <= 500 background budget), golden-ratio distribution
    for i in range(24):
        sx = -26.0 + (((i * 223 + 41) % 520) / 520.0) * 52.0
        sy = 8.0 + (((i * 139 + 19) % 170) / 170.0) * 17.0
        sz = -16.0 + (((i * 313 + 73) % 360) / 360.0) * 36.0
        r = 0.10 + (i % 4) * 0.04
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=(sx, sy, sz))
        st = bpy.context.active_object
        st.name = f"Star_{i:02d}"
        st.parent = root
        st.data.materials.append(m_cyan if i % 5 == 0 else m_warm)
        stars.append(st)

    return {"root": root, "anim_parts": {"stars": stars}}
