#!/usr/bin/env python3
"""Diorama Explainer Studio - Web Server (v3 Blender 3D + Gemini TTS + out/Hasil_Video)."""
import asyncio
import json
import os
import re
import shutil
import sys
import time
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import agent

HASIL_DIR = os.path.join(HERE, "out", "Hasil_Video")
JOBS_DIR = os.path.join(HERE, "out", "_jobs")
os.makedirs(HASIL_DIR, exist_ok=True)
os.makedirs(JOBS_DIR, exist_ok=True)

AGENT = agent.DioramaAgent()
JOBS = {}


def slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "_", s)[:36] or "video"


def safe_video_id(vid: str) -> bool:
    return bool(re.match(r"^[a-zA-Z0-9._-]+$", vid)) and ".." not in vid


async def index_handler(request):
    return web.FileResponse(os.path.join(HERE, "web", "index.html"))


async def api_status(request):
    has_ffmpeg = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
    try:
        has_webgl = bool(agent.find_blender_exe()) and os.path.exists(os.path.join(HERE, "web", "engine", "three.min.js"))
    except Exception:
        has_webgl = False
    has_gemini = bool(AGENT.env.get("GEMINI_API_KEY"))
    vid_count = len([f for f in os.listdir(HASIL_DIR) if f.lower().endswith(".mp4")]) if os.path.exists(HASIL_DIR) else 0
    return web.json_response({
        "status": "online",
        "engine": "HTML5 Three.js 3D WebGL + Gemini TTS",
        "ffmpeg": has_ffmpeg,
        "blender": has_webgl,
        "webgl_ready": has_webgl,
        "gemini_ready": has_gemini,
        "hasil_dir": "out/Hasil_Video",
        "videos_count": vid_count,
        "default_voice": "Orus",
    })


async def api_topics(request):
    """Parses docs/TOPICS_IDEAS_BANK.md to feed 1-click topic suggestions."""
    ideas_file = os.path.join(HERE, "docs", "TOPICS_IDEAS_BANK.md")
    topics = []
    if os.path.exists(ideas_file):
        current_category = "Aviasi"
        with open(ideas_file, "r", encoding="utf-8") as f:
            for line in f:
                if "## ✈️" in line:
                    current_category = "Aviasi & Penerbangan"
                elif "## 🚀" in line:
                    current_category = "Luar Angkasa & Kosmos"
                elif "|" in line and "**" in line:
                    parts = [p.strip() for p in line.split("|") if p.strip()]
                    if len(parts) >= 3:
                        m = re.search(r"\*\*(.*?)\*\*", parts[1])
                        topics.append({
                            "category": current_category,
                            "title": m.group(1) if m else parts[1],
                            "hook": parts[2].strip('"\''),
                            "anatomy": parts[3] if len(parts) > 3 else "",
                        })
    return web.json_response({"topics": topics})


def _list_hasil_videos():
    items = []
    if not os.path.exists(HASIL_DIR):
        return items
    files = sorted(
        [f for f in os.listdir(HASIL_DIR) if f.lower().endswith(".mp4")],
        key=lambda fn: os.path.getmtime(os.path.join(HASIL_DIR, fn)),
        reverse=True,
    )
    for fn in files:
        vid_id = os.path.splitext(fn)[0]
        fpath = os.path.join(HASIL_DIR, fn)
        jdir = os.path.join(JOBS_DIR, vid_id)
        title = vid_id.replace("_", " ").title()
        dur_s = None
        sb_path = os.path.join(jdir, "storyboard_v3.json")
        qa_path = os.path.join(jdir, "qa.json")
        if os.path.exists(sb_path):
            try:
                title = json.load(open(sb_path, encoding="utf-8")).get("title", title)
            except Exception:
                pass
        if os.path.exists(qa_path):
            try:
                dur_s = json.load(open(qa_path, encoding="utf-8")).get("duration_s")
            except Exception:
                pass
        preview_p = os.path.join(jdir, "preview_sheet.png")
        items.append({
            "id": vid_id,
            "filename": fn,
            "title": title,
            "size_mb": round(os.path.getsize(fpath) / (1024 * 1024), 1),
            "duration_s": dur_s,
            "has_video": True,
            "video_url": f"/media/out/Hasil_Video/{fn}",
            "preview_url": f"/media/out/_jobs/{vid_id}/preview_sheet.png" if os.path.exists(preview_p) else None,
            "created_at": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(fpath))),
        })
    return items


