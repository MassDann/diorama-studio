import sys
import os
import json
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = HERE
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import ui as U

def main():
    sb_path = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else r"out/storyboard_v2.json")
    preview_dir = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else r"out/preview_temp")
    out_sheet = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else r"out/preview_sheet_3d.png")

    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    shots = sb.get("shots", [])
    thumb_w, thumb_h = 270, 480
    thumb_images = []

    for idx, shot in enumerate(shots, 1):
        thumb_path = os.path.join(preview_dir, f"thumb_{idx:02d}.png")
        if not os.path.exists(thumb_path):
            print(f"Warning: {thumb_path} not found.")
            im = Image.new("RGBA", (thumb_w, thumb_h), (25, 25, 30))
        else:
            im = Image.open(thumb_path).convert("RGBA")
            if im.size != (thumb_w, thumb_h):
                im = im.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)

        lbl = shot.get("label_events", [{}])[0].get("text", f"SHOT {idx}")
        if lbl:
            chip = U.chip_image(lbl, thumb_w, small=True)
            cx = (thumb_w - chip.width) // 2
            im.paste(chip, (cx, int(0.06 * thumb_h)), chip)

        thumb_images.append(im)

    cols = 4
    rows = (len(thumb_images) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * thumb_w, rows * thumb_h), (12, 14, 18, 255))

    for idx, im in enumerate(thumb_images):
        c = idx % cols
        r = idx // cols
        sheet.paste(im, (c * thumb_w, r * thumb_h))

    sheet.save(out_sheet)
    print(f"\n3D CONTACT SHEET CREATED: {out_sheet} ({sheet.width}x{sheet.height})")

if __name__ == "__main__":
    main()
