#!/usr/bin/env python3
"""FASE E2 Consistency Linter: checks storyboard & scene adherence to Style Bible and Asset Registry."""
import json
import os
import sys

def lint_storyboard(sb_path, registry_path="assets/registry.json", bible_path=None, topic_tags=None):
    if bible_path is None:
        sk_b = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "style_bible.json"))
        bible_path = "assets/style_bible.json" if os.path.exists("assets/style_bible.json") else sk_b
    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)
    with open(registry_path, "r", encoding="utf-8") as f:
        reg = json.load(f)["assets"]
    with open(bible_path, "r", encoding="utf-8") as f:
        bible = json.load(f)

    allowed_lenses = set(bible["render"]["allowed_lenses_mm"])
    allowed_moods = set(bible["moods"].keys())
    cast_ids = set(bible["cast_bible"].keys())
    req_tags = set(topic_tags or sb.get("topic_tags") or [])

    errors = []
    warnings = []
    shots = sb.get("shots", [])
    if not shots:
        errors.append("Storyboard has 0 shots.")
        return errors, warnings

    prev_hero = None
    hero_streak = 0
    prev_cam = None
    cam_presets = set()
    shots_with_char = 0
    idle_shots = 0
    setup_counts = {}

    for i, s in enumerate(shots, 1):
        sid = s.get("id", f"shot_{i:02d}")
        mood = s.get("palette", "")
        if mood not in allowed_moods:
            errors.append(f"{sid}: palette '{mood}' not in Style Bible moods {sorted(allowed_moods)}")

        cam = s.get("camera", {})
        preset = cam.get("preset", "") if isinstance(cam, dict) else str(cam)
        lens = cam.get("lens_mm") if isinstance(cam, dict) else None
        if lens is not None and int(lens) not in allowed_lenses:
            errors.append(f"{sid}: lens {lens}mm not in allowed_lenses_mm {sorted(allowed_lenses)}")
        if preset == prev_cam and preset:
            errors.append(f"{sid}: camera angle/preset '{preset}' repeated twice in a row")
        prev_cam = preset
        cam_presets.add(preset)

        # Assets & topic-tag check (E1 + Rule 2.2)
        assets = s.get("assets", [])
        if not assets:
            errors.append(f"{sid}: no registry assets listed")
        primary_hero = None
        for a in assets:
            aid = a.get("id", "").upper()
            if aid not in reg:
                errors.append(f"{sid}: asset ID '{aid}' not found in assets/registry.json")
            else:
                if reg[aid]["category"] == "hero" and primary_hero is None:
                    primary_hero = aid
                if req_tags:
                    atags = set(reg[aid].get("tags", []))
                    if atags and "netral" not in atags and not (atags & req_tags):
                        errors.append(f"{sid}: asset '{aid}' (tags={sorted(atags)}) off-topic for {sorted(req_tags)}")

        p0_id = assets[0].get("id", "").upper() if assets else "NONE"
        p0_kw = (assets[0].get("kwargs") or {}) if assets else {}
        p0_mode = str(p0_kw.get("mode") or p0_kw.get("archetype") or next((k for k, v in p0_kw.items() if v is True), ""))
        setup_key = (p0_id, p0_mode, preset)
        setup_counts[setup_key] = setup_counts.get(setup_key, 0) + 1
        if len(shots) >= 16 and setup_counts[setup_key] > 2:
            errors.append(f"{sid}: setup combination {setup_key} appears >2 times ({setup_counts[setup_key]})")

        if primary_hero and primary_hero == prev_hero:
            hero_streak += 1
            if hero_streak >= 3:
                errors.append(f"{sid}: hero/set '{primary_hero}' repeated >2 consecutive shots")
        else:
            hero_streak = 1 if primary_hero else 0
        prev_hero = primary_hero

        # Actors check (C2 + B3 scale 1.5..1.9m + idle ratio)
        actors = s.get("actors", [])
        if actors:
            shots_with_char += 1
            if all(str(ac.get("action", "idle")).lower() == "idle" and not ac.get("beat_action") for ac in actors):
                idle_shots += 1
        for ac in actors:
            role = ac.get("role", "").upper()
            if role not in cast_ids:
                errors.append(f"{sid}: character role '{role}' not in Cast Bible")
            sc = float(ac.get("scale", 1.0))
            h_m = 1.70 * sc
            if not (1.50 <= h_m <= 1.90):
                errors.append(f"{sid}: character height {h_m:.2f}m out of allowed 1.5-1.9m range")

        # Motion check (F3)
        has_actor_anim = any(ac.get("action") for ac in actors)
        has_prop_anim = any(a.get("anim") for a in assets)
        if not (has_actor_anim or has_prop_anim or (isinstance(cam, dict) and cam.get("dolly"))):
            warnings.append(f"{sid}: no explicit actor/prop/dolly animation")

    if len(cam_presets) < 3:
        errors.append(f"Only {len(cam_presets)} camera presets used; minimum 3 required.")
    if len(shots) >= 16 and len(setup_counts) < 12:
        errors.append(f"Only {len(setup_counts)} unique visual setups used; minimum 12 required for 90s.")
    if idle_shots / len(shots) > 0.15:
        errors.append(f"Static idle shots {idle_shots}/{len(shots)} ({idle_shots/len(shots)*100:.1f}%) > 15% maximum.")
    if req_tags and not (req_tags & {"iss", "mission_control"}):
        last_aids = {str(a.get("id", "")).upper() for a in shots[-1].get("assets", [])}
        if last_aids & {"ISS_HYGIENE_BAY", "MISSION_CONTROL"}:
            errors.append(f"Closing shot ends with generic room {sorted(last_aids)} for non-room topic {sorted(req_tags)}.")
    char_ratio = shots_with_char / len(shots)
    if char_ratio < 0.70:
        errors.append(f"Character presence {char_ratio*100:.1f}% < 70% minimum.")

    return errors, warnings

if __name__ == "__main__":
    sb_file = sys.argv[1] if len(sys.argv) > 1 else "out/storyboard_v3.json"
    tags_arg = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    errs, warns = lint_storyboard(sb_file, topic_tags=tags_arg)
    for w in warns:
        print("[WARN]", w)
    for e in errs:
        print("[ERROR]", e)
    if errs:
        print(f"LINT FAILED: {len(errs)} error(s)")
        sys.exit(1)
    print("LINT PASSED: 0 errors!")
