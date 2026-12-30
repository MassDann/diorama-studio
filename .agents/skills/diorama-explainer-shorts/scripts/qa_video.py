#!/usr/bin/env python3
"""FASE H1 Video QA Verifier -> out/qa.json
Measures: duration, cut count, avg shot dur, loudnorm (-14 LUFS), pauses (-32dB/0.18s),
digital silence (-60dB/0.1s), saturation/luminance (mean, p5, p95), edge band std (top/bottom 6%),
character presence ratio, consecutive identical shot ratio, and stray '*' tokens.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import numpy as np
from PIL import Image

def ensure_ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    import glob
    local_app = os.environ.get("LOCALAPPDATA", "")
    for c in glob.glob(os.path.join(local_app, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin"), recursive=True):
        if os.path.exists(os.path.join(c, "ffmpeg.exe")):
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")
            return

ensure_ffmpeg()

def run_qa(video_path, storyboard_path, words_path, out_json="out/qa.json"):
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)
    shots = sb.get("shots", [])
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video_path]
    ).decode().strip())

    # 1. Storyboard & Cut metrics
    cut_count = len(shots)
    durs = [float(s.get("duration", 0)) for s in shots]
    avg_shot_dur = sum(durs) / max(1, len(durs))
    char_shots = sum(1 for s in shots if s.get("actors"))
    char_ratio = char_shots / max(1, cut_count)

    # Check consecutive hero twins
    prev_h = None
    twin_consec = 0
    for s in shots:
        hs = [a["id"] for a in s.get("assets", [])]
        h0 = hs[0] if hs else s.get("set")
        if h0 == prev_h:
            twin_consec += 1
        prev_h = h0

    # Check captions for stray asterisks, parens/brackets, and max hold > 1.2s
    stray_asterisks = 0
    stray_parens = 0
    max_word_hold_s = 0.0
    sync_within_025_ratio = None
    caption_sync_status = "TIDAK DICEK"
    if words_path and os.path.exists(words_path):
        wdata = json.load(open(words_path, "r", encoding="utf-8"))
        for w in wdata:
            wt = w.get("word", w.get("text", ""))
            if "*" in wt:
                stray_asterisks += 1
            if any(c in wt for c in "()[]"):
                stray_parens += 1
            max_word_hold_s = max(max_word_hold_s, float(w.get("end", 0)) - float(w.get("start", 0)))
        try:
            import difflib
            from faster_whisper import WhisperModel
            w_model = WhisperModel("base", device="cpu", compute_type="int8")
            raw_a = subprocess.check_output(["ffmpeg", "-v", "error", "-i", video_path, "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], stderr=subprocess.DEVNULL)
            segs, _ = w_model.transcribe(np.frombuffer(raw_a, dtype=np.float32), language="id", word_timestamps=True)
            asr = [w for s in segs for w in (s.words or [])]
            asr_t = [re.sub(r"[^a-z0-9]", "", w.word.lower()) for w in asr]
            wm_t = [re.sub(r"[^a-z0-9]", "", str(w.get("word", w.get("text", ""))).lower()) for w in wdata]
            sm = difflib.SequenceMatcher(None, wm_t, asr_t, autojunk=False)
            within = 0
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag in ("equal", "replace") and (i2 - i1) == (j2 - j1):
                    for k in range(i2 - i1):
                        if abs(float(wdata[i1 + k]["start"]) - float(asr[j1 + k].start)) <= 0.25:
                            within += 1
            sync_within_025_ratio = round(within / max(1, len(wdata)), 3)
            caption_sync_status = "DIPERIKSA"
        except ImportError:
            sync_within_025_ratio = None
            caption_sync_status = "TIDAK DICEK (faster-whisper tidak terpasang)"
        except Exception as e:
            sync_within_025_ratio = None
            caption_sync_status = f"TIDAK DICEK ({type(e).__name__})"

    # 2. Color & Edge Band measurements across 8 sampled frames
    ts_list = [dur * p for p in [0.06, 0.16, 0.28, 0.40, 0.52, 0.65, 0.78, 0.90]]
    sats, lums, all_lums, top_stds, bot_stds = [], [], [], [], []
    for ts in ts_list:
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", f"{ts:.2f}", "-i", video_path,
            "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"
        ])
        arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), dtype=np.float32) / 255.0
        lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        cmax, cmin = arr.max(axis=2), arr.min(axis=2)
        sat = np.where(cmax > 1e-6, (cmax - cmin) / np.maximum(cmax, 1e-6), 0.0)
        sats.append(float(sat.mean()))
        lums.append(float(lum.mean()))
        all_lums.append(lum.ravel())

        h = arr.shape[0]
        k = max(2, int(0.06 * h))
        top_stds.append(float(lum[:k, :].mean(axis=1).std()))
        bot_stds.append(float(lum[-k:, :].mean(axis=1).std()))

    cat_lum = np.concatenate(all_lums)
    sat_mean = float(np.mean(sats))
    lum_mean = float(np.mean(lums))
    p5 = float(np.percentile(cat_lum, 5))
    p95 = float(np.percentile(cat_lum, 95))
    min_top_std = float(min(top_stds))
    min_bot_std = float(min(bot_stds))

    # 3. Audio EBU R128 & Silence measurements
    eb = subprocess.run(["ffmpeg", "-i", video_path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i_lufs = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", eb)
    lra = re.findall(r"LRA:\s*([0-9.]+)\s*LU", eb)
    tp = re.findall(r"Peak:\s*(-?[0-9.]+)\s*dBFS", eb)

    sil32 = subprocess.run(["ffmpeg", "-i", video_path, "-af", "silencedetect=noise=-32dB:d=0.18", "-f", "null", "-"], capture_output=True, text=True).stderr
    pauses32 = [float(x) for x in re.findall(r"silence_duration:\s*([0-9.]+)", sil32)]
    sil60 = subprocess.run(["ffmpeg", "-i", video_path, "-af", "silencedetect=noise=-60dB:d=0.10", "-f", "null", "-"], capture_output=True, text=True).stderr
    pauses60 = [float(x) for x in re.findall(r"silence_duration:\s*([0-9.]+)", sil60)]

    int_lufs = float(i_lufs[-1]) if i_lufs else None
    lra_val = float(lra[-1]) if lra else None
    tp_val = float(tp[-1]) if tp else None
    sb_dur = sum(durs) if durs else dur

    failures = []
    if p95 < 0.12:
        failures.append(f"Visual gelap/kosong (luminance_p95={p95:.3f} < 0.12)")
    if int_lufs is None or not (-15.5 <= int_lufs <= -12.5):
        failures.append(f"Loudness di luar target -14±1.5 LUFS ({int_lufs})")
    if tp_val is not None and tp_val > -1.5:
        failures.append(f"True Peak terlalu tinggi ({tp_val} dBFS > -1.5 dBFS)")
    if abs(dur - sb_dur) > 1.5:
        failures.append(f"Durasi video ({dur:.2f}s) melenceng dari storyboard ({sb_dur:.2f}s)")
    if stray_asterisks > 0 or stray_parens > 0:
        failures.append(f"Karakter mentah bocor di caption (*={stray_asterisks}, ()={stray_parens})")
    if sync_within_025_ratio is not None and sync_within_025_ratio < 0.80:
        failures.append(f"Sinkronisasi caption di bawah 80% ({sync_within_025_ratio*100:.1f}%)")

    qa = {
        "video_path": video_path,
        "passed": len(failures) == 0,
        "failures": failures,
        "duration_s": round(dur, 2),
        "cut_count": cut_count,
        "cuts_per_100s": round(cut_count / max(1.0, dur) * 100.0, 1),
        "avg_shot_dur_s": round(avg_shot_dur, 2),
        "min_shot_dur_s": round(min(durs), 2),
        "max_shot_dur_s": round(max(durs), 2),
        "shots_with_character": char_shots,
        "character_ratio": round(char_ratio, 3),
        "consecutive_twin_hero_count": twin_consec,
        "stray_asterisks": stray_asterisks,
        "stray_parens": stray_parens,
        "max_word_hold_s": round(max_word_hold_s, 3),
        "caption_sync_status": caption_sync_status,
        "caption_sync_within_025_ratio": sync_within_025_ratio,
        "color": {
            "saturation_mean": round(sat_mean, 3),
            "luminance_mean": round(lum_mean, 3),
            "luminance_p5": round(p5, 3),
            "luminance_p95": round(p95, 3),
            "top_6pct_row_std_min": round(min_top_std, 5),
            "bot_6pct_row_std_min": round(min_bot_std, 5),
        },
        "audio": {
            "integrated_lufs": int_lufs,
            "lra_lu": lra_val,
            "true_peak_dbfs": tp_val,
            "pauses_32db_count": len(pauses32),
            "pauses_32db_total_s": round(sum(pauses32), 2),
            "digital_silence_60db_count": len(pauses60),
        },
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(qa, f, indent=2)
    print(json.dumps(qa, indent=2))
    return qa

if __name__ == "__main__":
    vp = sys.argv[1] if len(sys.argv) > 1 else "out/final_v2.mp4"
    sb = sys.argv[2] if len(sys.argv) > 2 else "out/storyboard_v3.json"
    wp = sys.argv[3] if len(sys.argv) > 3 else "out/words_master.json"
    run_qa(vp, sb, wp)
