import bpy
import sys
import os
import json

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = HERE
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import blender as B
import blender.build_scene as BS

def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    sb_path = os.path.abspath(args[0] if len(args) > 0 else r"out/storyboard_v3.json")
    out_dir = os.path.abspath(args[1] if len(args) > 1 else r"out/preview_v3")

    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    shots = BS.adapt_v1_to_v2(sb)
    print(f"Generating 3D preview frames for {len(shots)} shots...")
    os.makedirs(out_dir, exist_ok=True)

    thumb_w, thumb_h = 270, 480
    version = bpy.app.version
    eevee_engine = "BLENDER_EEVEE_NEXT" if version >= (4, 2, 0) else "BLENDER_EEVEE"

    for idx, shot in enumerate(shots, 1):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = eevee_engine
        scene.render.resolution_x = thumb_w
        scene.render.resolution_y = thumb_h
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = 16

        BS.assemble_shot_scene(shot, idx, 30)
        scene.frame_set(15)
        shot_out = os.path.join(out_dir, f"thumb_{idx:02d}.png")
        scene.render.filepath = shot_out
        bpy.ops.render.render(write_still=True)
        print(f"  Thumb {idx}/{len(shots)} -> {shot_out}")

    print(f"\nALL {len(shots)} 3D PREVIEW THUMBS RENDERED!")

if __name__ == "__main__":
    main()
