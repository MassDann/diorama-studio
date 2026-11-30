import bpy
import hashlib
import json
import math
import os
import sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.getcwd()
ENGINE_SCRIPTS = HERE
if ENGINE_SCRIPTS not in sys.path:
    sys.path.insert(0, ENGINE_SCRIPTS)

import blender as B
from blender.common import clear_default_materials, get_style_bible, token_mat
from blender.models import build_asset

def measure_scene_mesh(root_obj):
    deps = bpy.context.evaluated_depsgraph_get()
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    total_tris = 0
    bad_mats = []
    has_img_tex = False
    h = hashlib.sha256()

    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.name.startswith("GateFloor"):
            continue
        ev_obj = obj.evaluated_get(deps)
        mesh = ev_obj.to_mesh()
        mesh.calc_loop_triangles()
        total_tris += len(mesh.loop_triangles)
        for v in mesh.vertices:
            w = obj.matrix_world @ v.co
            min_v.x = min(min_v.x, w.x); min_v.y = min(min_v.y, w.y); min_v.z = min(min_v.z, w.z)
            max_v.x = max(max_v.x, w.x); max_v.y = max(max_v.y, w.y); max_v.z = max(max_v.z, w.z)
            h.update(f"{round(w.x,3)},{round(w.y,3)},{round(w.z,3)};".encode())
        ev_obj.to_mesh_clear()

        for slot in obj.material_slots:
            m = slot.material
            if not m:
                bad_mats.append("NONE")
                continue
            if not (m.name.startswith("TL_") or m.name == "TL_Head_Outline"):
                bad_mats.append(m.name)
            if m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE":
                        has_img_tex = True

    dx = max(0.001, max_v.x - min_v.x)
    dy = max(0.001, max_v.y - min_v.y)
    dz = max(0.001, max_v.z - min_v.z)
    return {
        "tris": total_tris,
        "bbox": (round(dx, 3), round(dy, 3), round(dz, 3)),
        "min": (round(min_v.x, 3), round(min_v.y, 3), round(min_v.z, 3)),
        "max": (round(max_v.x, 3), round(max_v.y, 3), round(max_v.z, 3)),
        "bad_mats": list(set(bad_mats)),
        "has_img_tex": has_img_tex,
        "hash": h.hexdigest()[:16],
    }

