import bpy
import os
from mathutils import Vector
from ..common import token_mat, create_primitive

def _repo_root():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", "..", "..", "..", ".."))

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Import NASA Public Domain JSC Mission Control Room GLB, decimate <=8k polys, remap to ToonLit."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_MISSION_CONTROL"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    glb_path = os.path.join(_repo_root(), "assets", "cc0_raw", "JSC Mission Control Room.glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    imported = [o for o in bpy.data.objects if o not in before]

    m_teal = token_mat("iss_rack_teal")
    m_tan = token_mat("iss_panel_tan")
    m_dark = token_mat("metal_dark")
    m_slate = token_mat("iss_floor_slate")
    m_wall = token_mat("iss_wall_cream")
    m_cream = token_mat("anchor_cream_1")
    m_navy = token_mat("livery_navy")
    m_cyan = token_mat("emissive_cyan")
    m_wall_scr = token_mat("anchor_dark_teal", mat_name="TL_MC_WallBoard", rim=0.08)
    m_green = token_mat("emissive_green")
    m_warm = token_mat("emissive_warm")

    def pick_mat(mname):
        k = mname.split(".")[0].lower()
        if "wall_screen" in k or "projector" in k or k == "screen":
            return m_wall_scr
        if "crstation" in k or "cabnet" in k or "mid" in k or "right" in k:
            return m_teal
        if "screens" in k:
            return m_green
        if "lights" in k:
            return m_warm
        if "floor" in k:
            return m_slate
        if "ceiling" in k:
            return m_dark
        if "wall" in k:
            return m_wall
        if "desk" in k:
            return m_tan
        if "namepl" in k:
            return m_cream
        if "keyboard" in k or "edge" in k:
            return m_dark
        if "picture" in k:
            return m_navy
        return m_teal

    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for o in imported:
        if o.type == "MESH":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                min_v.x = min(min_v.x, w.x); min_v.y = min(min_v.y, w.y); min_v.z = min(min_v.z, w.z)
                max_v.x = max(max_v.x, w.x); max_v.y = max(max_v.y, w.y); max_v.z = max(max_v.z, w.z)

    cx = (min_v.x + max_v.x) * 0.5
    cy = (min_v.y + max_v.y) * 0.5
    cz = min_v.z  # ground contact z=0

    # Normalize room width/depth cleanly around 14m x 14m diorama footprint
    sx = 14.0 / max(0.1, max_v.x - min_v.x)
    sy = 14.0 / max(0.1, max_v.y - min_v.y)
    sz = 4.8 / max(0.1, max_v.z - min_v.z)

    for o in imported:
        if o.type == "MESH":
            # Strip ceiling / wall_top only (keep room back/side walls intact so sky never bleeds inside!)
            drop_slots = {
                idx for idx, slot in enumerate(o.material_slots)
                if slot.material and any(k in slot.material.name.lower() for k in ("ceiling", "wall_top"))
            }
            if drop_slots:
                import bmesh
                bm = bmesh.new()
                bm.from_mesh(o.data)
                to_del = [f for f in bm.faces if f.material_index in drop_slots]
                if to_del:
                    bmesh.ops.delete(bm, geom=to_del, context="FACES")
                    bm.to_mesh(o.data)
                bm.free()
            for idx, slot in enumerate(o.material_slots):
                orig = slot.material.name if slot.material else ""
                o.material_slots[idx].material = pick_mat(orig)
            if len(o.data.polygons) > 300:
                dec = o.modifiers.new(name="BudgetDecimate", type="DECIMATE")
                dec.ratio = 0.48
        if o.parent is None:
            o.parent = root
            o.location = ((o.location.x - cx) * sx, (o.location.y - cy) * sy, (o.location.z - cz) * sz)
            o.scale = (o.scale.x * sx, o.scale.y * sy, o.scale.z * sz)

    # Also build clean foreground stylized console desks + dark glass displays (no blown-out neon blocks)
    for row_idx, (ry, rz) in enumerate([(0.0, 0.0), (2.2, 0.28)]):
        for dx in [-1.8, 1.8]:
            create_primitive(f"MCC_HeroDesk_{row_idx}_{dx}", "cube", size=1.0, location=(dx, ry, rz + 0.45), scale=(2.2, 0.85, 0.90), parent=root, mat=m_teal, bevel=0.02)
            create_primitive(f"MCC_HeroTop_{row_idx}_{dx}", "cube", size=1.0, location=(dx, ry - 0.12, rz + 0.91), scale=(2.25, 0.65, 0.05), parent=root, mat=m_tan)
            for mx in [-0.55, 0.55]:
                create_primitive(f"MCC_MonBezel_{row_idx}_{dx}_{mx}", "cube", size=1.0, location=(dx + mx, ry + 0.15, rz + 1.18), rotation=(0.18, 0, 0), scale=(0.68, 0.07, 0.44), parent=root, mat=m_dark)
                create_primitive(f"MCC_Mon_{row_idx}_{dx}_{mx}", "cube", size=1.0, location=(dx + mx, ry + 0.125, rz + 1.18), rotation=(0.18, 0, 0), scale=(0.58, 0.04, 0.34), parent=root, mat=m_wall_scr)
                create_primitive(f"MCC_MonBar_{row_idx}_{dx}_{mx}", "cube", size=1.0, location=(dx + mx - 0.08, ry + 0.098, rz + 1.24), rotation=(0.18, 0, 0), scale=(0.34, 0.015, 0.045), parent=root, mat=m_cyan if row_idx == 0 else m_green)

    # Dark telemetry projection board on front wall with sleek thin orbital arc & Earth disc
    map_bg = create_primitive("MCC_MapWall", "cube", size=1.0, location=(0.0, 5.2, 2.75), scale=(8.2, 0.14, 2.65), parent=root, mat=m_navy)
    create_primitive("MCC_MapScreen", "cube", size=1.0, location=(0.0, 5.12, 2.75), scale=(7.6, 0.05, 2.15), parent=root, mat=m_wall_scr)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.35, minor_radius=0.032, major_segments=32, minor_segments=8, location=(-0.3, 5.08, 2.68), rotation=(1.5708, 0.18, 0.0))
    arc_obj = bpy.context.active_object
    arc_obj.name = "MCC_OrbitArc"
    arc_obj.scale = (1.35, 0.45, 1.0)
    arc_obj.parent = root
    arc_obj.data.materials.append(m_cyan)
    create_primitive("MCC_MapPlanet", "sphere", size=0.38, location=(-0.3, 5.07, 2.68), scale=(1.0, 0.25, 1.0), parent=root, mat=token_mat("water_blue"))
    create_primitive("MCC_TelemetryDot", "sphere", size=0.11, location=(1.1, 5.06, 2.98), scale=(1.0, 0.4, 1.0), parent=root, mat=m_warm)
    for bx, bw, bz, bm in [(-2.6, 1.2, 3.35, m_green), (-2.6, 0.9, 3.12, m_cyan), (2.5, 1.3, 3.35, m_cyan), (2.5, 0.85, 3.12, m_warm)]:
        create_primitive(f"MCC_HUD_{bx}_{bz}", "cube", size=1.0, location=(bx, 5.07, bz), scale=(bw, 0.03, 0.075), parent=root, mat=bm)

    return {"root": root, "anim_parts": {"map": map_bg}}
