#!/usr/bin/env python3
"""Orkestrator Cloud Autopilot untuk Diorama Studio v4 (GitHub Actions / Cron / Lokal).

Alur:
1. Ambil 1 topik 'pending' dari topics_queue.json (atau buat topik baru otomatis via Gemini jika antrean habis).
2. Jalankan pipeline penuh DioramaAgent: Riset -> Storyboard 3D -> VO Orus -> Preview + Strict Box3 & Vision QA.
3. Blokir upload otomatis jika masih ada error Box3 keras (video cacat TIDAK PERNAH ter-upload).
4. Render MP4 1080x1920 @ 30 FPS -> buat saran judul/deskripsi/hashtag.
5. (Opsional) Upload otomatis ke YouTube Shorts (resumable OAuth2) + kirim preview & MP4 ke Telegram.
6. Simpan ringkasan ke out/latest_run.json dan perbarui status antrean topics_queue.json.
"""
import argparse
import datetime as dt
import http.server
import json
import os
import re
import shutil
import sys
import urllib.parse
import webbrowser
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import agent
import html3d_renderer

HASIL_DIR = os.path.join(HERE, "out", "Hasil_Video")
JOBS_DIR = os.path.join(HERE, "out", "_jobs")
DEFAULT_QUEUE_PATH = os.path.join(HERE, "topics_queue.json")
LATEST_RUN_PATH = os.path.join(HERE, "out", "latest_run.json")
YOUTUBE_MAX_TITLE = 95
TELEGRAM_MAX_BYTES = 49 * 1024 * 1024
OAUTH_PORT = 8765


def slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "_", s)[:36] or "video"


def now_iso_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_queue(queue_path: str) -> list:
    if not os.path.exists(queue_path):
        return []
    with open(queue_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Format {queue_path} harus berupa array JSON.")
    return data


def save_queue(queue_path: str, queue: list):
    tmp = queue_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, queue_path)


def _generate_fresh_topic(ag: agent.DioramaAgent, existing_titles: list, default_duration: int) -> dict:
    existing_block = "\n".join(f"- {t}" for t in existing_titles[-40:])
    prompt = (
        "Usulkan 1 topik video YouTube Shorts edukasi sains / aviasi / antariksa / teknik sipil / kelautan "
        "yang viral, penasaran, dan sangat cocok divisualisasikan dalam animasi 3D diorama cutaway.\n"
        f"JANGAN mengulang topik berikut:\n{existing_block or '(belum ada)'}\n\n"
        "Kembalikan JSON object persis:\n"
        '{"title": "Judul pertanyaan Bahasa Indonesia <=65 karakter", "details": "Fokus mekanisme visual 3D singkat"}'
    )
    res = ag._gemini_json(prompt, timeout=30)
    if isinstance(res, dict) and str(res.get("title", "")).strip():
        return {
            "id": f"auto_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M')}",
            "title": str(res["title"]).strip(),
            "details": str(res.get("details") or "").strip(),
            "duration": int(default_duration),
            "voice": "Orus",
            "status": "pending",
            "video_file": None,
            "youtube_url": None,
            "ran_at": None,
            "error": None,
        }
    raise RuntimeError("Antrean topics_queue.json habis dan Gemini tidak menghasilkan topik baru.")


def pick_next_topic(queue_path: str, custom_topic: str = None, custom_details: str = "", default_duration: int = 60, ag: agent.DioramaAgent = None):
    queue = load_queue(queue_path)
    if custom_topic and custom_topic.strip():
        item = {
            "id": f"manual_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M')}",
            "title": custom_topic.strip(),
            "details": (custom_details or "").strip(),
            "duration": int(default_duration),
            "voice": "Orus",
            "status": "pending",
            "video_file": None,
            "youtube_url": None,
            "ran_at": None,
            "error": None,
        }
        return item, queue, None

    for idx, entry in enumerate(queue):
        if isinstance(entry, dict) and entry.get("status", "pending") == "pending" and str(entry.get("title", "")).strip():
            return entry, queue, idx

    if ag is None:
        ag = agent.DioramaAgent()
    existing = [str(e.get("title", "")).strip() for e in queue if isinstance(e, dict) and e.get("title")]
    new_item = _generate_fresh_topic(ag, existing, default_duration)
    queue.append(new_item)
    return new_item, queue, len(queue) - 1


