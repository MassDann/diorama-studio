#!/usr/bin/env python3
"""HTML5 Three.js + 2D HUD Headless Renderer (Chrome/Edge WebGL -> FFmpeg MP4 + Preview Sheet).

Replaces Blender completely with deterministic 30 FPS WebGL frame streaming over localhost WebSocket.
"""
import asyncio
import base64
import glob
import io
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
import time
from aiohttp import web, WSMsgType
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_WEB_DIR = os.path.join(HERE, "web", "engine")


def ensure_ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    local_app = os.environ.get("LOCALAPPDATA", "")
    for c in glob.glob(os.path.join(local_app, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin"), recursive=True):
        if os.path.exists(os.path.join(c, "ffmpeg.exe")):
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")
            return


def find_browser_exe() -> str:
    env_bin = os.environ.get("CHROME_BIN", "").strip()
    if env_bin and os.path.exists(env_bin):
        return env_bin
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for p in candidates:
        if p and os.path.exists(p):
            return p
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("Chrome / Chromium / Microsoft Edge tidak ditemukan untuk merender WebGL Three.js.")


def _spawn_headless_browser(url: str, debug_log=None):
    browser_exe = find_browser_exe()
    tmp_profile = tempfile.mkdtemp(prefix="chr_diorama_")
    cmd = [
        browser_exe,
        "--headless=new",
        f"--user-data-dir={tmp_profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-gpu-sandbox",
        "--use-gl=angle",
        "--enable-unsafe-swiftshader",
        "--mute-audio",
        "--hide-scrollbars",
        "--window-size=1080,1920",
    ]
    if os.name != "nt":
        cmd.extend([
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--use-angle=swiftshader",
        ])
    cmd.append(url)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    err_dst = open(debug_log, "w", encoding="utf-8") if debug_log else subprocess.DEVNULL
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=err_dst,
        creationflags=creationflags,
    )
    return proc, tmp_profile, err_dst


def _kill_browser(proc, tmp_profile: str, err_dst=None):
    if err_dst and hasattr(err_dst, "close"):
        try:
            err_dst.close()
        except Exception:
            pass
    if proc and proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                proc.kill()
            except Exception:
                pass
    try:
        if proc:
            proc.wait(timeout=3)
    except Exception:
        pass
    if tmp_profile and os.path.exists(tmp_profile):
        shutil.rmtree(tmp_profile, ignore_errors=True)


def _stitch_contact_sheet(thumbs: list, sb_path: str, out_png: str):
    if not thumbs:
        return ""
    sb = {}
    if os.path.exists(sb_path):
        try:
            sb = json.load(open(sb_path, "r", encoding="utf-8"))
        except Exception:
            pass
    shots = sb.get("shots", [])

    cols = 4 if len(thumbs) > 6 else min(3, max(1, len(thumbs)))
    rows = math.ceil(len(thumbs) / cols)
    tw, th = 300, 533
    pad = 16
    hdr_h = 56
    W = cols * tw + (cols + 1) * pad
    H = hdr_h + rows * (th + 28) + (rows + 1) * pad

    sheet = Image.new("RGB", (W, H), (11, 13, 20))
    draw = ImageDraw.Draw(sheet)
    font_hdr = None
    font_cap = None
    for fpath in ("arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            font_hdr = ImageFont.truetype(fpath, 22)
            break
        except Exception:
            pass
    for fpath in ("arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            font_cap = ImageFont.truetype(fpath, 14)
            break
        except Exception:
            pass
    if font_hdr is None:
        font_hdr = ImageFont.load_default()
    if font_cap is None:
        font_cap = font_hdr

    title_txt = f"HTML5 Three.js 3D Preview — {sb.get('title', 'Diorama Shorts')} ({len(thumbs)} Shots)"
    draw.text((pad, 16), title_txt[:95], fill=(245, 184, 46), font=font_hdr)

    for idx, item in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr_h + pad + r * (th + 28 + pad)
        durl = item.get("dataUrl", "")
        if "," in durl:
            raw = base64.b64decode(durl.split(",", 1)[1])
            im = Image.open(io.BytesIO(raw)).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=(42, 48, 68), width=1)
        s_nar = shots[idx].get("narration", "").replace("*", "") if idx < len(shots) else ""
        lbl = f"#{idx+1:02d} {s_nar[:34]}..."
        draw.text((x + 4, y + th + 5), lbl, fill=(203, 213, 225), font=font_cap)

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    sheet.save(out_png, "PNG", optimize=True)
    return out_png


async def _async_thumbs(sb_path: str, words_path: str, out_png: str, timeout_s: float = 95.0):
    done_ev = asyncio.Event()
    result = {"thumbs": [], "errors": []}

    async def handle_sb(req):
        return web.FileResponse(sb_path)

    async def handle_words(req):
        if words_path and os.path.exists(words_path):
            return web.FileResponse(words_path)
        return web.json_response([])

    async def handle_thumbs(req):
        data = await req.json()
        result["thumbs"] = data.get("thumbs", [])
        result["errors"] = data.get("errors", [])
        done_ev.set()
        return web.json_response({"ok": True})

    app = web.Application(client_max_size=32 * 1024 * 1024)
    app.router.add_get("/storyboard.json", handle_sb)
    app.router.add_get("/words.json", handle_words)
    app.router.add_post("/api_capture/thumbs", handle_thumbs)
    app.router.add_static("/engine/", ENGINE_WEB_DIR)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]

    url = f"http://127.0.0.1:{port}/engine/player.html?mode=thumbs&sb=/storyboard.json&words=/words.json"
    dbg_log = out_png + ".browser.log"
    proc, tmp_prof, err_dst = _spawn_headless_browser(url, debug_log=dbg_log)
    try:
        await asyncio.wait_for(done_ev.wait(), timeout=timeout_s)
    finally:
        _kill_browser(proc, tmp_prof, err_dst)
        await runner.cleanup()

    sheet = _stitch_contact_sheet(result["thumbs"], sb_path, out_png)
    return sheet, result["errors"]


def validate_and_render_preview(sb_path: str, job_dir: str):
    """Renders 1 midpoint frame per shot in ~2-4s, stitches preview_sheet.png, and returns (sheet_png, shot_errors)."""
    out_png = os.path.join(job_dir, "preview_sheet.png")
    words_p = os.path.join(job_dir, "words_master.json")
    out = {"sheet": "", "errors": []}

    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            s, errs = loop.run_until_complete(_async_thumbs(sb_path, words_p, out_png))
            out["sheet"] = s
            out["errors"] = errs
        finally:
            loop.close()

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=105)
    return out["sheet"], out["errors"]