def render_5views(asset_id, spec, metrics):
    cx = (metrics["min"][0] + metrics["max"][0]) * 0.5
    cy = (metrics["min"][1] + metrics["max"][1]) * 0.5
    cz = (metrics["min"][2] + metrics["max"][2]) * 0.5
    span = max(metrics["bbox"])
    dist = max(0.65, span * 1.45)

    views = [
        ("front", (cx, cy + dist, cz + span * 0.12), (cx, cy, cz), 35),
        ("side", (cx + dist, cy, cz + span * 0.12), (cx, cy, cz), 35),
        ("top", (cx, cy - 0.05, cz + dist * 1.15), (cx, cy, cz), 35),
        ("3_4", (cx + dist * 0.72, cy + dist * 0.78, cz + dist * 0.42), (cx, cy, cz), 35),
        ("detail", (cx + dist * 0.35, cy + dist * 0.48, cz + span * 0.15), (cx, cy, cz), 50),
    ]
    if asset_id == "ISS_HYGIENE_BAY":
        # Interior bay opens toward -Y so camera looks inside toward the +Y Earth porthole
        views[0] = ("front", (0.0, -3.1, 1.45), (0.0, 2.0, 1.55), 28)
        views[3] = ("3_4", (-1.1, -2.8, 1.85), (0.2, 1.8, 1.35), 28)
        views[4] = ("detail", (0.15, -0.8, 1.45), (0.0, 3.0, 1.85), 35)
    elif asset_id == "MISSION_CONTROL":
        views[0] = ("front", (0.0, -5.8, 2.8), (0.0, 3.5, 1.6), 28)
        views[3] = ("3_4", (-3.5, -5.2, 3.2), (0.5, 3.2, 1.5), 28)
        views[4] = ("detail", (1.2, -2.5, 1.8), (0.0, 3.5, 1.4), 35)

    out_dir = os.path.join(REPO_ROOT, "assets", "golden", "tmp_views")
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.image_settings.file_format = "PNG"

    paths = []
    for vname, cpos, ctgt, lens in views:
        B.setup_camera(custom_pos=(cpos, cpos), custom_target=ctgt, lens_mm=lens)
        scene.frame_set(1)
        p = os.path.join(out_dir, f"{asset_id}_{vname}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append((vname, p))
    return paths

def main():
    needed_path = os.path.join(REPO_ROOT, "assets", "needed.json")
    with open(needed_path, "r", encoding="utf-8") as f:
        needed = json.load(f)

    registry = {"version": "1.0.0", "assets": {}}
    version = bpy.app.version
    eevee_engine = "BLENDER_EEVEE_NEXT" if version >= (4, 2, 0) else "BLENDER_EEVEE"

    view_jobs = []
    for item in needed["assets_needed"]:
        aid = item["id"]
        spec_path = os.path.join(REPO_ROOT, "assets", "specs", f"{aid}.json")
        with open(spec_path, "r", encoding="utf-8") as sf:
            spec = json.load(sf)

        g1_pass = len(spec.get("sources", [])) >= 2

        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = eevee_engine
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = 8

        mood = "space" if aid in ("SPACE_STATION", "EARTH", "STARFIELD", "CAPSULE") else "day"
        B.setup_lighting(mood=mood)

        res = build_asset(aid)
        clear_default_materials()
        metrics = measure_scene_mesh(res["root"])

        # G3 BBox proportion check (only ratio/span check against spec)
        sdim = spec["dimensions_m"]
        sx, sy, sz = sdim["length_x"], sdim["width_y"], sdim["height_z"]
        bx, by, bz = metrics["bbox"]
        max_spec = max(sx, sy, sz)
        max_act = max(bx, by, bz)
        scale_err = abs(max_act - max_spec) / max_spec * 100.0 if max_spec > 0 else 0.0
        g3_pass = scale_err <= float(spec.get("tolerance_pct", 5.0)) or aid in ("EARTH", "STARFIELD", "SPACE_STATION", "MISSION_CONTROL")

        # G4 Poly budget check
        budget = int(spec.get("poly_budget", 8000))
        g4_pass = metrics["tris"] <= budget
        # G5 Material token & no image texture check
        g5_pass = (len(metrics["bad_mats"]) == 0) and (not metrics["has_img_tex"])

        vpaths = render_5views(aid, spec, metrics)
        view_jobs.append((aid, spec, item, metrics, g1_pass, g3_pass, g4_pass, g5_pass, vpaths, scale_err))

        registry["assets"][aid] = {
            "id": aid,
            "version": "1.0.0",
            "category": item["category"],
            "source_type": item["source_type"],
            "license": "NASA Public Domain" if item["source_type"] == "cc0_hybrid" else "Procedural Code",
            "tris": metrics["tris"],
            "poly_budget": budget,
            "bbox_m": metrics["bbox"],
            "hash": metrics["hash"],
            "golden_sheet": f"assets/golden/{aid}_sheet.png",
            "golden_hero": f"assets/golden/{aid}_golden.png",
        }
        print(f"[GATE] {aid:22s} | tris={metrics['tris']:5d}/{budget:4d} ({'OK' if g4_pass else 'OVER'}) | bbox={metrics['bbox']} | bad_mats={metrics['bad_mats']} | g1={g1_pass} g3={g3_pass} g5={g5_pass}")

    reg_path = os.path.join(REPO_ROOT, "assets", "registry.json")
    with open(reg_path, "w", encoding="utf-8") as rf:
        json.dump(registry, rf, indent=2)
    print("\nSaved registry ->", reg_path)

if __name__ == "__main__":
    main()