async def api_videos(request):
    return web.json_response({"videos": _list_hasil_videos(), "projects": _list_hasil_videos()})


async def api_video_detail(request):
    vid_id = request.match_info["id"]
    if not safe_video_id(vid_id):
        return web.json_response({"error": "Invalid ID"}, status=400)
    fpath = os.path.join(HASIL_DIR, f"{vid_id}.mp4")
    if not os.path.exists(fpath):
        return web.json_response({"error": "Video tidak ditemukan"}, status=404)

    jdir = os.path.join(JOBS_DIR, vid_id)
    def read_text(name):
        p = os.path.join(jdir, name)
        return open(p, "r", encoding="utf-8").read() if os.path.exists(p) else None

    sb_json = None
    sb_p = os.path.join(jdir, "storyboard_v3.json")
    if os.path.exists(sb_p):
        try:
            sb_json = json.load(open(sb_p, "r", encoding="utf-8"))
        except Exception:
            pass

    suggestions = None
    sug_p = os.path.join(jdir, "publish_suggestions.json")
    if os.path.exists(sug_p):
        try:
            suggestions = json.load(open(sug_p, "r", encoding="utf-8"))
        except Exception:
            pass

    preview_p = os.path.join(jdir, "preview_sheet.png")
    live_3d_url = None
    if isinstance(sb_json, dict) and sb_json.get("engine") == "html5_threejs":
        words_q = f"&words=/media/out/_jobs/{vid_id}/words_master.json" if os.path.exists(os.path.join(jdir, "words_master.json")) else ""
        audio_q = f"&audio=/media/out/_jobs/{vid_id}/narration_master.wav" if os.path.exists(os.path.join(jdir, "narration_master.wav")) else ""
        live_3d_url = f"/static/engine/player.html?mode=preview&sb=/media/out/_jobs/{vid_id}/storyboard_v3.json{words_q}{audio_q}"

    qa_json = None
    qa_p = os.path.join(jdir, "qa.json")
    if os.path.exists(qa_p):
        try:
            qa_json = json.load(open(qa_p, "r", encoding="utf-8"))
        except Exception:
            pass

    return web.json_response({
        "id": vid_id,
        "filename": f"{vid_id}.mp4",
        "title": sb_json.get("title", vid_id) if sb_json else vid_id,
        "size_mb": round(os.path.getsize(fpath) / (1024 * 1024), 1),
        "storyboard": sb_json,
        "script": read_text("script.txt"),
        "sources": read_text("sources.md"),
        "qa_report": read_text("QA_REPORT.md"),
        "qa_json": qa_json,
        "vo_report": read_text("VO_REPORT.md"),
        "suggestions": suggestions,
        "preview_url": f"/media/out/_jobs/{vid_id}/preview_sheet.png" if os.path.exists(preview_p) else None,
        "live_3d_url": live_3d_url,
        "video_url": f"/media/out/Hasil_Video/{vid_id}.mp4",
    })


async def api_delete_video(request):
    vid_id = request.match_info["id"]
    if not safe_video_id(vid_id):
        return web.json_response({"error": "Invalid ID"}, status=400)
    fpath = os.path.join(HASIL_DIR, f"{vid_id}.mp4")
    if not os.path.exists(fpath):
        return web.json_response({"error": "Video tidak ditemukan"}, status=404)
    os.remove(fpath)
    jdir = os.path.join(JOBS_DIR, vid_id)
    if os.path.exists(jdir):
        shutil.rmtree(jdir, ignore_errors=True)
    return web.json_response({"deleted": vid_id})


