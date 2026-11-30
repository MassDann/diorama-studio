#!/usr/bin/env python3
"""Storyboard JSON (+ optional narration audio / word timestamps) -> vertical MP4.

  python make_video.py storyboard.json --preview preview.png      # fast contact sheet, no video
  python make_video.py storyboard.json -o out.mp4                 # full render
  python make_video.py storyboard.json -o out.mp4 --audio narr.mp3 --words words.json

See SKILL.md and references/storyboard-schema.md.
"""
import argparse
import glob
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time

def ensure_ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = glob.glob(
        os.path.join(local_app_data, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin"),
        recursive=True
    )
    for c in candidates:
        if os.path.exists(os.path.join(c, "ffmpeg.exe")) or os.path.exists(os.path.join(c, "ffmpeg")):
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")
            return

ensure_ffmpeg()

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import characters as C   # noqa: E402
import scenes as S       # noqa: E402
import ui as U           # noqa: E402

RES = Image.Resampling
TR = Image.Transform


def ease(u):
    u = min(1.0, max(0.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


# ---------------------------------------------------------------- timing ----
def tokenize(text):
    """Split narration into caption tokens. *word* or *two words* => highlighted."""
    toks, inside = [], False
    for raw in (text or "").split():
        opens = raw.startswith("*")
        closes = raw.rstrip(".,;:!?\"')").endswith("*")
        clean = raw.replace("*", "")
        if opens:
            inside = True
        if clean:
            toks.append({"text": clean, "hl": inside})
        if closes:
            inside = False
    return toks


def load_words(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("words") or data.get("segments") or []
    out = []
    for w in data:
        t = w.get("word", w.get("text", w.get("w", "")))
        out.append({"text": str(t).strip(), "start": float(w["start"]), "end": float(w["end"])})
    return [w for w in out if w["text"]]


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def _spread(sc):
    """Evenly place caption words inside a scene (used when there are no real timestamps)."""
    toks = sc["_tok"]
    if not toks:
        sc["_words"] = []
        return
    a, b = sc["_start"] + 0.12, sc["_end"] - 0.25
    b = max(b, a + 0.3 * len(toks))
    wts = [len(t["text"]) + 3 for t in toks]
    tot, t = float(sum(wts)), a
    words = []
    for tk, w in zip(toks, wts):
        d = (b - a) * w / tot
        words.append(dict(text=tk["text"], hl=tk["hl"], start=t, end=t + d))
        t += d
    sc["_words"] = words


def resolve_timing(scs, words, audio_dur, tail=0.8):
    for sc in scs:
        sc["_tok"] = tokenize(sc.get("narration", ""))
    ntok = sum(len(sc["_tok"]) for sc in scs)
    if words:
        if any(not sc["_tok"] for sc in scs):
            raise SystemExit("With --words every scene needs a 'narration' (use a short phrase for beats).")
        M = len(words)
        if M != ntok:
            print(f"[warn] {ntok} caption tokens vs {M} timed words - mapping proportionally "
                  f"(captions stay correct, timing may drift slightly).", file=sys.stderr)
        i = 0
        for sc in scs:
            ws = []
            for tk in sc["_tok"]:
                j = i if M == ntok else int(round(i * (M - 1) / max(1, ntok - 1)))
                ws.append(dict(text=tk["text"], hl=tk["hl"], start=words[j]["start"], end=words[j]["end"]))
                i += 1
            sc["_words"] = ws
        for k, sc in enumerate(scs):
            sc["_start"] = 0.0 if k == 0 else max(scs[k - 1]["_start"] + 0.6, sc["_words"][0]["start"] - 0.08)
        for k, sc in enumerate(scs):
            if k + 1 < len(scs):
                sc["_end"] = scs[k + 1]["_start"]
            else:
                sc["_end"] = max(sc["_words"][-1]["end"] + tail, audio_dur or 0)
    else:
        if audio_dur:
            total = audio_dur + tail
            wts = [max(1, len(sc.get("narration", ""))) if sc["_tok"] else sc.get("duration", 2.0) * 15 for sc in scs]
            durs = [total * w / sum(wts) for w in wts]
        else:
            durs = [sc.get("duration") or max(2.4, len(sc["_tok"]) / 2.6 + 0.6) for sc in scs]
        t = 0.0
        for sc, d in zip(scs, durs):
            sc["_start"], sc["_end"] = t, t + d
            t += d
            _spread(sc)
    return scs[-1]["_end"]


# ---------------------------------------------------------------- scenes ----
def cam_for(sc):
    c = sc.get("camera", "push_in")
    if isinstance(c, str):
        c = {"move": c}
    mv, a = c.get("move", "push_in"), c.get("amount", 0.08)
    fx, fy = c.get("focus", [0.5, 0.5])
    z = c.get("zoom", 1.0)
    if mv == "static":
        return (fx, fy, z), (fx, fy, z)
    if mv == "push_in":
        return (0.5, 0.5, z), (fx, fy, z + a)
    if mv == "pull_out":
        return (fx, fy, z + a), (0.5, 0.5, z)
    if mv == "pan_left":
        return (0.5 + a, fy, z), (0.5 - a, fy, z)
    if mv == "pan_right":
        return (0.5 - a, fy, z), (0.5 + a, fy, z)
    if mv == "pan_up":
        return (fx, 0.5 + a, z), (fx, 0.5 - a, z)
    if mv == "pan_down":
        return (fx, 0.5 - a, z), (fx, 0.5 + a, z)
    if mv == "custom":
        return tuple(c["from"]), tuple(c["to"])
    raise SystemExit(f"unknown camera move '{mv}'")


def expand_cast(sc, info, rng):
    out = []
    hy = info.get("horizon", 0.4)
    for c in sc.get("cast", []):
        if "crowd" in c:
            cr = c["crowd"]
            n = cr.get("n", 6)
            roles = cr.get("roles", [cr.get("role", "civilian")])
            for i in range(n):
                spec = dict(cr.get("spec", {}))
                spec["role"] = roles[i % len(roles)]
                spec["skin"] = rng.choice(C.SKINS)
                spec["flip"] = rng.random() < 0.5
                spec["look"] = rng.uniform(-0.6, 0.6)
                if "hats" in cr:
                    spec["hat"] = cr["hats"][i % len(cr["hats"])]
                if "mood" in cr:
                    spec["mood"] = cr["mood"]
                x = cr.get("x0", 0.08) + (cr.get("x1", 0.92) - cr.get("x0", 0.08)) * (i + 0.5) / n + rng.uniform(-0.02, 0.02)
                h = cr.get("h")
                if "row" in cr:
                    ydesk, h = info["rows"][cr["row"]]
                    y, spec["cut"] = ydesk + 0.004, -0.34
                else:
                    y = cr.get("y", 0.75) + rng.uniform(-0.012, 0.012)
                out.append(dict(spec=C.build_spec(spec), x=x, y=y, h=h, phase=rng.random(), hy=hy))
        else:
            d = dict(c)
            x, y, h = d.pop("x", 0.5), d.pop("y", 0.75), d.pop("h", None)
            if d.pop("seated", False):
                d["cut"] = -0.34
            if "row" in d:
                ydesk, h = info["rows"][d.pop("row")]
                y, d["cut"] = ydesk + 0.004, -0.34
            out.append(dict(spec=C.build_spec(d), x=x, y=y, h=h, phase=rng.random(), hy=hy))
    return out


class SceneRT:
    def __init__(self, idx, sc, W, H, Q, SS, seed):
        self.idx, self.sc = idx, sc
        self.bg, self.fg, self.overlay, self.info = S.build_layers(sc, W, H, Q, SS)
        self.anim_props = self.info.get("anim_props", [])
        rng = random.Random(seed * 1000 + idx)
        self.sprites = []
        for it in expand_cast(sc, self.info, rng):
            h = it["h"]
            if h is None:
                h = 0.30 * max(0.04, it["y"] - it["hy"]) / (0.95 - it["hy"]) if self.info["set"] == "street" else 0.24
            img = C.get_sprite(it["spec"], h * H * Q / 1.1)
            self.sprites.append(dict(img=img, x=it["x"], y=it["y"], phase=it["phase"]))
        self.sprites.sort(key=lambda s: s["y"])
        self.cam = cam_for(sc)


def draw_contact_shadow(frame, cx, cy, rx, ry, alpha=65):
    """Draw a soft translucent contact shadow under character feet or ground props."""
    x0, y0 = int(round(cx - rx)), int(round(cy - ry))
    x1, y1 = int(round(cx + rx)), int(round(cy + ry))
    if x1 <= x0 or y1 <= y0 or x1 <= 0 or y1 <= 0 or x0 >= frame.width or y0 >= frame.height:
        return
    bx0, by0 = max(0, x0), max(0, y0)
    bx1, by1 = min(frame.width, x1), min(frame.height, y1)
    ov = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse([x0 - bx0, y0 - by0, x1 - bx0, y1 - by0], fill=(20, 24, 30, alpha))
    region = frame.crop((bx0, by0, bx1, by1)).convert("RGBA")
    frame.paste(Image.alpha_composite(region, ov).convert("RGB"), (bx0, by0))


def format_clock(clock, tl, dur):
    """Format clock string supporting 'T-00:10' countdown, 'mm:ss', and legacy 'HH:MM'."""
    if not clock:
        return None
    if not isinstance(clock, list):
        return str(clock)
    c0, c1 = str(clock[0]).strip(), str(clock[1]).strip()
    u = min(1.0, max(0.0, tl / dur))
    # Countdown format: "T-00:10" to "T+00:00"
    if c0.startswith("T-") or c0.startswith("T+") or c1.startswith("T-") or c1.startswith("T+"):
        def parse_t(s):
            sign = -1 if s.startswith("T-") else 1
            rest = s[2:]
            parts = [int(p) for p in rest.split(":")]
            return sign * (parts[0] * 60 + parts[1] if len(parts) == 2 else parts[0])
        sec0, sec1 = parse_t(c0), parse_t(c1)
        cur_sec = int(round(sec0 + (sec1 - sec0) * u))
        sign_str = "T-" if cur_sec < 0 else "T+"
        abs_sec = abs(cur_sec)
        return f"{sign_str}{abs_sec // 60:02d}:{abs_sec % 60:02d}"
    # "mm:ss" or "HH:MM"
    try:
        parts0 = [int(p) for p in c0.split(":")]
        parts1 = [int(p) for p in c1.split(":")]
        if len(parts0) == 2 and len(parts1) == 2:
            sec0 = parts0[0] * 60 + parts0[1]
            sec1 = parts1[0] * 60 + parts1[1]
            cur_sec = int(round(sec0 + (sec1 - sec0) * u))
            return f"{cur_sec // 60:02d}:{cur_sec % 60:02d}"
    except Exception:
        pass
    return str(clock[0])


def render_frame(rt, t, W, H, Q, captions=True):
    sc = rt.sc
    start, end = sc["_start"], sc["_end"]
    tl, dur = t - start, max(0.001, end - start)
    u = ease(tl / dur)
    (fx, fy, fz), (tx, ty, tz) = rt.cam
    cx, cy, z = fx + (tx - fx) * u, fy + (ty - fy) * u, fz + (tz - fz) * u
    bw, bh = W * Q / z, H * Q / z
    cw, ch = rt.bg.size
    x0 = min(max(0.0, (cx + 0.15) * W * Q - bw / 2), cw - bw)
    y0 = min(max(0.0, (cy + 0.15) * H * Q - bh / 2), ch - bh)
    box = (x0, y0, x0 + bw, y0 + bh)
    frame = rt.bg.transform((W, H), TR.EXTENT, box, RES.BILINEAR)
    f = W / bw
    amp = sc.get("bob", 1.0) * 0.0035 * H

    # 1. Contact shadows under characters
    if rt.info.get("set") not in ("space", "sky", "cockpit"):
        for sp in rt.sprites:
            vx = ((sp["x"] + 0.15) * W * Q - x0) * f
            vy = ((sp["y"] + 0.15) * H * Q - y0) * f
            sh_w = sp["img"].width * 0.28 * f
            sh_h = sp["img"].width * 0.08 * f
            draw_contact_shadow(frame, vx, vy, sh_w, sh_h, alpha=70)

    # 2. Characters
    for sp in rt.sprites:
        vx = ((sp["x"] + 0.15) * W * Q - x0) * f
        vy = ((sp["y"] + 0.15) * H * Q - y0) * f
        img = sp["img"]
        if abs(f - 1.0) > 0.01:
            img = img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), RES.BILINEAR)
        bob = math.sin(2 * math.pi * (t * 0.75 + sp["phase"])) * amp
        px, py = int(vx - img.width / 2), int(vy - img.height + bob)
        if px > W or px + img.width < 0 or py > H or py + img.height < 0:
            continue
        frame.paste(img, (px, py), img)

    # 3. Animated Props (bg & fg)
    for ap in rt.anim_props:
        pr = ap["pr"]
        anim = pr.get("anim", {})
        u_p = ease(tl / dur) if anim.get("ease", "inout") == "inout" else min(1.0, max(0.0, tl / dur))
        # move
        if "move" in anim:
            m0, m1 = anim["move"]
            cur_x = m0[0] + (m1[0] - m0[0]) * u_p
            cur_y = m0[1] + (m1[1] - m0[1]) * u_p
        else:
            cur_x = pr.get("x", 0.5)
            cur_y = pr.get("y", 0.7)
        # rotate
        rot = 0.0
        if "rotate" in anim:
            r_cfg = anim["rotate"]
            rot = (r_cfg[0] + (r_cfg[1] - r_cfg[0]) * u_p) if isinstance(r_cfg, (list, tuple)) else float(r_cfg)
        # scale
        sc_fac = 1.0
        if "scale" in anim:
            s_cfg = anim["scale"]
            sc_fac = (s_cfg[0] + (s_cfg[1] - s_cfg[0]) * u_p) if isinstance(s_cfg, (list, tuple)) else float(s_cfg)
        # viewport position
        vx = ((cur_x + 0.15) * W * Q - x0) * f
        vy = ((cur_y + 0.15) * H * Q - y0) * f
        sp_img = ap["sprite"]
        tot_scale = f * sc_fac
        if abs(tot_scale - 1.0) > 0.01:
            nw = max(1, int(round(sp_img.width * tot_scale)))
            nh = max(1, int(round(sp_img.height * tot_scale)))
            sp_img = sp_img.resize((nw, nh), RES.BILINEAR)
        anc_y = int(round(ap["anchor"][1] * tot_scale))
        if abs(rot) > 0.1:
            sp_img = sp_img.rotate(-rot, resample=RES.BICUBIC, expand=True)
        # contact shadow for ground props
        if rt.info.get("set") in ("airfield", "street", "launchpad") and cur_y > 0.55:
            draw_contact_shadow(frame, vx, vy, sp_img.width * 0.32, sp_img.width * 0.09, alpha=55)
        px = int(round(vx - sp_img.width / 2))
        py = int(round(vy - anc_y))
        if px <= W and px + sp_img.width >= 0 and py <= H and py + sp_img.height >= 0:
            frame.paste(sp_img, (px, py), sp_img)

    # 4. Foreground layer
    if rt.fg is not None:
        fgt = rt.fg.transform((W, H), TR.EXTENT, box, RES.BILINEAR)
        frame.paste(fgt, (0, 0), fgt)
    frame.paste(rt.overlay, (0, 0), rt.overlay)

    # 5. UI Elements + Top-Right Channel Watermark
    wm = U.watermark_image(U.DEFAULT_WATERMARK, W)
    frame.paste(wm, (max(8, W - wm.width - int(18 * W / 480.0)), int(0.020 * H)), wm)
    ytop = int(0.045 * H)
    label = sc.get("label")
    if label:
        chip = U.chip_image(label, W)
        chip = U.scaled(chip, 0.86 + 0.14 * ease(tl / 0.18))
        frame.paste(chip, ((W - chip.width) // 2, ytop), chip)
        ytop += chip.height + int(0.008 * H)
    clock = sc.get("clock")
    if clock:
        txt = format_clock(clock, tl, dur)
        if txt:
            cimg = U.chip_image(txt, W, small=True)
            frame.paste(cimg, ((W - cimg.width) // 2, ytop), cimg)
    if captions:
        words = sc["_words"]
        cur = None
        for i, w in enumerate(words):
            if w["start"] <= t:
                nxt = words[i + 1]["start"] if i + 1 < len(words) else 1e9
                hold = max(w["end"], min(nxt, w["end"] + 0.35))
                cur = w if t < hold else None
            else:
                break
        if cur:
            img = U.caption_image(cur["text"], W, cur["hl"])
            img = U.scaled(img, 0.82 + 0.18 * ease((t - cur["start"]) / 0.09))
            frame.paste(img, ((W - img.width) // 2, int(0.80 * H - img.height / 2)), img)
    return frame


# ----------------------------------------------------------------- audio ----
def start_ffmpeg(out, W, H, fps, T, audio, music, music_vol, sfx, duck=True):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    idx, parts, mix = 1, [], []
    nar = mus = None
    if audio:
        cmd += ["-i", audio]
        nar, idx = idx, idx + 1
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        mus, idx = idx, idx + 1
    sfx_idx = []
    for s in sfx:
        cmd += ["-i", s["file"]]
        sfx_idx.append((idx, s))
        idx += 1
    if nar is not None:
        if music and duck:
            parts.append(f"[{nar}:a]aresample=44100,asplit=2[n1][n2]")
        else:
            parts.append(f"[{nar}:a]aresample=44100[n1]")
        mix.append("[n1]")
    if mus is not None:
        parts.append(f"[{mus}:a]aresample=44100,volume={music_vol},afade=t=in:d=1,"
                     f"afade=t=out:st={max(0, T - 1.5):.2f}:d=1.5[m0]")
        if nar is not None and duck:
            parts.append("[m0][n2]sidechaincompress=threshold=0.03:ratio=12:attack=20:release=500[m1]")
            mix.append("[m1]")
        else:
            mix.append("[m0]")
    for i, s in sfx_idx:
        ms = int(float(s.get("at", 0)) * 1000)
        parts.append(f"[{i}:a]aresample=44100,adelay={ms}|{ms},volume={s.get('volume', 0.8)}[s{i}]")
        mix.append(f"[s{i}]")
    if mix:
        parts.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,alimiter=limit=0.95[aout]")
        cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-map", "0:v", "-an"]
    cmd += ["-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# ------------------------------------------------------------------ main ----
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard")
    ap.add_argument("-o", "--out", default="out.mp4")
    ap.add_argument("--size", help="WxH, default 720x1280 (use 1080x1920 for final)")
    ap.add_argument("--fps", type=int)
    ap.add_argument("--audio")
    ap.add_argument("--words")
    ap.add_argument("--music")
    ap.add_argument("--preview", metavar="PNG", help="render one frame per scene into a contact sheet and exit")
    ap.add_argument("--font")
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--ss", type=int, default=2, help="supersampling (1 = faster / less RAM)")
    ap.add_argument("--quality", type=float, default=1.25, help="background canvas resolution multiplier")
    a = ap.parse_args()

    base = os.path.dirname(os.path.abspath(a.storyboard))
    sb = json.load(open(a.storyboard, encoding="utf-8"))

    def rel(p):
        return p if (p is None or os.path.isabs(p)) else os.path.join(base, p)

    size = a.size or sb.get("size", "720x1280")
    W, H = (int(v) for v in size.lower().split("x"))
    fps = a.fps or sb.get("fps", 30)
    audio, words_p = rel(a.audio or sb.get("audio")), rel(a.words or sb.get("words"))
    music, mvol = rel(a.music or sb.get("music")), sb.get("music_volume", 0.14)
    sfx = [dict(s, file=rel(s["file"])) for s in sb.get("sfx", [])]
    captions = sb.get("captions", True) and not a.no_captions
    U.find_font(a.font or rel(sb.get("font")))

    scs = sb["scenes"]
    audio_dur = probe_duration(audio) if (audio and os.path.exists(audio)) else None
    words = load_words(words_p) if (words_p and os.path.exists(words_p)) else None
    T = resolve_timing(scs, words, audio_dur)
    seed = sb.get("seed", 1)
    print(f"{len(scs)} scenes, {T:.1f}s, {W}x{H}@{fps}", file=sys.stderr)

    if a.preview:
        thumbs = []
        for i, sc in enumerate(scs):
            rt = SceneRT(i, sc, W, H, a.quality, a.ss, seed)
            t = sc["_start"] + 0.55 * (sc["_end"] - sc["_start"])
            fr = render_frame(rt, t, W, H, a.quality, captions)
            th = fr.resize((240, int(240 * H / W)), RES.LANCZOS)
            ImageDraw.Draw(th).text((6, th.height - 14), f"#{i + 1}  {sc['_end'] - sc['_start']:.1f}s", fill=(255, 255, 255))
            thumbs.append(th)
            print(f"  scene {i + 1}/{len(scs)} ok", file=sys.stderr)
        cols = 5
        rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGB", (cols * 240, rows * thumbs[0].height), (20, 20, 20))
        for i, th in enumerate(thumbs):
            sheet.paste(th, ((i % cols) * 240, (i // cols) * th.height))
        sheet.save(a.preview)
        print(f"preview -> {a.preview}")
        return

    proc = start_ffmpeg(a.out, W, H, fps, T, audio, music, mvol, sfx)
    nframes = int(math.ceil(T * fps))
    k, rt, t0 = 0, None, time.time()
    for n in range(nframes):
        t = n / fps
        while k + 1 < len(scs) and t >= scs[k]["_end"]:
            k += 1
        if rt is None or rt.idx != k:
            rt = None
            rt = SceneRT(k, scs[k], W, H, a.quality, a.ss, seed)
        fr = render_frame(rt, t, W, H, a.quality, captions)
        try:
            proc.stdin.write(fr.tobytes())
        except BrokenPipeError:
            break
        if n % 90 == 0:
            el = time.time() - t0
            print(f"  frame {n}/{nframes}  ({el:.0f}s elapsed)", file=sys.stderr)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ffmpeg failed")
    print(f"done -> {a.out}")


if __name__ == "__main__":
    main()