async def _async_capture_mp4(
    sb_path: str,
    words_path: str,
    audio_wav: str,
    out_mp4: str,
    render_size: str = "1080x1920",
    fps: int = 30,
    log_cb=None,
    progress_cb=None,
):
    ensure_ffmpeg()
    done_ev = asyncio.Event()
    is_ci = str(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS") or "").lower() == "true"
    scale = 0.50 if ("540" in str(render_size) or is_ci) else 1.0
    state = {"frames": 0, "total": 1, "ok": False, "errors": []}

    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    tmp_mp4 = out_mp4 + ".part.mp4"

    ff_cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
    ]
    if audio_wav and os.path.exists(audio_wav):
        ff_cmd += ["-i", audio_wav]
    ff_cmd += [
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "veryfast",
        "-crf", "19",
        "-r", str(fps),
    ]
    if audio_wav and os.path.exists(audio_wav):
        ff_cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    ff_cmd += ["-movflags", "+faststart", tmp_mp4]

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ff_err_file = tempfile.TemporaryFile(mode="w+b")
    ff_proc = subprocess.Popen(
        ff_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=ff_err_file,
        creationflags=creationflags,
    )

    async def handle_sb(req):
        return web.FileResponse(sb_path)

    async def handle_words(req):
        if words_path and os.path.exists(words_path):
            return web.FileResponse(words_path)
        return web.json_response([])

    t0 = time.time()
    last_report = [0]

    async def handle_meta(req):
        info = await req.json()
        state["total"] = max(1, int(info.get("totalFrames", 1)))
        if log_cb:
            log_cb(f"Streaming {state['total']} frame 3D Three.js ({fps} FPS, scale={scale})...")
        return web.json_response({"ok": True})

    async def handle_frames(req):
        cnt = int(req.query.get("count", "1"))
        raw = await req.read()
        try:
            await asyncio.get_running_loop().run_in_executor(None, ff_proc.stdin.write, raw)
            state["frames"] += cnt
        except Exception as e:
            if log_cb:
                log_cb(f"FFmpeg pipe error: {e}")
            done_ev.set()
            return web.json_response({"ok": False}, status=500)

        f_cnt = state["frames"]
        tot = state["total"]
        if f_cnt - last_report[0] >= fps * 2 or f_cnt >= tot:
            last_report[0] = f_cnt
            pct = 46 + int(46 * f_cnt / tot)
            elapsed = max(0.1, time.time() - t0)
            spd = f_cnt / elapsed
            if log_cb and (f_cnt >= tot or f_cnt % (fps * (2 if is_ci else 4)) < cnt):
                log_cb(f"Progress Three.js: {f_cnt}/{tot} frame ({spd:.1f} fps)")
            if progress_cb:
                progress_cb(min(93, pct), f"Render HTML5 Three.js 3D ({f_cnt}/{tot} frame • {spd:.0f} fps)")
        return web.json_response({"ok": True})

    async def handle_done(req):
        info = await req.json()
        state["errors"] = info.get("errors", [])
        state["ok"] = state["frames"] >= max(1, int(state["total"] * 0.95))
        done_ev.set()
        return web.json_response({"ok": True})

    async def handle_js_error(req):
        info = await req.json()
        print("[capture_srv] JS ERROR:", info, flush=True)
        done_ev.set()
        return web.json_response({"ok": True})

    app = web.Application(client_max_size=32 * 1024 * 1024)
    app.router.add_get("/storyboard.json", handle_sb)
    app.router.add_get("/words.json", handle_words)
    app.router.add_post("/api_capture/meta", handle_meta)
    app.router.add_post("/api_capture/frames", handle_frames)
    app.router.add_post("/api_capture/done", handle_done)
    app.router.add_post("/api_capture/js_error", handle_js_error)
    app.router.add_static("/engine/", ENGINE_WEB_DIR)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]

    sw_q = "&sw=1" if is_ci else ""
    url = (
        f"http://127.0.0.1:{port}/engine/player.html"
        f"?mode=capture&fps={fps}&scale={scale}{sw_q}&ws_port={port}&sb=/storyboard.json&words=/words.json"
    )
    dbg_log = out_mp4 + ".browser.log"
    proc, tmp_prof, err_dst = _spawn_headless_browser(url, debug_log=dbg_log)
    try:
        # Poll done_ev every 1s so a crashed browser fails immediately instead of hanging 25 min!
        deadline = time.time() + 1500.0
        while not done_ev.is_set():
            if proc.poll() is not None and not done_ev.is_set():
                if log_cb:
                    log_cb(f"Browser capture berhenti tak terduga (rc={proc.returncode}).")
                break
            rem = deadline - time.time()
            if rem <= 0:
                raise asyncio.TimeoutError()
            try:
                await asyncio.wait_for(done_ev.wait(), timeout=min(1.0, rem))
            except asyncio.TimeoutError:
                pass
    finally:
        _kill_browser(proc, tmp_prof, err_dst)
        try:
            if ff_proc.stdin:
                ff_proc.stdin.close()
        except Exception:
            pass
        ff_proc.wait(timeout=45)
        ff_err_file.seek(0)
        ff_err = ff_err_file.read()
        ff_err_file.close()
        await runner.cleanup()

    if ff_proc.returncode == 0 and state["ok"] and os.path.exists(tmp_mp4):
        os.replace(tmp_mp4, out_mp4)
        if log_cb:
            log_cb(f"Encode H.264 1080x1920 selesai ({state['frames']} frame).")
        return True

    if os.path.exists(tmp_mp4):
        os.remove(tmp_mp4)
    if log_cb:
        err_tail = (ff_err.decode("utf-8", errors="ignore") if ff_err else "")[-300:]
        blog_tail = ""
        if dbg_log and os.path.exists(dbg_log):
            try:
                blog_tail = open(dbg_log, "r", encoding="utf-8", errors="ignore").read()[-400:]
            except Exception:
                pass
        log_cb(f"GAGAL Render Three.js/FFmpeg (frames={state['frames']}/{state['total']}, rc={ff_proc.returncode}): {err_tail} | browser={blog_tail}")
    return False


def render_mp4(
    sb_path: str,
    words_path: str,
    audio_wav: str,
    out_mp4: str,
    render_size: str = "1080x1920",
    fps: int = 30,
    log_cb=None,
    progress_cb=None,
) -> bool:
    res = {"ok": False}

    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            res["ok"] = loop.run_until_complete(
                _async_capture_mp4(sb_path, words_path, audio_wav, out_mp4, render_size, fps, log_cb, progress_cb)
            )
        finally:
            loop.close()

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=1560)
    return res["ok"]