def build_youtube_metadata(title: str, description: str, env: dict, now_utc: dt.datetime = None) -> dict:
    clean_title = (title or "Fakta Sains 3D").strip()
    if "#shorts" not in clean_title.lower() and len(clean_title) <= YOUTUBE_MAX_TITLE - 8:
        clean_title = f"{clean_title} #Shorts"
    clean_title = clean_title[:YOUTUBE_MAX_TITLE].strip()

    clean_desc = (description or clean_title).strip()
    if "#shorts" not in clean_desc.lower():
        clean_desc = f"{clean_desc}\n\n#Shorts #Edukasi #Sains"

    privacy = (env.get("YOUTUBE_PRIVACY") or "private").strip().lower()
    if privacy not in ("private", "unlisted", "public"):
        privacy = "private"

    status = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
    }
    offset_raw = str(env.get("YOUTUBE_PUBLISH_OFFSET_HOURS") or "").strip()
    if offset_raw:
        try:
            offset_h = float(offset_raw)
        except ValueError:
            offset_h = 0.0
        if offset_h > 0:
            base = now_utc or dt.datetime.now(dt.timezone.utc)
            pub_dt = (base + dt.timedelta(hours=offset_h)).replace(microsecond=0)
            status["privacyStatus"] = "private"
            status["publishAt"] = pub_dt.isoformat().replace("+00:00", "Z")

    return {
        "snippet": {
            "title": clean_title,
            "description": clean_desc[:4900],
            "categoryId": "27",
            "defaultLanguage": "id",
            "defaultAudioLanguage": "id",
        },
        "status": status,
    }


def upload_to_youtube(mp4_path: str, title: str, description: str, env: dict) -> str:
    client_id = (env.get("YOUTUBE_CLIENT_ID") or "").strip()
    client_secret = (env.get("YOUTUBE_CLIENT_SECRET") or "").strip()
    refresh_token = (env.get("YOUTUBE_REFRESH_TOKEN") or "").strip()
    if not (client_id and client_secret and refresh_token):
        print("[YouTube] Dilewati (kredensial OAuth belum diisi di env/secrets).", flush=True)
        return ""

    tok_r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if tok_r.status_code != 200:
        raise RuntimeError(f"Gagal menukar YouTube refresh token (HTTP {tok_r.status_code}).")
    access_token = tok_r.json().get("access_token")
    if not access_token:
        raise RuntimeError("Respons OAuth YouTube tidak berisi access_token.")

    metadata = build_youtube_metadata(title, description, env)
    file_size = os.path.getsize(mp4_path)
    init_r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(file_size),
        },
        json=metadata,
        timeout=45,
    )
    if init_r.status_code not in (200, 201):
        raise RuntimeError(f"Gagal memulai resumable upload YouTube (HTTP {init_r.status_code}).")
    upload_url = init_r.headers.get("Location")
    if not upload_url:
        raise RuntimeError("Header Location tidak ditemukan pada respons upload YouTube.")

    with open(mp4_path, "rb") as vf:
        up_r = requests.put(
            upload_url,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(file_size),
            },
            data=vf,
            timeout=300,
        )
    if up_r.status_code not in (200, 201):
        raise RuntimeError(f"Gagal mengunggah file MP4 ke YouTube (HTTP {up_r.status_code}).")
    vid_id = up_r.json().get("id", "")
    if not vid_id:
        raise RuntimeError("Upload YouTube selesai tanpa video ID.")
    url = f"https://youtube.com/shorts/{vid_id}"
    print(f"[YouTube] Upload berhasil ({metadata['status']['privacyStatus']}): {url}", flush=True)
    return url


def format_telegram_caption(title: str, description: str, youtube_url: str = "", qa_summary: str = "") -> str:
    lines = [f"Diorama Shorts siap: {title}"]
    if youtube_url:
        lines.append(f"YouTube: {youtube_url}")
    if qa_summary:
        lines.append(qa_summary.strip())
    if description:
        desc_short = description.strip()
        if len(desc_short) > 550:
            desc_short = desc_short[:547] + "..."
        lines.append("")
        lines.append(desc_short)
    text = "\n".join(lines).strip()
    return text[:1000]


