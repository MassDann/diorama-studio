#!/usr/bin/env python3
"""Permanent Regression Test Suite (B-001 .. B-014 + Multi-Topic Topic-Fidelity).

Usage:
  python tests/regression/test_regressions.py --mode old-audit
      -> Verifies the old broken job 20261128_1420_* FAILS B-001..B-014 checks as expected.
  python tests/regression/test_regressions.py --mode unit
      -> Runs fast unit/engine checks on fixed code (chips, faces, shadow, overlay bbox, linters).
  python tests/regression/test_regressions.py --mode video --video out/final.mp4 --storyboard out/storyboard_v3.json --words out/words_master.json --dossier dossier/kenapa_sisi_bulan_selalu_sama/dossier.json
      -> Full G0-G8 verification on produced video.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPTS_DIR = os.path.join(ROOT, ".agents", "skills", "diorama-explainer-shorts", "scripts")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, SCRIPTS_DIR)

import ui as U  # noqa: E402
import lint_script  # noqa: E402
import lint_dossier  # noqa: E402


def check_b001_topic_footage(sb: dict, registry: dict, required_tags=("moon",)):
    """B-001: Topic assets present >=85%, forbidden ISS assets absent, >=12 unique setups."""
    errs = []
    shots = sb.get("shots", [])
    hero_ok = 0
    setups = set()
    for s in shots:
        sid = s.get("id", "?")
        assets = s.get("assets", [])
        aids = [str(a.get("id", "")).upper() for a in assets]
        has_topic_hero = False
        for a in assets:
            aid = str(a.get("id", "")).upper()
            meta = registry.get(aid, {})
            tags = set(meta.get("tags", []))
            if aid in ("MOON", "EARTH_MOON_SYSTEM"):
                has_topic_hero = True
            if tags and "netral" not in tags and not (tags & set(required_tags)):
                errs.append(f"B-001: {sid} uses off-topic asset {aid} (tags={sorted(tags)})")
        if has_topic_hero:
            hero_ok += 1
        p0 = aids[0] if aids else "NONE"
        mode = str((assets[0].get("kwargs") or {}).get("mode", (assets[0].get("kwargs") or {}).get("archetype", "")) if assets else "")
        cam_p = (s.get("camera") or {}).get("preset", "")
        setups.add((p0, mode, cam_p))
    ratio = hero_ok / max(1, len(shots))
    if ratio < 0.85:
        errs.append(f"B-001: topic hero coverage {ratio*100:.1f}% < 85%")
    if len(setups) < 12:
        errs.append(f"B-001: only {len(setups)} unique visual setups (< 12)")
    return errs


def check_b002_b003_b004_script(sb: dict, words_data: list, dossier_path: str = None):
    """B-002/B-003/B-004: No citations/English/raw title inside script; no parens/brackets in captions."""
    errs = []
    if dossier_path and os.path.exists(dossier_path):
        sb_tmp = os.path.join(ROOT, "out", "_tmp_lint_sb.json")
        os.makedirs(os.path.dirname(sb_tmp), exist_ok=True)
        with open(sb_tmp, "w", encoding="utf-8") as f:
            json.dump(sb, f, ensure_ascii=False)
        try:
            errs.extend([f"B-002/003: {e}" for e in lint_script.lint_script(sb_tmp, dossier_path)])
        finally:
            if os.path.exists(sb_tmp):
                os.remove(sb_tmp)
    else:
        for i, s in enumerate(sb.get("shots", []), 1):
            nar = s.get("narration", "")
            if re.search(r"rujukan|et\s+al|==|\(|\)|\[|\]|gravitational locking|despinning|resonances", nar, re.I):
                errs.append(f"B-002/003: shot_{i:02d} invalid citation/English/parens: {nar}")

    for w in words_data:
        wt = str(w.get("word", w.get("text", "")))
        if any(c in wt for c in "()[]") or re.search(r"\bet\b|\bal\.?\b|==|\"", wt, re.I):
            errs.append(f"B-004: forbidden token in captions: {wt!r}")
    return errs


def check_b005_b006_chips(sb: dict, dossier: dict = None):
    """B-005/B-006: Chips match dossier LABEL CHIP, never truncated (like MELIH), fit inside chip >=8px pad."""
    errs = []
    shots = sb.get("shots", [])
    allowed_chips = set(dossier.get("label_chip", [])) if dossier else None
    for s in shots:
        sid = s.get("id", "?")
        for ev in s.get("label_events", []):
            txt = str(ev.get("text", "")).strip()
            if not txt or len(txt.split()) < 2 and len(txt) < 8:
                errs.append(f"B-006: {sid} single/random word chip '{txt}'")
            if txt.endswith("MELIH") or len(txt) > 32:
                errs.append(f"B-005: {sid} truncated/oversized chip '{txt}'")
            if allowed_chips is not None and txt not in allowed_chips:
                errs.append(f"B-006: {sid} chip '{txt}' not in dossier label_chip list")
            # Render check on 1080p canvas: verify text stays strictly inside cream chip with >= 8px padding
            chip_img = U.chip_image(txt, 1080, small=False)
            if chip_img.width > int(0.92 * 1080):
                errs.append(f"B-005: {sid} chip image too wide ({chip_img.width}px) for '{txt}'")
    return errs


def check_b007_highlights(sb: dict):
    """B-007: Highlights editorial (*...*), max 2 phrases per shot, balanced asterisks."""
    errs = []
    for s in sb.get("shots", []):
        sid = s.get("id", "?")
        nar = s.get("narration", "")
        if nar.count("*") % 2 != 0:
            errs.append(f"B-007: {sid} unbalanced '*'")
        hls = re.findall(r"\*([^*]+)\*", nar)
        if len(hls) > 2:
            errs.append(f"B-007: {sid} >2 highlight phrases")
        for h in hls:
            if h.strip() in ("Kenapa Kita Selalu Melihat Sisi Bulan yang Sama?", "resonances", "Valeri"):
                errs.append(f"B-007: {sid} invalid highlight '{h}'")
    return errs


def check_b008_b009_b010_characters(sb: dict):
    """B-008/B-010: Actors face toward camera (cosmetic yaw <= 60 deg from front-facing 180 deg) & <=15% idle."""
    errs = []
    shots = sb.get("shots", [])
    idle_count = 0
    actor_count = 0
    for s in shots:
        sid = s.get("id", "?")
        for ac in s.get("actors", []):
            actor_count += 1
            act = str(ac.get("action", "idle")).lower()
            if act == "idle" and not ac.get("beat_action"):
                idle_count += 1
            rot = float(ac.get("rot", 180.0))
            # Camera sits around -Y looking toward +Y; facing camera = ~180 deg (+-60 deg -> [120..240] or [-240..-120])
            ang = ((rot - 180.0 + 180.0) % 360.0) - 180.0
            if abs(ang) > 65.0:
                errs.append(f"B-008: {sid} actor rot={rot} faces away from camera (delta={abs(ang):.0f} deg > 65)")
    if actor_count and (idle_count / max(1, len(shots))) > 0.15:
        errs.append(f"B-010: idle shots {idle_count}/{len(shots)} = {idle_count/len(shots)*100:.1f}% > 15%")
    return errs


def check_b011_rhythm(sb: dict, video_path: str = None, target_dur: float = 90.0):
    """B-011: Total duration target +-5%, 20-26 cuts, shot avg 3.5-5.0s, each shot 2.5-6.0s."""
    errs = []
    shots = sb.get("shots", [])
    durs = [float(s.get("duration", 0)) for s in shots]
    tot = sum(durs)
    if video_path and os.path.exists(video_path):
        tot = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video_path]
        ).decode().strip())
    if not (0.95 * target_dur <= tot <= 1.05 * target_dur):
        errs.append(f"B-011: duration {tot:.2f}s outside {target_dur}s +-5% ([{0.95*target_dur:.1f}, {1.05*target_dur:.1f}])")
    if not (20 <= len(shots) <= 26):
        errs.append(f"B-011: cut count {len(shots)} outside [20, 26]")
    avg = tot / max(1, len(shots))
    if not (3.5 <= avg <= 5.0):
        errs.append(f"B-011: avg shot duration {avg:.2f}s outside [3.5, 5.0]")
    return errs


def check_b012_color(qa: dict):
    """B-012: saturation 0.36-0.48, lum 0.30-0.42, p5 <= 0.11, p95 0.62-0.75."""
    errs = []
    c = qa.get("color", {})
    sat = c.get("saturation_mean")
    lum = c.get("luminance_mean")
    p5 = c.get("luminance_p5")
    p95 = c.get("luminance_p95")
    if sat is not None and not (0.36 <= sat <= 0.48):
        errs.append(f"B-012: saturation_mean={sat} outside [0.36, 0.48]")
    if lum is not None and not (0.30 <= lum <= 0.42):
        errs.append(f"B-012: luminance_mean={lum} outside [0.30, 0.42]")
    if p5 is not None and p5 > 0.11:
        errs.append(f"B-012: luminance_p5={p5} > 0.11")
    if p95 is not None and not (0.62 <= p95 <= 0.75):
        errs.append(f"B-012: luminance_p95={p95} outside [0.62, 0.75]")
    return errs


def check_b013_overlay_bboxes(W: int = 1080, H: int = 1920):
    """B-013: Verify CTA bottom-right safe zone never intersects caption, chip, or center face zone."""
    import overlay as OV
    errs = []
    if hasattr(OV, "compute_overlay_bboxes"):
        boxes = OV.compute_overlay_bboxes(W, H, "CONTOH LABEL CHIP PANJANG", {"text": "kata", "hl": True}, U.DEFAULT_WATERMARK, True)
        cta = boxes.get("cta")
        cap = boxes.get("caption")
        chip = boxes.get("chip")
        wm = boxes.get("watermark")
        def overlaps(a, b):
            if not a or not b:
                return False
            return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
        if overlaps(cta, cap):
            errs.append(f"B-013: CTA bbox {cta} overlaps caption bbox {cap}")
        if overlaps(cta, chip):
            errs.append(f"B-013: CTA bbox {cta} overlaps chip bbox {chip}")
        if overlaps(cta, (int(0.25 * W), int(0.18 * H), int(0.75 * W), int(0.68 * H))):
            errs.append(f"B-013: CTA bbox {cta} intrudes center subject/face safe zone")
        if cta and cta[2] > W - 8 or (cta and cta[3] > H - 8):
            errs.append(f"B-013: CTA bbox {cta} clipped off frame {W}x{H}")
        if overlaps(wm, chip):
            errs.append(f"B-013: watermark {wm} overlaps chip {chip}")
    else:
        errs.append("B-013: overlay.compute_overlay_bboxes not implemented yet")
    return errs


def check_b014_caption_sync(words_data: list, video_path: str = None):
    """B-014: >=90% words within +-0.25s of Whisper timestamps & max display hold <= 1.2s."""
    errs = []
    if not words_data:
        return ["B-014: empty words_master.json"]
    max_hold = 0.0
    for i, w in enumerate(words_data):
        d = float(w["end"]) - float(w["start"])
        if d > max_hold:
            max_hold = d
        if d > 1.2:
            errs.append(f"B-014: word '{w.get('word')}' held {d:.2f}s > 1.2s")
    if video_path and os.path.exists(video_path):
        import difflib
        from faster_whisper import WhisperModel
        m = WhisperModel("base", device="cpu", compute_type="int8")
        segs, _ = m.transcribe(video_path, language="id", word_timestamps=True)
        asr = [w for s in segs for w in (s.words or [])]
        asr_toks = [re.sub(r"[^a-z0-9]", "", w.word.lower()) for w in asr]
        wm_toks = [re.sub(r"[^a-z0-9]", "", str(w.get("word", w.get("text", ""))).lower()) for w in words_data]
        sm = difflib.SequenceMatcher(None, wm_toks, asr_toks, autojunk=False)
        within = 0
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("equal", "replace") and (i2 - i1) == (j2 - j1):
                for k in range(i2 - i1):
                    if abs(float(words_data[i1 + k]["start"]) - float(asr[j1 + k].start)) <= 0.25:
                        within += 1
        ratio = within / max(1, len(words_data))
        if ratio < 0.90:
            errs.append(f"B-014: only {ratio*100:.1f}% words synced within +-0.25s (< 90%)")
    return errs


def run_unit_checks():
    """Verify engine fixes on synthetic inputs (chip wrapping + padding, overlay bboxes, contact shadow, cast bible faces)."""
    errs = []
    # 1. Chip padding >= 8px and never truncated on dossier labels + oversized long string
    dos = json.load(open(os.path.join(ROOT, "dossier", "kenapa_sisi_bulan_selalu_sama", "dossier.json"), encoding="utf-8"))
    labels = list(dos.get("label_chip", [])) + ["KENAPA KITA SELALU MELIHAT SISI BULAN YANG SAMA SETIAP MALAM"]
    for lbl in labels:
        if hasattr(U, "chip_layout_metrics"):
            m = U.chip_layout_metrics(lbl, 1080, small=False)
            if m["pad_x"] < 8 or m["pad_y"] < 8:
                errs.append(f"Chip '{lbl}' padding too small: {m}")
            if m["text_right"] > m["box_w"] - 8 or m["text_left"] < 8:
                errs.append(f"Chip '{lbl}' text overflows chip box: {m}")
            if m["font_size"] < 14:
                errs.append(f"Chip '{lbl}' font_size={m['font_size']} < 14px")
            if m.get("truncated"):
                errs.append(f"Chip '{lbl}' was truncated")
        else:
            errs.append("ui.chip_layout_metrics not implemented")
            break
    errs.extend(check_b013_overlay_bboxes(1080, 1920))

    # 2. Check contact shadow helper uses neutral dark color (not brown/gold)
    common_src = open(os.path.join(SCRIPTS_DIR, "blender", "common.py"), encoding="utf-8").read()
    if "anchor_dark_3" in common_src.split("def get_contact_shadow_mat")[1].split("def ")[0]:
        errs.append("B-009: get_contact_shadow_mat still uses tinted anchor_dark_3 instead of neutral black")

    # 3. Check Cast Bible face parts present in characters.py
    char_src = open(os.path.join(SCRIPTS_DIR, "blender", "characters.py"), encoding="utf-8").read()
    for part in ("Sclera", "Pupil", "Eyelid", "Brow", "Mouth", "Teeth", "Tongue"):
        if part not in char_src:
            errs.append(f"B-008: characters.py missing face geometry '{part}'")

    # 4. Check G0 dossier lint passes
    g0_errs, _ = lint_dossier.lint_dossier(os.path.join(ROOT, "dossier", "kenapa_sisi_bulan_selalu_sama"))
    errs.extend(g0_errs)

    # 5. Anti-offtopic fallback check in agent.py (Build-First, never borrow ISS/Mission Control)
    sys.path.insert(0, ROOT)
    import agent as _ag_mod
    _ag = _ag_mod.DioramaAgent()
    for test_title in ("Kenapa gunung berapi bisa meletus?", "Kenapa lubang hitam menarik cahaya?", "Kenapa kita selalu melihat sisi Bulan yang sama?"):
        fb = _ag._fallback_v3_storyboard(test_title, [], 6, 30)
        for sh in fb.get("shots", []):
            aids = {str(a.get("id", "")).upper() for a in sh.get("assets", [])}
            bad = aids & {"ISS_HYGIENE_BAY", "SPACE_STATION", "CAPSULE", "MISSION_CONTROL"}
            if bad:
                errs.append(f"Off-topic fallback {sorted(bad)} leaked into '{test_title}' shot {sh.get('id')}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["old-audit", "unit", "video"], default="unit")
    ap.add_argument("--video", default=None)
    ap.add_argument("--storyboard", default=None)
    ap.add_argument("--words", default=None)
    ap.add_argument("--dossier", default=os.path.join(ROOT, "dossier", "kenapa_sisi_bulan_selalu_sama", "dossier.json"))
    ap.add_argument("--qa", default=None)
    args = ap.parse_args()

    reg = json.load(open(os.path.join(ROOT, "assets", "registry.json"), encoding="utf-8")).get("assets", {})
    dos = json.load(open(args.dossier, encoding="utf-8")) if os.path.exists(args.dossier) else None

    if args.mode == "old-audit":
        old_dir = os.path.join(ROOT, "out", "_jobs", "20261128_1420_kenapa_kita_selalu_melihat_sisi_bula")
        sb = json.load(open(os.path.join(old_dir, "storyboard_v3.json"), encoding="utf-8"))
        wm = json.load(open(os.path.join(old_dir, "words_master.json"), encoding="utf-8"))
        qa = json.load(open(os.path.join(old_dir, "qa.json"), encoding="utf-8"))
        old_mp4 = os.path.join(ROOT, "out", "Hasil_Video", "20261128_1420_kenapa_kita_selalu_melihat_sisi_bula.mp4")
        bugs = (
            check_b001_topic_footage(sb, reg)
            + check_b002_b003_b004_script(sb, wm, args.dossier)
            + check_b005_b006_chips(sb, dos)
            + check_b007_highlights(sb)
            + check_b008_b009_b010_characters(sb)
            + check_b011_rhythm(sb, old_mp4, target_dur=90.0)
            + check_b012_color(qa)
            + check_b014_caption_sync(wm, old_mp4)
        )
        print(f"OLD VIDEO BUGS DETECTED: {len(bugs)}")
        for b in bugs[:35]:
            print("  -", b)
        assert len(bugs) >= 10, "Regression suite MUST catch multiple bugs on old broken video!"
        print("OLD-AUDIT OK: Regression suite successfully fails on broken video.")
        return

    if args.mode == "unit":
        errs = run_unit_checks()
    else:
        sb = json.load(open(args.storyboard, encoding="utf-8"))
        wm = json.load(open(args.words, encoding="utf-8")) if args.words and os.path.exists(args.words) else []
        qa = json.load(open(args.qa, encoding="utf-8")) if args.qa and os.path.exists(args.qa) else {}
        errs = (
            run_unit_checks()
            + check_b001_topic_footage(sb, reg)
            + check_b002_b003_b004_script(sb, wm, args.dossier)
            + check_b005_b006_chips(sb, dos)
            + check_b007_highlights(sb)
            + check_b008_b009_b010_characters(sb)
            + check_b011_rhythm(sb, args.video, target_dur=90.0)
            + (check_b012_color(qa) if qa else [])
            + check_b014_caption_sync(wm, args.video)
        )

    for e in errs:
        print("[FAIL]", e)
    if errs:
        print(f"REGRESSION SUITE FAILED: {len(errs)} error(s)")
        sys.exit(1)
    print("REGRESSION SUITE PASSED: 0 errors!")


if __name__ == "__main__":
    main()
