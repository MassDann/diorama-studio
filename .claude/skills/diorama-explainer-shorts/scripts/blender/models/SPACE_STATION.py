import bpy
import os
from mathutils import Vector
from ..common import token_mat

def _repo_root():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", "..", "..", "..", ".."))

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Import NASA Public Domain ISS (A) GLB, remap to ToonLit tokens, normalize to 109m span."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_SPACE_STATION"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    glb_path = os.path.join(_repo_root(), "assets", "cc0_raw", "International Space Station (ISS) (A).glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    imported = [o for o in bpy.data.objects if o not in before]

    mat_map = {
        "Brown": token_mat("gold_foil"),
        "ISSDarkMetal": token_mat("metal_dark"),
        "ISSGray2": token_mat("metal_hull"),
        "ISSMetal1": token_mat("metal_chrome"),
        "ISSSolarPanels": token_mat("solar_panel_blue"),
        "ISSWhiteMetal": token_mat("iss_wall_cream"),
    }
    fallback_mat = token_mat("iss_wall_cream")

    # Compute combined world bbox of imported mesh objects to center and normalize span
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    mesh_objs = [o for o in imported if o.type == "MESH"]
    for o in mesh_objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            min_v.x = min(min_v.x, w.x); min_v.y = min(min_v.y, w.y); min_v.z = min(min_v.z, w.z)
            max_v.x = max(max_v.x, w.x); max_v.y = max(max_v.y, w.y); max_v.z = max(max_v.z, w.z)

    center = (min_v + max_v) * 0.5
    span_x = max(0.01, max_v.x - min_v.x)
    norm_s = 109.0 / span_x  # Official NASA 109m end-to-end truss/solar span

    for o in imported:
        if o.type == "MESH":
            # Remap every material slot purely to ToonLit tokens
            for idx, slot in enumerate(o.material_slots):
                orig = slot.material.name if slot.material else ""
                base_k = orig.split(".")[0]
                o.material_slots[idx].material = mat_map.get(base_k, fallback_mat)
            o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
        if o.parent is None:
            o.parent = root
            o.location = ((o.location.x - center.x) * norm_s, (o.location.y - center.y) * norm_s, (o.location.z - center.z) * norm_s)
            o.scale = (o.scale.x * norm_s, o.scale.y * norm_s, o.scale.z * norm_s)

    return {"root": root, "anim_parts": {"station": root}}