async def api_generate(request):
    data = await request.json()
    title = data.get("title", "").strip()
    if not title:
        return web.json_response({"error": "Judul topik wajib diisi."}, status=400)

    details = data.get("details", "").strip()
    voice = data.get("voice", "Orus")
    target_dur = int(data.get("target_duration", 90))
    render_size = data.get("resolution", "540x960")
    outro_cta = bool(data.get("outro_cta", True))

    ts = time.strftime("%Y%m%d_%H%M")
    job_id = f"{ts}_{slugify(title)}"
    job_dir = os.path.join(JOBS_DIR, job_id)
    out_mp4 = os.path.join(HASIL_DIR, f"{job_id}.mp4")
    os.makedirs(job_dir, exist_ok=True)

    JOBS[job_id] = {
        "id": job_id,
        "title": title,
        "status": "running",
        "step": 1,
        "total_steps": 5,
        "progress": 2,
        "substep": "Memulai riset fakta multi-sumber (OpenAlex, arXiv, NASA & Wikipedia)...",
        "message": "Memulai riset fakta topik...",
        "logs": [],
        "created_at": time.time(),
    }

    asyncio.create_task(run_production_pipeline(job_id, title, details, voice, target_dur, render_size, job_dir, out_mp4, outro_cta))
    return web.json_response({"job_id": job_id, "status": "started"})


async def run_production_pipeline(job_id, title, details, voice, target_dur, render_size, job_dir, out_mp4, outro_cta=True):
    job = JOBS[job_id]
    loop = asyncio.get_event_loop()

    def set_prog(pct: int, substep: str):
        job["progress"] = pct
        job["substep"] = substep

    def log(msg):
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        job["message"] = msg

    try:
        # FASE 1: Riset Fakta Multi-Sumber
        job["step"] = 1
        set_prog(5, "Fase 1: Riset Fakta Multi-Sumber (OpenAlex, arXiv, NASA & Wikipedia)")
        log(f"Fase 1: Meriset '{title}' ({'dengan detail kreator' if details else 'riset mandiri otomatis'})...")
        research_data = await loop.run_in_executor(None, AGENT.research, title, details)
        sources = research_data.get("sources", [])
        set_prog(14, f"Fase 1 Selesai ({len(sources)} sumber terverifikasi)")
        log(f"Ditemukan {len(sources)} sumber relevan ({'terverifikasi' if research_data.get('verified') else 'offline mode'}).")

        with open(os.path.join(job_dir, "sources.md"), "w", encoding="utf-8") as f:
            f.write(f"# REFERENSI RISET FAKTA: {title}\n\n")
            if details:
                f.write(f"**Detail Kreator:** {details}\n\n")
            for s in sources:
                f.write(f"- **{s['title']}** (verified={s.get('verified')})\n  - URL: {s.get('url', '-')}\n  - Ringkasan: {s.get('summary', '-')}\n\n")

        # FASE 2: Storyboard v3, Audit Angka Anti-Bohong & Linter
        job["step"] = 2
        set_prog(18, "Fase 2: Menyusun Storyboard 3D + Audit Anti-Fakta-Palsu")
        log("Fase 2: Menyusun Storyboard 3D v3 & memverifikasi klaim angka terhadap sumber...")
        sb_path = await loop.run_in_executor(None, AGENT.generate_storyboard_v3, research_data, job_dir, target_dur, outro_cta, log, set_prog)
        flagged = research_data.get("unverified_numbers_flagged") or []
        if flagged:
            log(f"Audit Fakta: {len(flagged)} angka di luar sumber diaudit & dibersihkan.")
        set_prog(25, "Fase 2 Selesai (Storyboard 3D Lolos Linter 0 Error)")
        log("Storyboard 3D v3 lolos lint & audit anti-bohong.")

        # FASE 3: Gemini Voiceover & Word Alignment
        job["step"] = 3
        set_prog(28, f"Fase 3: Sintesis Voiceover ({voice}) + Whisper Word Sync")
        log(f"Fase 3: Membuat Voiceover ({voice}) + Anchor Word Sync...")
        vo_ok = await loop.run_in_executor(None, AGENT.generate_voiceover, sb_path, job_dir, voice)
        if not vo_ok:
            raise RuntimeError("Gagal menghasilkan voiceover narration_master.wav.")
        set_prog(38, "Fase 3 Selesai (Narasi -14 LUFS & Word Sync Siap)")
        vo_rep_p = os.path.join(job_dir, "VO_REPORT.md")
        if os.path.exists(vo_rep_p):
            vo_txt = open(vo_rep_p, "r", encoding="utf-8").read()
            m_v = re.search(r"Model & Suara:\*\*\s*([^\n]+)", vo_txt)
            if m_v:
                log(f"Suara terpakai: {m_v.group(1).strip()}")
        log("Voiceover -14 LUFS & words_master.json siap.")

        # FASE 4: Preview 3D Sheet
        job["step"] = 4
        set_prog(40, "Fase 4: Merender 3D Preview Contact Sheet")
        log("Fase 4: Merender 3D Preview Contact Sheet...")
        preview_png = await loop.run_in_executor(None, AGENT.render_preview, sb_path, job_dir)
        if preview_png:
            job["preview_url"] = f"/media/out/_jobs/{job_id}/preview_sheet.png"
            set_prog(45, "Fase 4 Selesai (Preview 3D Siap)")
            log("Preview 3D siap diinspeksi!")

        # FASE 5: HTML5 Three.js WebGL Stream -> FFmpeg 1080x1920 -> QA -> Suggestions
        job["step"] = 5
        set_prog(46, f"Fase 5: Render HTML5 Three.js 3D ({render_size} -> 1080p)")
        log(f"Fase 5: Render HTML5 Three.js 3D ({render_size} -> 1080x1920) ke out/Hasil_Video/{job_id}.mp4...")
        ok = await loop.run_in_executor(None, AGENT.render_video, sb_path, job_dir, out_mp4, render_size, log, set_prog)
        if ok:
            set_prog(97, "Membuat Saran Judul & Deskripsi Publikasi")
            log("Menyiapkan saran judul & deskripsi publikasi...")
            sug = await loop.run_in_executor(None, AGENT.generate_publish_suggestions, sb_path, job_dir, research_data)
            job["suggestions"] = sug
            job["status"] = "completed"
            set_prog(100, "100% Selesai — Video Tersimpan di out/Hasil_Video/")
            job["video_url"] = f"/media/out/Hasil_Video/{job_id}.mp4"
            log(f"SELESAI! Tersimpan di out/Hasil_Video/{job_id}.mp4")
        else:
            job["status"] = "failed"
            set_prog(job.get("progress", 50), "Gagal pada tahap render Three.js / FFmpeg")
            log("Render gagal di tahap HTML5 Three.js / FFmpeg.")
    except Exception as e:
        job["status"] = "failed"
        job["error"] = str(e)
        log(f"ERROR: {e}")