def notify_telegram(mp4_path: str, preview_png: str, title: str, description: str, youtube_url: str, qa_md_path: str, env: dict) -> bool:
    bot_token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not (bot_token and chat_id):
        print("[Telegram] Dilewati (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID belum diisi).", flush=True)
        return False

    qa_summary = ""
    if qa_md_path and os.path.exists(qa_md_path):
        try:
            for ln in open(qa_md_path, "r", encoding="utf-8").read().splitlines():
                if "Status Gerbang QA" in ln or "Durasi" in ln or "Audio" in ln:
                    qa_summary += ln.replace("**", "").replace("`", "") + "\n"
        except Exception:
            pass

    caption = format_telegram_caption(title, description, youtube_url, qa_summary)
    base_url = f"https://api.telegram.org/bot{bot_token}"
    sent_any = False

    if preview_png and os.path.exists(preview_png):
        with open(preview_png, "rb") as pf:
            r = requests.post(
                f"{base_url}/sendPhoto",
                data={"chat_id": chat_id, "caption": caption},
                files={"photo": ("preview_sheet.png", pf, "image/png")},
                timeout=60,
            )
            if r.status_code == 200:
                sent_any = True
            else:
                print(f"[Telegram] Peringatan sendPhoto gagal (HTTP {r.status_code}).", flush=True)
    else:
        r = requests.post(
            f"{base_url}/sendMessage",
            data={"chat_id": chat_id, "text": caption},
            timeout=30,
        )
        sent_any = r.status_code == 200

    if mp4_path and os.path.exists(mp4_path):
        size_b = os.path.getsize(mp4_path)
        if size_b <= TELEGRAM_MAX_BYTES:
            with open(mp4_path, "rb") as vf:
                r = requests.post(
                    f"{base_url}/sendVideo",
                    data={
                        "chat_id": chat_id,
                        "caption": f"{title}"[:900],
                        "supports_streaming": "true",
                    },
                    files={"video": (os.path.basename(mp4_path), vf, "video/mp4")},
                    timeout=180,
                )
                if r.status_code == 200:
                    sent_any = True
                    print("[Telegram] File MP4 berhasil dikirim ke HP.", flush=True)
                else:
                    print(f"[Telegram] Peringatan sendVideo gagal (HTTP {r.status_code}).", flush=True)
        else:
            print(f"[Telegram] File MP4 ({size_b / (1024*1024):.1f} MB) melebihi batas 49 MB Bot API; hanya preview & link dikirim.", flush=True)
    return sent_any


def produce_one(ag: agent.DioramaAgent, title: str, details: str, duration: int, voice: str = "Orus", render_size: str = "1080x1920") -> dict:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M")
    vid_id = f"{stamp}_{slugify(title)}"
    job_dir = os.path.join(JOBS_DIR, vid_id)
    out_mp4 = os.path.join(HASIL_DIR, f"{vid_id}.mp4")
    os.makedirs(job_dir, exist_ok=True)
    os.makedirs(HASIL_DIR, exist_ok=True)

    def log(msg: str):
        print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

    log(f"Fase 1: Meriset '{title}'...")
    research_data = ag.research(title, details=details)
    log(f"Ditemukan {len(research_data.get('sources') or [])} sumber relevan.")

    log("Fase 2: Menyusun Storyboard 3D v4 + Audit Semantik...")
    sb_path = ag.generate_storyboard_v3(
        research_data,
        job_dir,
        target_duration=int(duration),
        outro_cta=True,
        log_cb=log,
    )

    log(f"Fase 3: Membuat Voiceover ({voice}) + Anchor Word Sync...")
    if not ag.generate_voiceover(sb_path, job_dir, voice=voice):
        raise RuntimeError("Gagal menghasilkan voiceover narration_master.wav.")

    log("Fase 4: Render Preview Sheet + Strict Box3 & Vision QA Gate...")
    sheet_png = ag.render_preview(sb_path, job_dir)
    if not sheet_png or not os.path.exists(sheet_png):
        raise RuntimeError("preview_sheet.png gagal dibuat.")

    # Verifikasi final Box3 keras — hentikan sebelum render MP4/upload jika masih ada error!
    _, final_box3_errs = html3d_renderer.validate_and_render_preview(sb_path, job_dir)
    if final_box3_errs:
        summary = "; ".join(f"{e.get('id')}: {e.get('error')}" for e in final_box3_errs[:4])
        raise RuntimeError(f"Gerbang QA Box3 menolak video sebelum upload ({len(final_box3_errs)} error): {summary}")

    log(f"Fase 5: Render MP4 {render_size} @ 30 FPS...")
    if not ag.render_video(sb_path, job_dir, out_mp4, render_size=render_size, log_cb=log):
        raise RuntimeError("Render MP4 atau QA video gagal.")

    pub = ag.generate_publish_suggestions(sb_path, job_dir, research_data=research_data)
    best_title = (pub.get("titles") or [title])[0]
    best_desc = pub.get("description") or title

    return {
        "video_id": vid_id,
        "video_path": out_mp4,
        "video_rel": os.path.relpath(out_mp4, HERE).replace("\\", "/"),
        "preview_png": os.path.join(job_dir, "preview_sheet.png"),
        "qa_md": os.path.join(job_dir, "QA_REPORT.md"),
        "publish_title": best_title,
        "publish_description": best_desc,
    }


