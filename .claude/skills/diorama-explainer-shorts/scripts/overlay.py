#!/usr/bin/env python3
"""Composite 2D Overlays (Cream Label Chip, Digital Clock, Karaoke Caption, Vignette)
onto 3D rendered frames, and encode to final MP4 with multi-track audio via Gyan.FFmpeg.
"""
import argparse
import glob
import json
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ui as U

def ensure_ffmpeg():
    import shutil
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = glob.glob(
        os.path.join(local_app_data, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin"),
        recursive=True
    )
    for c in candidates:
        if os.path.exists(os.path.join(c, "ffmpeg.exe")):
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")
            return

ensure_ffmpeg()

def make_vignette(W, H):
    """Smooth radial corner vignette with zero hard rectangular edge bands."""
    import numpy as np
    y, x = np.ogrid[:H, :W]
    # Normalized distance from center (-1..1), elliptical matching 9:16 frame
    nx = (x - W * 0.5) / (W * 0.5)
    ny = (y - H * 0.5) / (H * 0.5)
    r2 = nx * nx + ny * ny
    # Smooth corner falloff starting only past r > 0.78, max alpha ~85 at far corners
    t = np.clip((np.sqrt(r2) - 0.78) / 0.65, 0.0, 1.0)
    alpha = (t * t * (3.0 - 2.0 * t) * 85.0).astype(np.uint8)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[:, :, 0] = 10
    rgba[:, :, 1] = 8
    rgba[:, :, 2] = 6
    rgba[:, :, 3] = alpha
    return Image.fromarray(rgba, mode="RGBA")

def compute_overlay_bboxes(W, H, chip_text, current_word, watermark_text=U.DEFAULT_WATERMARK, outro_enabled=True):
    """Return exact (x0, y0, x1, y1) bounding boxes for every 2D overlay element (Rule 3.5 / B-013)."""
    boxes = {}
    if watermark_text:
        wm = U.watermark_image(watermark_text, W)
        wx = max(8, W - wm.width - int(18 * W / 480.0))
        wy = int(0.020 * H)
        boxes["watermark"] = (wx, wy, wx + wm.width, wy + wm.height)
    if chip_text:
        chip = U.chip_image(chip_text, W, small=False)
        cx = int((W - chip.width) / 2)
        cy = int(0.065 * H)
        boxes["chip"] = (cx, cy, cx + chip.width, cy + chip.height)
    if current_word and current_word.get("text"):
        cap = U.caption_image(current_word["text"], W, hl=current_word.get("hl", False))
        cap_x = int((W - cap.width) / 2)
        cap_y = int(0.745 * H)
        boxes["caption"] = (cap_x, cap_y, cap_x + cap.width, cap_y + cap.height)
    if outro_enabled:
        cta = U.outro_cta_image(watermark_text or U.DEFAULT_WATERMARK, W)
        cta_x = max(8, W - cta.width - int(12 * W / 480.0))
        cta_y = max(int(0.86 * H), H - cta.height - int(18 * H / 1920.0))
        boxes["cta"] = (cta_x, cta_y, cta_x + cta.width, cta_y + cta.height)
    return boxes


def composite_frame(base_img, W, H, chip_text, clock_text, current_word, chip_age=1.0, word_age=1.0, vignette=None, watermark_text=U.DEFAULT_WATERMARK, outro_age=None):
    # base_img is RGB
    frame = base_img.copy()

    # 1. Vignette
    if vignette:
        frame.paste(vignette, (0, 0), vignette)

    # 1b. Small top-right corner channel watermark
    if watermark_text:
        wm = U.watermark_image(watermark_text, W)
        wx = max(8, W - wm.width - int(18 * W / 480.0))
        wy = int(0.020 * H)
        frame.paste(wm, (wx, wy), wm)

    # 2. Cream Label Chip (Top Center, ~y=0.065*H)
    if chip_text:
        chip = U.chip_image(chip_text, W, small=False)
        scale = 1.0
        if chip_age < 0.15:
            u = chip_age / 0.15
            scale = 0.92 + 0.08 * (1.0 - math.cos(math.pi * u)) + 0.03 * math.sin(math.pi * u)
            chip = U.scaled(chip, scale)
        cx = int((W - chip.width) / 2)
        cy = int(0.065 * H)
        frame.paste(chip, (cx, cy), chip)

        # 3. Digital Clock Sub-Chip (underneath label chip)
        if clock_text:
            clk = U.chip_image(clock_text, W, small=True)
            clk_x = int((W - clk.width) / 2)
            clk_y = cy + chip.height + int(4 * (W / 480.0))
            frame.paste(clk, (clk_x, clk_y), clk)

    # 4. Karaoke Caption (Bottom ~y=0.745*H, leaving bottom-right safe zone clear for CTA!)
    if current_word:
        w_text = current_word.get("text", "")
        w_hl = current_word.get("hl", False)
        if w_text:
            cap = U.caption_image(w_text, W, hl=w_hl)
            c_scale = 1.0
            if word_age < 0.10:
                c_scale = 1.0 + 0.15 * math.sin(math.pi * (word_age / 0.10))
                cap = U.scaled(cap, c_scale)
            cap_x = int((W - cap.width) / 2)
            cap_y = int(0.745 * H)
            frame.paste(cap, (cap_x, cap_y), cap)

    # 5. Default Like & Subscribe Outro CTA (last 3.0s only, bottom-right safe zone with zero overlap!)
    if outro_age is not None and outro_age >= 0.0:
        cta = U.outro_cta_image(watermark_text or U.DEFAULT_WATERMARK, W)
        cta_scale = 1.0
        if outro_age < 0.24:
            u = outro_age / 0.24
            cta_scale = 0.72 + 0.28 * (1.0 - math.cos(math.pi * u)) + 0.06 * math.sin(math.pi * u)
            cta = U.scaled(cta, cta_scale)
        cta_x = max(8, W - cta.width - int(12 * W / 480.0))
        cta_y = max(int(0.86 * H), H - cta.height - int(18 * H / 1920.0))
        frame.paste(cta, (cta_x, cta_y), cta)

    return frame

def run_overlay(storyboard_path, frames_dir, out_mp4, width=540, height=960, fps=30):
    sb_dir = os.path.dirname(os.path.abspath(storyboard_path))
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    shots = sb.get("shots")
    if not shots:
        # Fallback to scenes
        import blender.build_scene as BS
        shots = BS.adapt_v1_to_v2(sb)

    # Load words.json for timing
    words_file = sb.get("words")
    if words_file and not os.path.isabs(words_file):
        words_file = os.path.join(sb_dir, words_file)

    words = []
    if words_file and os.path.exists(words_file):
        with open(words_file, "r", encoding="utf-8") as f:
            wdata = json.load(f)
            if isinstance(wdata, dict):
                wdata = wdata.get("words", [])
            for w in wdata:
                wt = w.get("word", w.get("text", ""))
                words.append({
                    "text": wt.strip(),
                    "start": float(w.get("start", 0)),
                    "end": float(w.get("end", 0)),
                    "hl": False
                })

    # Tokenize narration per shot to detect highlight keywords (*word*)
    import make_video as MV
    global_toks = []
    for shot in shots:
        toks = MV.tokenize(shot.get("narration", ""))
        global_toks.extend(toks)

    # Map highlight status to words
    for i, w in enumerate(words):
        if i < len(global_toks):
            w["hl"] = global_toks[i].get("hl", False)
            if not w["text"]:
                w["text"] = global_toks[i].get("text", "")

    # Calculate total duration and audio inputs
    total_dur = sum(float(s.get("duration", 4.0)) for s in shots)
    total_frames = int(round(total_dur * fps))

    # Setup FFmpeg output pipe
    audio_path = sb.get("audio")
    if audio_path and not os.path.isabs(audio_path):
        audio_path = os.path.join(sb_dir, audio_path)

    bgm_cfg = sb.get("bgm", {})
    bgm_path = bgm_cfg.get("file")
    if bgm_path and not os.path.isabs(bgm_path):
        bgm_path = os.path.join(sb_dir, bgm_path)

    # Build audio filter complex
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-"
    ]

    audio_inputs = []
    filter_parts = []
    if audio_path and os.path.exists(audio_path):
        cmd += ["-i", audio_path]
        audio_inputs.append("narration")

    if bgm_path and os.path.exists(bgm_path):
        cmd += ["-stream_loop", "-1", "-i", bgm_path]
        audio_inputs.append("bgm")

    if len(audio_inputs) == 2:
        # Auto-ducking BGM under narration
        bgm_vol = bgm_cfg.get("volume", 0.12)
        filter_parts.append(f"[2:a]volume={bgm_vol}[bgm_vol]")
        filter_parts.append("[1:a]asplit=2[narr_main][narr_sc]")
        filter_parts.append("[bgm_vol][narr_sc]sidechaincompress=threshold=0.12:ratio=4:attack=100:release=400[ducked_bgm]")
        filter_parts.append("[narr_main][ducked_bgm]amix=inputs=2:duration=longest[aout]")
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", "0:v", "-map", "[aout]"]
    elif len(audio_inputs) == 1:
        cmd += ["-map", "0:v", "-map", "1:a"]
    else:
        cmd += ["-map", "0:v", "-an"]

    cmd += [
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-t", f"{total_dur:.3f}",
        "-movflags", "+faststart", out_mp4
    ]

    print(f"Starting overlay composite & FFmpeg encode to {out_mp4} ({width}x{height} @ {fps}fps)...")
    ffmpeg_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    vignette = make_vignette(width, height)
    watermark_text = sb.get("watermark", U.DEFAULT_WATERMARK)

    current_time = 0.0
    frame_idx = 0
    last_chip_text = ""
    chip_start_time = 0.0

    for shot_idx, shot in enumerate(shots, 1):
        dur = float(shot.get("duration", 4.0))
        shot_frames_count = max(1, int(round(dur * fps)))
        shot_dir = os.path.join(frames_dir, f"shot_{shot_idx:02d}")
        png_files = sorted(glob.glob(os.path.join(shot_dir, "frame_*.png")))

        label_events = shot.get("label_events", [])
        if not label_events:
            label_events = [{"at": 0.0, "text": shot.get("label", shot.get("title", ""))}]

        clock_val = shot.get("clock")

        for f_in_shot in range(shot_frames_count):
            t_shot = f_in_shot / float(fps)
            t_global = current_time + t_shot

            # Find active label chip from timeline events
            active_label = label_events[0]["text"]
            for ev in label_events:
                if t_shot >= ev.get("at", 0.0):
                    active_label = ev.get("text", "")

            if active_label != last_chip_text:
                last_chip_text = active_label
                chip_start_time = t_global

            chip_age = t_global - chip_start_time

            # Compute clock text if countdown
            clock_text = None
            if clock_val:
                if isinstance(clock_val, list) and len(clock_val) == 2:
                    # e.g. ["T-00:10", "T+00:00"]
                    u = min(1.0, max(0.0, t_shot / dur))
                    rem = int(round(10.0 * (1.0 - u)))
                    clock_text = f"T-00:{rem:02d}" if rem > 0 else "T+00:00"
                else:
                    clock_text = str(clock_val)

            # Find active karaoke word with latching to prevent inter-word blank flicker
            cur_word = None
            word_age = 1.0
            for idx, w in enumerate(words):
                if w["start"] <= t_global <= w["end"]:
                    cur_word = w
                    word_age = t_global - w["start"]
                    break
                elif idx + 1 < len(words) and w["end"] < t_global < words[idx + 1]["start"]:
                    # Small gap between consecutive words: latch previous word if gap < 0.25s
                    gap = words[idx + 1]["start"] - w["end"]
                    if gap < 0.25:
                        cur_word = w
                        word_age = t_global - w["start"]
                        break

            # Read 3D frame
            if f_in_shot < len(png_files):
                frame_img = Image.open(png_files[f_in_shot]).convert("RGBA")
            else:
                # Reuse last available frame
                frame_img = Image.open(png_files[-1]).convert("RGBA") if png_files else Image.new("RGBA", (width, height), (20, 20, 25))

            if frame_img.size != (width, height):
                frame_img = frame_img.resize((width, height), Image.Resampling.BICUBIC)

            # Composite overlays (enable Like & Subscribe outro on final 3.0s only, Rule 3.5)
            outro_enabled = sb.get("outro_cta", True)
            outro_start = max(0.0, total_dur - 3.0)
            outro_age = (t_global - outro_start) if (outro_enabled and t_global >= outro_start) else None
            comp = composite_frame(frame_img, width, height, active_label, clock_text, cur_word, chip_age, word_age, vignette, watermark_text=watermark_text, outro_age=outro_age)

            # Write raw bytes to ffmpeg pipe
            rgb_bytes = comp.convert("RGB").tobytes()
            ffmpeg_proc.stdin.write(rgb_bytes)

            frame_idx += 1
            if frame_idx % 90 == 0:
                print(f"  Overlay composite: frame {frame_idx}/{total_frames} ({frame_idx*100/total_frames:.1f}%)...")

        current_time += dur

    ffmpeg_proc.stdin.close()
    ffmpeg_proc.wait()
    print(f"OVERLAY & ENCODE COMPLETED: {out_mp4} (code {ffmpeg_proc.returncode})")
    return ffmpeg_proc.returncode == 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("frames_dir")
    ap.add_argument("-o", "--out", default="out.mp4")
    ap.add_argument("--size", default="540x960")
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()

    w, h = [int(x) for x in args.size.split("x")]
    run_overlay(args.storyboard, args.frames_dir, args.out, w, h, args.fps)
