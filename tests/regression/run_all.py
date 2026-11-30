#!/usr/bin/env python3
"""Permanent Master Regression Suite Runner (Phase 4.3 + B-001..B-014 + 3-Topic Preview)."""
import argparse
import json
import os
import subprocess
import sys
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
BLENDER = os.path.join(ROOT, ".blender", "blender-4.2.4-windows-x64", "blender.exe")
SKILL_SCRIPTS = os.path.join(ROOT, ".agents", "skills", "diorama-explainer-shorts", "scripts")


def run_step(cmd, desc):
    print(f"\n=== {desc} ===")
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.returncode != 0:
        if res.stderr:
            print(res.stderr.strip())
        raise SystemExit(f"FAILED STEP: {desc}")


def verify_contact_shadow_pixel(tmp_dir):
    """Rule 3.3 / B-009: Render a lone character over grey floor & assert shadow strip is dark and desaturated."""
    sb = {
        "title": "Contact Shadow Test",
        "topic_tags": ["moon"],
        "shots": [{
            "id": "shot_01",
            "duration": 1.0,
            "palette": "day",
            "camera": {"preset": "ground_closeup", "lens_mm": 50, "dolly": [[0.0, -2.5, 0.45], [0.0, -2.5, 0.45]], "target": [0.0, 0.0, 0.05]},
            "narration": "Tes bayangan kontak.",
            "label_events": [{"at": 0.0, "text": "TES BAYANGAN"}],
            "assets": [{"id": "MOON", "pos": [4.0, 4.0, 0.0], "scale": 0.5}],
            "actors": [{"role": "PASSENGER_A", "pos": [0.0, 0.0, 0.0], "rot": 180, "action": "talk"}]
        }]
    }
    sb_p = os.path.join(tmp_dir, "shadow_test_sb.json")
    th_dir = os.path.join(tmp_dir, "shadow_thumb")
    with open(sb_p, "w", encoding="utf-8") as f:
        json.dump(sb, f)
    run_step([BLENDER, "-b", "-P", os.path.join(SKILL_SCRIPTS, "render_preview_sheet.py"), "--", sb_p, th_dir], "Render Contact Shadow Verification Frame")
    im = Image.open(os.path.join(th_dir, "thumb_01.png")).convert("RGB")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    # Check lower sole/contact-shadow band right under feet (54%-60% height) vs clean foreground floor (72%-82%)
    h, w, _ = arr.shape
    sole_patch = arr[int(0.54 * h):int(0.60 * h), int(0.36 * w):int(0.64 * w), :]
    floor_patch = arr[int(0.72 * h):int(0.82 * h), int(0.30 * w):int(0.70 * w), :]
    lum_s = 0.2126 * sole_patch[:, :, 0] + 0.7152 * sole_patch[:, :, 1] + 0.0722 * sole_patch[:, :, 2]
    lum_f = float((0.2126 * floor_patch[:, :, 0] + 0.7152 * floor_patch[:, :, 1] + 0.0722 * floor_patch[:, :, 2]).mean())
    cmax_s, cmin_s = sole_patch.max(axis=2), sole_patch.min(axis=2)
    sat_s = np.where(cmax_s > 1e-6, (cmax_s - cmin_s) / np.maximum(cmax_s, 1e-6), 0.0)
    cmax_f, cmin_f = floor_patch.max(axis=2), floor_patch.min(axis=2)
    sat_f = float(np.where(cmax_f > 1e-6, (cmax_f - cmin_f) / np.maximum(cmax_f, 1e-6), 0.0).mean())
    # Must contain genuine darkened shadow pixels without any gold/yellow ring pixels!
    gold_px = int(((sole_patch[:, :, 0] > 0.55) & (sole_patch[:, :, 1] > 0.40) & (sole_patch[:, :, 2] < 0.28)).sum())
    dark_mask = lum_s < (lum_f - 0.05)
    assert gold_px == 0, f"B-009: detected {gold_px} gold ring pixels near feet!"
    assert dark_mask.sum() >= 30, f"Expected >= 30 darkened contact shadow pixels (<{lum_f-0.05:.2f} lum), got {dark_mask.sum()}"
    mean_dark_sat = float(sat_s[dark_mask].mean())
    print(f"Contact shadow pixel check: floor_lum={lum_f:.3f}, floor_sat={sat_f:.3f}, shadow_px={int(dark_mask.sum())}, shadow_sat={mean_dark_sat:.3f}, gold_px={gold_px}")
    assert mean_dark_sat <= max(0.25, sat_f + 0.10), f"Contact shadow abnormally saturated ({mean_dark_sat:.3f} vs floor {sat_f:.3f})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-previews", action="store_true", help="Render Blender multi-topic previews (F08, F01, F06) + contact shadow + serangan_umum")
    ap.add_argument("--video", default=None)
    ap.add_argument("--storyboard", default=os.path.join(ROOT, "out", "storyboard_v3.json"))
    ap.add_argument("--words", default=None)
    ap.add_argument("--qa", default=None)
    args = ap.parse_args()

    dos_dir = os.path.join(ROOT, "dossier", "kenapa_sisi_bulan_selalu_sama")
    dos_json = os.path.join(dos_dir, "dossier.json")

    run_step([PY, os.path.join(ROOT, "scripts", "lint_dossier.py"), dos_dir], "G0: Dossier Ledger Check")
    run_step([PY, os.path.join(ROOT, "scripts", "lint_script.py"), args.storyboard, dos_json], "G1: Script vs Dossier Check")
    run_step([PY, os.path.join(SKILL_SCRIPTS, "lint_scene.py"), args.storyboard, "moon,orbit"], "G2: Scene Topic-Tag & Diversity Check (F08 Moon)")
    run_step([PY, os.path.join(SKILL_SCRIPTS, "lint_scene.py"), os.path.join(ROOT, "tests", "regression", "fixtures", "f01_tire.json"), "aviation,tire"], "G2: Scene Check (F01 Aircraft Tire)")
    run_step([PY, os.path.join(SKILL_SCRIPTS, "lint_scene.py"), os.path.join(ROOT, "tests", "regression", "fixtures", "f06_iss.json"), "iss,spacecraft"], "G2: Scene Check (F06 ISS)")
    run_step([PY, os.path.join(ROOT, "tests", "regression", "test_regressions.py"), "--mode", "old-audit"], "B-001..B-014 Fail Confirmation on Old Video")
    run_step([PY, os.path.join(ROOT, "tests", "regression", "test_regressions.py"), "--mode", "unit"], "Unit Regression Suite (Chips, BBox, Face, Shadow)")

    if args.with_previews:
        tmp_dir = os.path.join(ROOT, "out", "_reg_tmp")
        os.makedirs(tmp_dir, exist_ok=True)
        verify_contact_shadow_pixel(tmp_dir)
        # Rule 3.2: verify PASSENGER_A turnaround render (other roles checked in assets/golden/cast_turnaround_sheet.png)
        pax_sb = {
            "title": "PASSENGER_A Turnaround",
            "topic_tags": ["moon"],
            "shots": [{
                "id": "shot_01",
                "duration": 1.0,
                "palette": "day",
                "camera": {"preset": "reaction_face", "lens_mm": 50, "dolly": [[0.0, -2.1, 1.44], [0.0, -2.1, 1.44]], "target": [0.0, 0.0, 1.38]},
                "narration": "Turnaround.",
                "label_events": [{"at": 0.0, "text": "PASSENGER A FACE"}],
                "assets": [{"id": "MOON", "pos": [4.0, 4.0, 0.0], "scale": 0.5}],
                "actors": [{"role": "PASSENGER_A", "pos": [0.0, 0.0, 0.0], "rot": 180, "action": "talk"}]
            }]
        }
        pax_p = os.path.join(tmp_dir, "pax_sb.json")
        with open(pax_p, "w", encoding="utf-8") as f:
            json.dump(pax_sb, f)
        run_step([BLENDER, "-b", "-P", os.path.join(SKILL_SCRIPTS, "render_preview_sheet.py"), "--", pax_p, os.path.join(tmp_dir, "pax_thumb")], "Render PASSENGER_A Face Turnaround Check")
        for name, fx, sheet in [
            ("F01 Tire", os.path.join(ROOT, "tests", "regression", "fixtures", "f01_tire.json"), os.path.join(tmp_dir, "f01_sheet.png")),
            ("F06 ISS", os.path.join(ROOT, "tests", "regression", "fixtures", "f06_iss.json"), os.path.join(tmp_dir, "f06_sheet.png")),
        ]:
            tdir = os.path.join(tmp_dir, name.replace(" ", "_"))
            run_step([BLENDER, "-b", "-P", os.path.join(SKILL_SCRIPTS, "render_preview_sheet.py"), "--", fx, tdir], f"3D Preview Render: {name}")
            run_step([PY, os.path.join(SKILL_SCRIPTS, "stitch_preview.py"), fx, tdir, sheet], f"Stitch Preview: {name}")
            assert os.path.exists(sheet), f"Missing {sheet}"
        run_step([PY, os.path.join(ROOT, "make_video.py"), os.path.join(ROOT, ".agents", "skills", "diorama-explainer-shorts", "examples", "serangan_umum.json"), "--preview", os.path.join(ROOT, "out", "regression_preview.png")], "Legacy Preview Check: serangan_umum.json")

    if args.video:
        cmd = [
            PY, os.path.join(ROOT, "tests", "regression", "test_regressions.py"),
            "--mode", "video",
            "--video", args.video,
            "--storyboard", args.storyboard,
            "--dossier", dos_json,
        ]
        if args.words:
            cmd += ["--words", args.words]
        if args.qa:
            cmd += ["--qa", args.qa]
        run_step(cmd, "Full Produced Video Regression Verification")

    print("\nALL REGRESSION CHECKS GREEN!")


if __name__ == "__main__":
    main()