def run_youtube_oauth_wizard(env: dict):
    client_id = (env.get("YOUTUBE_CLIENT_ID") or "").strip()
    client_secret = (env.get("YOUTUBE_CLIENT_SECRET") or "").strip()
    if not (client_id and client_secret):
        print("Isi YOUTUBE_CLIENT_ID dan YOUTUBE_CLIENT_SECRET di file .env terlebih dahulu.")
        sys.exit(1)

    redirect_uri = f"http://localhost:{OAUTH_PORT}/callback"
    captured = {"code": None, "error": None}

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            captured["code"] = (qs.get("code") or [None])[0]
            captured["error"] = (qs.get("error") or [None])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Login berhasil! Tutup tab ini dan kembali ke terminal." if captured["code"] else f"Login gagal: {captured['error']}"
            self.wfile.write(f"<h2>{msg}</h2>".encode("utf-8"))

        def log_message(self, fmt, *args):
            return

    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/youtube.upload",
        "access_type": "offline",
        "prompt": "consent",
    })
    srv = http.server.HTTPServer(("127.0.0.1", OAUTH_PORT), _Handler)
    print(f"Membuka browser untuk otorisasi YouTube sekali pakai...\nJika browser tidak terbuka otomatis, buka:\n{auth_url}\n", flush=True)
    webbrowser.open(auth_url)
    srv.handle_request()
    srv.server_close()

    if not captured["code"]:
        raise RuntimeError(f"Otorisasi YouTube gagal: {captured['error'] or 'tidak ada kode'}")

    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": captured["code"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Penukaran kode OAuth gagal (HTTP {r.status_code}).")
    rt = r.json().get("refresh_token", "")
    if not rt:
        raise RuntimeError("Refresh token tidak diterima. Pastikan prompt=consent dan akun belum terikat tanpa mencabut akses lama.")
    print("\n=== SALIN NILAI INI KE GITHUB SECRET: YOUTUBE_REFRESH_TOKEN ===")
    print(rt)
    print("=================================================================")


def run_self_check(queue_path: str):
    q = load_queue(queue_path)
    assert len(q) >= 1, "topics_queue.json kosong!"
    for item in q:
        for k in ("id", "title", "status"):
            assert k in item, f"Field '{k}' hilang di {item}"
        assert item["status"] in ("pending", "done", "failed"), f"Status tidak valid: {item['status']}"

    fixed_now = dt.datetime(2026, 12, 30, 1, 0, 0, tzinfo=dt.timezone.utc)
    meta_priv = build_youtube_metadata("Kenapa Ban Pesawat Kuat?", "Uji deskripsi", {"YOUTUBE_PRIVACY": "private"}, now_utc=fixed_now)
    assert "#Shorts" in meta_priv["snippet"]["title"]
    assert meta_priv["status"]["privacyStatus"] == "private"
    assert "publishAt" not in meta_priv["status"]

    meta_sched = build_youtube_metadata(
        "Kenapa Ban Pesawat Kuat?",
        "Uji jadwal",
        {"YOUTUBE_PRIVACY": "public", "YOUTUBE_PUBLISH_OFFSET_HOURS": "6"},
        now_utc=fixed_now,
    )
    assert meta_sched["status"]["privacyStatus"] == "private"
    assert meta_sched["status"]["publishAt"] == "2026-12-30T07:00:00Z"

    cap = format_telegram_caption("Judul Uji", "Deskripsi singkat #Shorts", "https://youtube.com/shorts/abc123", "Status: LULUS")
    assert "Judul Uji" in cap and "youtube.com/shorts/abc123" in cap and len(cap) <= 1000

    browser = html3d_renderer.find_browser_exe()
    html3d_renderer.ensure_ffmpeg()
    has_ff = bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))
    print(f"AUTO_PIPELINE_SELF_CHECK_PASSED: queue={len(q)} pending={sum(1 for x in q if x.get('status')=='pending')} browser={os.path.basename(browser)} ffmpeg={has_ff}")