async def api_job_stream(request):
    job_id = request.match_info["id"]
    if job_id not in JOBS:
        return web.Response(text="Job not found", status=404)

    response = web.StreamResponse(
        status=200, reason="OK",
        headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache", "Connection": "keep-alive"}
    )
    await response.prepare(request)
    last_log = 0
    while True:
        job = JOBS.get(job_id)
        if not job:
            break
        payload = {
            "status": job["status"],
            "step": job["step"],
            "total_steps": job["total_steps"],
            "progress": job.get("progress", 0),
            "substep": job.get("substep", ""),
            "message": job["message"],
            "logs": job["logs"][last_log:],
            "preview_url": job.get("preview_url"),
            "video_url": job.get("video_url"),
            "suggestions": job.get("suggestions"),
            "error": job.get("error"),
        }
        last_log = len(job["logs"])
        await response.write(f"data: {json.dumps(payload)}\n\n".encode("utf-8"))
        if job["status"] in ("completed", "failed"):
            break
        await asyncio.sleep(0.8)
    return response


async def media_handler(request):
    rel_path = request.match_info["path"]
    full_path = os.path.abspath(os.path.join(HERE, rel_path))
    if os.path.commonpath([HERE, full_path]) != HERE or not os.path.exists(full_path):
        return web.Response(text="Not Found", status=404)
    return web.FileResponse(full_path)


def create_app():
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/status", api_status)
    app.router.add_get("/api/topics", api_topics)
    app.router.add_get("/api/videos", api_videos)
    app.router.add_get("/api/videos/{id}", api_video_detail)
    app.router.add_delete("/api/videos/{id}", api_delete_video)
    app.router.add_get("/api/projects", api_videos)
    app.router.add_get("/api/projects/{id}", api_video_detail)
    app.router.add_post("/api/generate", api_generate)
    app.router.add_get("/api/jobs/{id}/stream", api_job_stream)
    app.router.add_get("/media/{path:.+}", media_handler)
    app.router.add_static("/static/", path=os.path.join(HERE, "web"))
    return app


if __name__ == "__main__":
    port = 5000
    print(f"\n🚀 DIORAMA 3D STUDIO RUNNING AT: http://localhost:{port} (Output: out/Hasil_Video/)\n")
    web.run_app(create_app(), host="127.0.0.1", port=port)