def main():
    parser = argparse.ArgumentParser(description="Diorama Studio v4 — Cloud Autopilot")
    parser.add_argument("--topic", default="", help="Topik kustom (opsional)")
    parser.add_argument("--details", default="", help="Sudut pandang / detail khusus")
    parser.add_argument("--duration", type=int, default=60, help="Target durasi detik")
    parser.add_argument("--voice", default="Orus", help="Suara TTS (default: Orus)")
    parser.add_argument("--render-size", default="1080x1920", help="Resolusi render (default: 1080x1920)")
    parser.add_argument("--queue", default=DEFAULT_QUEUE_PATH, help="Path file antrean topics_queue.json")
    parser.add_argument("--dry-run", action="store_true", help="Hanya tampilkan topik yang akan diproses")
    parser.add_argument("--auth-youtube", action="store_true", help="Wizard OAuth sekali pakai untuk mendapatkan YOUTUBE_REFRESH_TOKEN")
    parser.add_argument("--self-check", action="store_true", help="Uji konfigurasi lokal tanpa menghabiskan kuota API")
    args = parser.parse_args()

    env = agent.load_env()
    if args.self_check:
        run_self_check(args.queue)
        return
    if args.auth_youtube:
        run_youtube_oauth_wizard(env)
        return

    ag = agent.DioramaAgent()
    item, queue, q_idx = pick_next_topic(
        args.queue,
        custom_topic=args.topic or None,
        custom_details=args.details,
        default_duration=args.duration,
        ag=ag,
    )
    if args.dry_run:
        print(json.dumps(item, indent=2, ensure_ascii=False))
        return

    title = item["title"]
    details = args.details or item.get("details") or ""
    duration = int(args.duration or item.get("duration") or 60)
    voice = args.voice or item.get("voice") or "Orus"

    summary = {
        "id": item["id"],
        "title": title,
        "ran_at": now_iso_utc(),
        "status": "failed",
        "video_file": None,
        "youtube_url": None,
        "telegram_sent": False,
        "error": None,
    }
    try:
        res = produce_one(ag, title, details, duration, voice=voice, render_size=args.render_size)
        yt_url = upload_to_youtube(res["video_path"], res["publish_title"], res["publish_description"], env)
        tg_ok = notify_telegram(
            res["video_path"],
            res["preview_png"],
            res["publish_title"],
            res["publish_description"],
            yt_url,
            res["qa_md"],
            env,
        )
        summary.update({
            "status": "done",
            "video_file": res["video_rel"],
            "youtube_url": yt_url or None,
            "telegram_sent": tg_ok,
        })
        if q_idx is not None:
            queue[q_idx].update({
                "status": "done",
                "video_file": res["video_rel"],
                "youtube_url": yt_url or None,
                "ran_at": summary["ran_at"],
                "error": None,
            })
            save_queue(args.queue, queue)
    except Exception as exc:
        summary["error"] = str(exc)
        if q_idx is not None:
            queue[q_idx].update({
                "status": "failed",
                "ran_at": summary["ran_at"],
                "error": str(exc)[:300],
            })
            save_queue(args.queue, queue)
        print(f"[AUTOPILOT GAGAL] {exc}", flush=True)
        os.makedirs(os.path.dirname(LATEST_RUN_PATH), exist_ok=True)
        with open(LATEST_RUN_PATH, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        sys.exit(1)

    os.makedirs(os.path.dirname(LATEST_RUN_PATH), exist_ok=True)
    with open(LATEST_RUN_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"[AUTOPILOT SELESAI] {json.dumps(summary, ensure_ascii=False)}", flush=True)


if __name__ == "__main__":
    main()
