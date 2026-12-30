#!/usr/bin/env python3
"""Autonomous Video Production Agent v4 (Generative HTML5 Three.js 3D + Gemini TTS).

Pipeline:
1. Multi-Source Factual Research (OpenAlex, arXiv, NASA & Wikipedia ID/EN + AI Relevance Gate).
2. Generative HTML5 Three.js Storyboard (custom per-shot 3D WebGL + 2D HUD JS + Anti-Hallucination Audit).
3. Voiceover & Anchor Sync (tts_gemini.py -> Gemini TTS Orus -14 LUFS + Faster-Whisper Word Sync).
4. Fast HTML5 3D Preview Sheet + JS Runtime Auto-Repair (Headless Chrome WebGL).
5. Deterministic 1080x1920 30 FPS WebGL -> FFmpeg H.264/AAC -> out/Hasil_Video/ + QA.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.join(HERE, ".agents", "skills", "diorama-explainer-shorts")
ENGINE_DIR = os.path.join(SKILL_DIR, "scripts")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import html3d_renderer
import qa_video


def find_blender_exe() -> str:
    """Compatibility alias: returns installed Chrome/Edge WebGL renderer executable."""
    return html3d_renderer.find_browser_exe()


def find_python_exe() -> str:
    cand = os.path.join(HERE, ".venv", "Scripts", "python.exe")
    return cand if os.path.exists(cand) else sys.executable


def load_env() -> dict:
    env = dict(os.environ)
    env_file = os.path.join(HERE, ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip("\"'")
                    if v and not env.get(k):
                        env[k] = v
    return env


class DioramaAgent:
    def __init__(self):
        self.env = load_env()
        self.py_exe = find_python_exe()
        self.registry_path = os.path.join(HERE, "assets", "registry.json")
        self.bible_path = os.path.join(SKILL_DIR, "assets", "style_bible.json")
        if os.path.exists(os.path.join(HERE, "assets", "style_bible.json")):
            self.bible_path = os.path.join(HERE, "assets", "style_bible.json")

    @staticmethod
    def _is_english_text(text: str) -> bool:
        """Detect English sentences so narration/labels never slip into English even from EN Wikipedia sources."""
        if not text:
            return False
        en_hits = re.findall(
            r"\b(?:the|is|are|was|were|it|this|that|with|from|which|through|for|has|have|had|after|before|"
            r"into|their|they|them|between|because|while|during|when|where|been|being|also|such|only|now|"
            r"launched|spacecraft|probe|mission|provided|studied|system|moons|outer|beyond|"
            r"entered|human|made|most|distant|against|could|would|should|other|about|first|second|until)\b",
            text.lower(),
        )
        return len(en_hits) >= 2

    def _gemini_json(self, prompt: str, timeout: int = 45, image_path: str = ""):
        api_key = self.env.get("GEMINI_API_KEY", "")
        if not api_key:
            return None
        default_models = [
            "gemini-4-neon",
            "gemini-4-carbon",
            "gemini-4-hydrogen",
            "gemini-3.1-pro-preview",
            "gemini-3-flash-preview",
            "gemini-3.1-flash-lite-preview",
            "gemini-flash-lite-latest",
        ]
        parts = []
        if image_path and os.path.exists(image_path):
            try:
                import base64
                import io
                from PIL import Image
                im = Image.open(image_path).convert("RGB")
                if im.width > 1920:
                    nh = int(im.height * (1920.0 / im.width))
                    im = im.resize((1920, max(1, nh)), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=84)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                parts.append({"inlineData": {"mimeType": "image/jpeg", "data": b64}})
            except Exception:
                pass
        parts.append({"text": prompt})
        if image_path:
            vision_models = [
                "gemini-3-flash-preview",
                "gemini-3.1-pro-preview",
                "gemini-3.1-flash-lite-preview",
                "gemini-flash-lite-latest",
            ]
            prev_v = getattr(self, "_working_vision_models", None) or []
            candidates = prev_v + [m for m in vision_models if m not in prev_v]
        else:
            prev_ok = getattr(self, "_working_text_models", None) or []
            candidates = prev_ok + [m for m in default_models if m not in prev_ok]
        max_attempts = 1
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.25},
        }
        for model in candidates:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            for attempt in range(max_attempts):
                try:
                    r = requests.post(url, json=payload, timeout=timeout)
                    if r.status_code == 200:
                        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                        if txt.startswith("```"):
                            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.I | re.S).strip()
                        try:
                            parsed = json.loads(txt)
                        except json.JSONDecodeError:
                            m = re.search(r"\{.*\}", txt, re.S)
                            if not m:
                                raise
                            parsed = json.loads(m.group(0))
                        if image_path:
                            self._working_vision_models = [model]
                        else:
                            self._working_text_models = [model]
                        return parsed
                    if r.status_code in (400, 404, 429):
                        break
                    if r.status_code in (500, 503):
                        if attempt == 0 and len(candidates) <= 2:
                            time.sleep(0.8)
                            continue
                        break
                except Exception:
                    if attempt == 0:
                        continue
                    break
        return None

    @staticmethod
    def _has_kw(text: str, words) -> bool:
        pat = r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b"
        return bool(re.search(pat, (text or "").lower()))

    @classmethod
    def _classify_topic(cls, title: str) -> dict:
        tl = (title or "").lower()
        is_naval = cls._has_kw(tl, ("kapal induk", "ketapel elektromagnet", "emals", "fujian", "catapult", "carrier"))
        is_moon = cls._has_kw(tl, ("bulan", "moon", "librasi", "libration", "pasang surut", "tidal locking", "sisi jauh")) and not is_naval
        is_iss = cls._has_kw(tl, ("iss", "stasiun luar angkasa", "higiene", "mandi", "kapsul", "spacewalk")) and not is_moon
        is_blackhole = cls._has_kw(tl, ("lubang hitam", "black hole", "blackhole", "horizon peristiwa", "event horizon", "spaghettification", "singularitas"))
        is_space = is_moon or is_iss or is_blackhole or cls._has_kw(tl, ("astronot", "space", "roket", "orbit", "apollo", "voyager", "planet", "antariksa", "bintang", "galaksi", "supernova", "nebula", "kosmos", "tata surya", "lubang cacing", "wormhole", "gravitasi"))
        is_av = cls._has_kw(tl, (
            "pesawat", "roda pendarat", "ban pesawat", "landing gear", "sayap pesawat", "kokpit",
            "jet tempur", "pesawat jet", "aviasi", "avtur", "turbin", "turbofan", "pilot", "boeing",
            "airbus", "penerbangan", "bandara", "lepas landas", "mendarat", "takeoff", "landing",
            "pramugari", "awak kabin", "kabin", "penutup jendela", "jendela pesawat", "runway",
            "holding pattern", "meja lipat", "sandaran kursi"
        )) and not is_naval and not is_space
        is_mc = cls._has_kw(tl, ("atc", "menara kontrol", "kendali misi", "mission control", "apollo 13"))
        is_engine = cls._has_kw(tl, ("turbin", "turbine", "turbofan", "mesin pesawat", "mesin jet"))
        arch = "EMALS_TRACK" if is_naval else ("BLACK_HOLE" if is_blackhole else ("TURBINE_ENGINE" if is_engine else "SCIENCE_PRISM"))
        if cls._has_kw(tl, ("es", "kristal", "salju", "beku", "crystal", "ice")) and not is_av and not is_naval and not is_space:
            arch = "ICE_CRYSTAL"
        elif cls._has_kw(tl, ("kapal selam", "selam", "bawah laut", "submarine")) and not is_naval:
            arch = "SUBMARINE"
        elif cls._has_kw(tl, ("gunung", "gunung berapi", "lava", "vulkan", "vulkanik", "magma", "meletus")):
            arch = "VOLCANO"
        elif cls._has_kw(tl, ("nuklir", "reaktor", "fisi", "fusi")):
            arch = "REACTOR_CORE"
        elif cls._has_kw(tl, ("baterai", "aki", "litium", "mobil listrik")) and not is_naval:
            arch = "BATTERY_CELL"
        elif cls._has_kw(tl, ("roket", "rocket", "peluncuran")):
            arch = "ROCKET_BOOSTER"
        return {"is_naval": is_naval, "is_moon": is_moon, "is_iss": is_iss, "is_blackhole": is_blackhole, "is_space": is_space, "is_av": is_av, "is_mc": is_mc, "is_engine": is_engine, "arch": arch}

    # -------------------------------------------------------------------------
    # FASE 1: RISET FAKTA MULTI-SUMBER (ANTI FAKTA BOHONG)
    # -------------------------------------------------------------------------
    def research(self, title: str, details: str = "") -> dict:
        """Multi-source Wikipedia ID/EN research with strict topical relevance filter (zero off-topic hallucinations)."""
        clean_title = re.sub(r"[^\w\s-]", " ", title).strip()
        stop = {
            "kenapa", "gimana", "mengapa", "bagaimana", "apakah", "rahasia", "fakta", "sejarah", "tentang",
            "cara", "dari", "nol", "dalam", "sedetik", "yang", "terjadi", "jika", "kita", "kami", "aku",
            "kamu", "mereka", "jatuh", "tidak", "bukan", "bisa", "dapat", "akan", "sudah", "saat", "ketika",
            "melihat", "terlihat", "membuat", "bila", "kalau", "hari", "malam", "siang", "pagi", "sore",
            "apa", "mengenai", "punya", "memiliki", "selalu", "ada", "atau", "dan", "detail",
        }
        kw = [w for w in clean_title.split() if len(w) > 2 and w.lower() not in stop]
        if details:
            det_clean = re.sub(r"[^\w\s-]", " ", details).split()
            for w in det_clean:
                if len(w) > 3 and w.lower() not in stop and w not in kw:
                    kw.append(w)
                    if len(kw) >= 8:
                        break
        tl = title.lower()
        tc = self._classify_topic(title)
        is_aviation = tc["is_av"]
        is_space = tc["is_space"]
        is_iss = tc["is_iss"]
        is_blackhole = tc["is_blackhole"]

        queries_id, queries_en = [], []
        if self.env.get("GEMINI_API_KEY"):
            try:
                q_res = self._gemini_json(
                    f'Berikan istilah ensiklopedia Wikipedia paling akurat untuk topik sains/teknik "{title}"'
                    f'{(" dengan fokus: " + details) if details else ""}. '
                    f'Contoh: untuk ban/roda pesawat gunakan ["Roda pendarat", "Ban pesawat"] dan ["Landing gear", "Aircraft tire"]. '
                    f'Kembalikan JSON object: {{"id": ["istilah_id_1", "istilah_id_2"], "en": ["exact_english_term_1", "exact_english_term_2"]}}',
                    timeout=22,
                )
                if isinstance(q_res, dict):
                    queries_id.extend([str(q) for q in q_res.get("id", [])[:3] if q])
                    queries_en.extend([str(q) for q in q_res.get("en", [])[:3] if q])
            except Exception:
                pass

        if is_aviation:
            if self._has_kw(tl, ("bahan bakar", "avtur", "bensin", "fuel", "buang", "membuang", "pembuangan", "jettison")):
                queries_id = ["Avtur", "Pembuangan bahan bakar pesawat", "Pesawat terbang"] + queries_id
                queries_en = ["Fuel dumping", "Aviation fuel"] + queries_en
            else:
                queries_en += ["Aircraft tire", "Landing gear", "Aircraft"]
                queries_id += ["Roda pendarat", "Pesawat terbang"]
        elif is_blackhole:
            queries_id = ["Lubang hitam", "Horizon peristiwa"] + queries_id
            queries_en = ["Black hole", "Spaghettification", "Event horizon"] + queries_en
        elif self._has_kw(tl, ("bintang", "matahari", "rayleigh", "atmosfer", "gerhana")):
            queries_id = ["Bintang", "Hamburan Rayleigh", "Atmosfer Bumi"] + queries_id
            queries_en = ["Rayleigh scattering", "Star", "Daytime sky"] + queries_en
        elif is_iss:
            queries_en += ["Spacecraft", "International Space Station"]
            queries_id += ["Stasiun Luar Angkasa Internasional", "Antariksa"]
        if kw:
            queries_id.append(" ".join(kw[:4]))
            queries_en.append(" ".join(kw[:4]))

        anchor_tokens = {w.lower() for w in kw if len(w) >= 3}
        av_core = {"pesawat", "terbang", "penerbangan", "aviasi", "avtur", "aviation", "aircraft", "airplane", "jet", "landing", "boeing", "airbus", "cockpit", "kokpit", "sayap", "roda pendarat", "jettison", "fuel dumping"}
        sp_core = {"orbit", "space", "astronot", "astronaut", "roket", "rocket", "antariksa", "stasiun", "station", "apollo", "voyager", "kapsul", "spacecraft"}
        if is_aviation:
            anchor_tokens |= av_core
        elif is_iss:
            anchor_tokens |= sp_core

        bad_fiction = (
            "film drama", "film indonesia", "disutradarai oleh", "dibintangi oleh", "tayang perdana",
            "sinetron", "serial televisi", "album studio", "novel karya", "(otomotif)", "(mobil)",
            "(film)", "(novel)", "(musik)", "(sepak bola)", "(permainan)", "(anime)", "(manga)",
        )
        bad_disaster = ("daftar kecelakaan", "daftar insiden", "korban tewas", "tewas dalam kecelakaan")
        wants_fiction = self._has_kw(tl, ("film", "sinetron", "novel", "lagu", "album", "bioskop", "otomotif", "mobil"))
        wants_disaster = self._has_kw(tl, ("kecelakaan", "insiden", "tragedi", "jatuh", "crash"))

        def _is_relevant(ptitle: str, extract: str) -> bool:
            hay = (ptitle + " " + extract[:900]).lower()
            pt_low = ptitle.lower()
            if not wants_fiction and any(bf in hay for bf in bad_fiction):
                return False
            if not wants_disaster and (any(bd in pt_low for bd in bad_disaster) or "daftar kecelakaan" in hay):
                return False
            if is_aviation and not self._has_kw(hay, av_core):
                return False
            if is_iss and not self._has_kw(hay, sp_core):
                return False
            if not anchor_tokens:
                return True
            if len(anchor_tokens) >= 2 and not is_aviation and not is_iss:
                hits = sum(1 for tok in anchor_tokens if self._has_kw(hay, (tok,)))
                return hits >= 2 or self._has_kw(pt_low, anchor_tokens)
            return self._has_kw(hay, anchor_tokens)

        headers = {"User-Agent": "DioramaExplainerStudio/3.0 (local-research-agent)"}
        sources = []
        seen_urls = set()

        for lang, q_list in (("id", queries_id), ("en", queries_en)):
            lang_count = 0
            for term in q_list:
                if lang_count >= 2:
                    break
                try:
                    s_url = f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(term)}&format=json"
                    r = requests.get(s_url, headers=headers, timeout=6)
                    if r.status_code != 200:
                        continue
                    for item in r.json().get("query", {}).get("search", [])[:3]:
                        if lang_count >= 2:
                            break
                        ptitle = item["title"]
                        ex_url = (
                            f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts|info"
                            f"&inprop=url&explaintext=1&exchars=2200&titles={urllib.parse.quote(ptitle)}&format=json"
                        )
                        sr = requests.get(ex_url, headers=headers, timeout=8)
                        if sr.status_code != 200:
                            continue
                        pages = sr.json().get("query", {}).get("pages", {})
                        page_obj = next(iter(pages.values()), {}) if pages else {}
                        extract = (page_obj.get("extract") or "").strip()
                        page_url = page_obj.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(ptitle)}"
                        if extract and page_url not in seen_urls and _is_relevant(ptitle, extract):
                            seen_urls.add(page_url)
                            sources.append({
                                "title": f"[{lang.upper()}] {ptitle}",
                                "url": page_url,
                                "summary": extract,
                                "raw_summary": extract,
                                "verified": True,
                            })
                            lang_count += 1
                except Exception:
                    continue

        # Multi-Source Academic & Official Research (Tier 1: OpenAlex Peer-Reviewed, arXiv, NASA Archive)
        en_query = (queries_en[0] if queries_en else (" ".join(kw[:4]) or clean_title)).strip()
        if en_query:
            # 1) OpenAlex Peer-Reviewed Papers (DOI + Abstract, 100% free)
            try:
                oa_url = f"https://api.openalex.org/works?search={urllib.parse.quote(en_query)}&per-page=4"
                oa_r = requests.get(oa_url, headers=headers, timeout=8)
                if oa_r.status_code == 200:
                    oa_added = 0
                    for w in oa_r.json().get("results", []):
                        if oa_added >= 2:
                            break
                        inv = w.get("abstract_inverted_index")
                        if not isinstance(inv, dict) or not inv:
                            continue
                        abst = " ".join(word for _, word in sorted((pos, word) for word, poses in inv.items() for pos in poses)).strip()
                        w_title = (w.get("title") or "").strip()
                        w_url = w.get("doi") or w.get("id") or ""
                        if w_title and len(abst) >= 120 and w_url and w_url not in seen_urls:
                            seen_urls.add(w_url)
                            sources.append({
                                "title": f"[OPENALEX] {w_title}",
                                "url": w_url,
                                "summary": abst[:1800],
                                "raw_summary": abst[:1800],
                                "verified": True,
                            })
                            oa_added += 1
            except Exception:
                pass

            # 2) arXiv Scientific Preprints (Physics / Astronomy / Aerospace / Engineering)
            try:
                import xml.etree.ElementTree as ET
                ax_url = f"https://export.arxiv.org/api/query?search_query=all:{urllib.parse.quote(en_query)}&max_results=3"
                ax_r = requests.get(ax_url, headers=headers, timeout=8)
                if ax_r.status_code == 200 and "<entry>" in ax_r.text:
                    root = ET.fromstring(ax_r.text)
                    ns = {"a": "http://www.w3.org/2005/Atom"}
                    ax_added = 0
                    for ent in root.findall("a:entry", ns):
                        if ax_added >= 2:
                            break
                        et_el = ent.find("a:title", ns)
                        es_el = ent.find("a:summary", ns)
                        eu_el = ent.find("a:id", ns)
                        e_title = re.sub(r"\s+", " ", (et_el.text or "")).strip() if et_el is not None else ""
                        e_sum = re.sub(r"\s+", " ", (es_el.text or "")).strip() if es_el is not None else ""
                        e_url = (eu_el.text or "").strip() if eu_el is not None else ""
                        if e_title and len(e_sum) >= 120 and e_url and e_url not in seen_urls:
                            seen_urls.add(e_url)
                            sources.append({
                                "title": f"[ARXIV] {e_title}",
                                "url": e_url,
                                "summary": e_sum[:1800],
                                "raw_summary": e_sum[:1800],
                                "verified": True,
                            })
                            ax_added += 1
            except Exception:
                pass

            # 3) NASA Official Media/Knowledge Archive (Tier 1 for Space & Aviation)
            if is_space or is_aviation:
                try:
                    na_url = f"https://images-api.nasa.gov/search?q={urllib.parse.quote(en_query)}&media_type=image&page_size=4"
                    na_r = requests.get(na_url, headers=headers, timeout=8)
                    if na_r.status_code == 200:
                        na_added = 0
                        for it in na_r.json().get("collection", {}).get("items", []):
                            if na_added >= 2:
                                break
                            d0 = (it.get("data") or [{}])[0]
                            n_title = (d0.get("title") or "").strip()
                            n_desc = re.sub(r"<[^>]+>", " ", (d0.get("description") or "")).strip()
                            n_id = (d0.get("nasa_id") or "").strip()
                            n_url = f"https://images.nasa.gov/details/{n_id}" if n_id else ""
                            if n_title and len(n_desc) >= 100 and n_url and n_url not in seen_urls:
                                seen_urls.add(n_url)
                                sources.append({
                                    "title": f"[NASA] {n_title}",
                                    "url": n_url,
                                    "summary": n_desc[:1500],
                                    "raw_summary": n_desc[:1500],
                                    "verified": True,
                                })
                                na_added += 1
                except Exception:
                    pass

        # AI Relevance Gate: prune any stray off-domain articles across all sources (OpenAlex/arXiv/NASA/Wikipedia)
        if len(sources) > 1 and self.env.get("GEMINI_API_KEY"):
            try:
                cand_brief = [{"i": idx, "title": s["title"], "snippet": s["summary"][:280]} for idx, s in enumerate(sources)]
                rel_res = self._gemini_json(
                    f'Pilih indeks sumber (maksimal 5) yang BENAR-BENAR relevan secara ilmiah untuk topik "{title}"'
                    f'{(" (" + details + ")") if details else ""}. '
                    f'Utamakan jurnal/sumber resmi ([OPENALEX], [ARXIV], [NASA]) yang relevan bersama Wikipedia terkait; '
                    f'buang artikel otomotif/mobil, film/hiburan, atau sumber yang melenceng.\n'
                    f'Kandidat: {json.dumps(cand_brief, ensure_ascii=False)}\n'
                    f'Kembalikan JSON: {{"keep": [0, ...]}}',
                    timeout=22,
                )
                if isinstance(rel_res, dict) and isinstance(rel_res.get("keep"), list):
                    kept = [sources[int(k)] for k in rel_res["keep"] if isinstance(k, int) and 0 <= k < len(sources)]
                    if kept:
                        sources = kept
            except Exception:
                pass

        # Translate English extracts (OpenAlex / arXiv / NASA / EN Wikipedia) into Indonesian upfront so downstream narration never leaks English
        en_sources = [s for s in sources if not s["title"].startswith("[ID]") and self._is_english_text(s["summary"])]
        if en_sources and self.env.get("GEMINI_API_KEY"):
            try:
                tr_in = {str(idx): s["summary"][:2000] for idx, s in enumerate(en_sources)}
                tr_res = self._gemini_json(
                    f"Terjemahkan teks referensi ensiklopedia berikut ke Bahasa Indonesia yang akurat dan ringkas. "
                    f"PERTAHANKAN seluruh angka, satuan, tanggal, dan nama tokoh/wahana persis aslinya tanpa mengubah fakta.\n"
                    f"Input JSON: {json.dumps(tr_in, ensure_ascii=False)}\n"
                    f'Kembalikan JSON object mapping index string -> terjemahan Bahasa Indonesia, misal {{"0": "..."}}.',
                    timeout=45,
                )
                if isinstance(tr_res, dict):
                    for idx, src in enumerate(en_sources):
                        val = tr_res.get(str(idx))
                        if isinstance(val, str) and len(val.strip()) > 30 and not self._is_english_text(val):
                            src["summary"] = val.strip()
            except Exception:
                pass

        verified = len(sources) >= 1
        if not sources:
            sources.append({
                "title": f"Catatan Topik (Offline / Tidak Terverifikasi Web): {title}",
                "url": "-",
                "summary": details or f"Topik: {title}. Sumber web tidak terjangkau; narasi harus bersifat kualitatif tanpa mengarang angka atau tanggal.",
                "verified": False,
            })

        return {
            "title": title,
            "details": details,
            "verified": verified,
            "sources": sources,
            "facts": [s["summary"] for s in sources],
        }

    # -------------------------------------------------------------------------
    # FASE 2: GENERATIVE HTML5 THREE.JS STORYBOARD (CUSTOM 3D PER SHOT)
    # -------------------------------------------------------------------------
    def generate_storyboard_v3(self, research_data: dict, job_dir: str, target_duration: int = 90, outro_cta: bool = True, log_cb=None, progress_cb=None) -> str:
        os.makedirs(job_dir, exist_ok=True)
        title = research_data["title"]
        details = research_data.get("details", "")
        facts_block = "\n\n".join(f"- {s['title']}: {s['summary']}" for s in research_data.get("sources", [])[:5])

        n_shots = 18 if target_duration >= 75 else 10
        word_min = 200 if target_duration >= 75 else 105
        word_max = 240 if target_duration >= 75 else 135

        sb = None
        if self.env.get("GEMINI_API_KEY"):
            prompt = f"""Kamu adalah sutradara edukasi sains & Creative Coder Three.js untuk YouTube Shorts 9:16 (1080x1920) bergaya **3D ROBLOX DIORAMA MODERN** (avatar blocky khas Roblox yang keren, dunia 3D cerah & detail, penjelasan cerdas tapi santai untuk semua umur!).
Buat storyboard JSON v4 untuk topik: "{title}".
Detail/sudut pandang user: "{details or '(Kosong - susun penjelasan sains yang seru, mengalir, dan mudah dipahami dari fakta)'}".

FAKTA TERVERIFIKASI (SATU-SATUNYA SUMBER KLAIM):
{facts_block}

GAYA KOMUNIKASI VOICEOVER (STANDAR VIRAL YOUTUBE SHORTS — BIKIN PENONTON BETAH SAMPAI HABIS!):
- Bicara seperti **kreator YouTube Shorts sains viral (gaya Kok Bisa / Zack D. Films / Kurzgesagt Indonesia)** — penuh energi, tajam, santai, cerdas, tidak kaku, dan tidak kekanak-kanakan!
- **STRUKTUR WAJIB VIRAL YOUTUBE SHORTS:**
  1. **SHOT #01 (3-SECOND SCROLL-STOPPER HOOK):** WAJIB buka dengan kalimat mengejutkan/kontras yang bikin orang langsung berhenti scroll! Contoh: *"Pesawat raksasa ini bukan tersesat, tapi sengaja dipaksa berputar di langit!"* atau *"Kalau Matahari lenyap detik ini, kamu baru sadar delapan menit kemudian!"* — DILARANG buka dengan kalimat datar/basi!
  2. **MID-VIDEO RETENTION TWIST (tengah video):** Sisipkan transisi pemicu penasaran seperti *"Tapi tunggu dulu, ini belum bagian paling gilanya..."* atau *"Nah, di sinilah alasan sebenarnya terungkap..."* agar retensi penonton tetap tinggi!
  3. **SHOT TERAKHIR (SPOKEN YOUTUBE SHORTS CTA — WAJIB!):** Tutup video dengan **ajakan lisan natural khas YouTube Shorts** yang relevan dengan topik tanpa menyebut nama channel tertentu! Contoh: *"Mau tau fakta sains keren lainnya? Langsung *like* dan *subscribe* channel ini sekarang!"* (wajib menyebut kata *like* dan *subscribe* secara natural, JANGAN menyebut nama channel!).
- Jelaskan mekanisme sains dengan bahasa lisan yang jernih, analogi sehari-hari yang cerdas, dan kalimat padat (10-15 kata/shot).

API THREE.JS DIORAMA STAGE YANG TERSEDIA DI `setup_js(stage, THREE)` & `update_js(stage, THREE, t, p)`:
- `stage.scene`, `stage.camera`, `stage.u = {{}}` (simpan referensi mesh yang mau dianimasikan di `stage.u`).
- `stage.mat(hexColor, {{roughness, metalness, opacity}})`, `stage.metalMat(hexColor)`, `stage.glassMat(hexColor, opacity)`, & `stage.glowMat(hexColor, intensity, opacity)` — GUNAKAN WARNA CERAH & KONTRAS STUDIO (kuning `#facc15`, biru langit `#38bdf8`, oranye `#fb923c`, hijau segar `#4ade80`, merah coral `#fb7185`, ungu `#a78bfa`).
- `stage.roundedBox(w, h, d, radius, hexColor, opts)` -> mengembalikan THREE.Mesh halus dengan bevel.
- `stage.addPedestal({{x:0, z:0, radius:1.15, color:'#38bdf8'}})` -> dudukan panggung diorama 3D bercincin LED untuk meletakkan model 3D kustom rakitanmu agar punya konteks fisik & tidak melayang telanjang!
- `stage.snapToFloor(obj)` -> panggil pada setiap `THREE.Group` kustom yang menapak tanah/lantai (mobil, gedung, gunung, menara, meja, mesin darat, dll.); atau `stage.allowFloat(obj)` untuk objek yang memang melayang di udara/air/antariksa!
- `stage.addBlackHole({{x:0, y:1.65, z:0, radius:0.9, tiltDeg:18}})` -> Lubang hitam astrofisika 3D lengkap *event horizon*, *photon ring*, piringan akresi plasma berputar & *relativistic jets* (HANYA untuk topik lubang hitam/astrofisika!).
- `stage.addPlanet({{type:'moon'|'mars'|'ringed'|'exoplanet', x:0, y:1.55, z:0, radius:1.35}})` -> Bulan berkawah 3D, Mars, atau Saturnus bercincin (HANYA untuk topik planet/Bulan!).
- `stage.addSatellite({{x:0, y:1.6, z:0, scale:0.9}})` -> Satelit / teleskop antariksa berlapis foil emas & sayap panel surya (HANYA untuk topik satelit/teleskop/orbit!).
- `stage.addSubmarine({{x:0, y:1.35, z:0, scale:0.92}})` -> Kapal selam laut dalam berlapis kubah kaca, lampu sorot bawah air & baling-baling berputar (HANYA untuk topik kapal selam/laut dalam!).
- `stage.addGlobe({{radius:1.65, x:0, y:1.45, z:0, rotY:0, tiltDeg:23.4}})` -> bola Bumi 3D dengan benua & atmosfer.
- `stage.addGreatCircleRoute(globe, lat1, lon1, lat2, lon2, {{color:'#f5b82e', progress:1.0, showPlane:true}})` -> jalur lengkung lingkaran besar 3D + miniatur pesawat terbang!
- `stage.addFlatMapBoard({{width:4.0, height:2.2, x:0, y:1.6, z:0, tiltX:-10, rotY:0}})` -> papan peta datar dunia Mercator 3D.
- `stage.addFlatMapRoute(board, lat1, lon1, lat2, lon2, {{curved:true|false, color:'#f5b82e'|'#ef4444'}})` -> garis rute di peta datar (curved:true melengkung ke kutub, curved:false garis lurus).
- `stage.addAirliner({{x:0, y:0.69, z:0, scale:0.85, rotY:0, pitch:0, roll:0, gearDown:true}})` -> pesawat komersial 3D lengkap (PENTING: hidung pesawat menghadap `-Z`, SEJAJAR LURUS dengan runway di `env:"airport"`! Untuk mendarat/lepas landas gunakan `rotY: 0` atau `rotY: Math.PI` atau sudut serong ringan `±0.25`, DILARANG KERAS `rotY: 1.5` / miring 90 derajat menyilang landasan!).
- `stage.addSun({{x:0, y:1.75, z:0, radius:1.15}})` -> Matahari 3D bersinar hangat dengan sinar korona berputar otomatis!
- `stage.addRainbowArc({{x:0, y:0.75, z:0, radius:1.85}})` -> Pelangi 3D 6-warna cerah!
- `stage.addMolecule({{x:0, y:1.6, z:0, scale:1.1, color:'#38bdf8'}})` -> Molekul gas/atom 3D berputar dengan ikatan jelas!
- `stage.addRocket({{x:0, y:1.75, z:0, scale:1.0}})` -> Roket 3D (HANYA untuk topik roket/luar angkasa! DILARANG di topik pesawat!).
- `stage.addRadarScreen({{x:0, y:0, z:0, scale:1.0}})` -> Layar Radar ATC 3D menyala dengan garis sapuan hijau berputar & blip pesawat (WAJIB untuk topik navigasi/holding pattern/ATC!).
- `stage.addStormCloud({{x:0, y:2.35, z:0, scale:1.15}})` -> Awan badai 3D gelap dengan kilatan petir berkedip (untuk cuaca buruk/turbulensi/petir!).
- `stage.addCutawayEngine({{x:0, y:1.55, z:0, scale:1.0}})` -> Mesin jet turbofan 3D cutaway dengan bilah kipas berputar & ruang bakar menyala!
- `stage.addCabinWindow({{x:0, y:1.55, z:0, shadeOpen:0.85, outsideFire:false, scale:1.0}})` -> Dinding kabin pesawat 3D lengkap dengan jendela oval, tirai penutup jendela (*window shade*) yang bergerak naik-turun otomatis, kaca & pemandangan luar (atau api darurat jika `outsideFire:true`)! WAJIB dipakai jika topik membahas jendela/kabin/evakuasi pesawat!
- `stage.addCabinSeat({{x:0, y:0, z:0, upright:true, trayClosed:true, scale:1.0}})` -> Kursi kabin pesawat 3D lengkap dengan sandaran kursi yang bisa tegak/rebah + meja lipat (*tray table*) yang terbuka/tertutup! WAJIB dipakai jika topik membahas kursi tegak / meja lipat / jalur evakuasi / penumpang duduk di kabin (jika dipasangkan dengan `addCharacter({{pose:'sit'}})`, karakter otomatis duduk rapi di atas kursi!).
- `stage.addEarCutaway({{x:0, y:0, z:0, scale:1.0, strained:true|false, blocked:true|false, equalizing:true|false}})` -> Diorama 3D penampang anatomi telinga manusia utuh dalam rumah tulang/jaringan kepala (daun telinga, saluran telinga kaca, gendang telinga melengkung elastis, 3 tulang pendengaran, rumah siput koklea spiral, dan saluran Eustachius berpartikel udara!). Memiliki referensi sub-mesh `ear.userData.parts.eardrum`, `ear.userData.parts.middleEar`, `ear.userData.parts.eustachian`, `ear.userData.parts.cochlea` untuk diikat langsung ke `stage.addCallout3D(ear.userData.parts.eardrum, 'GENDANG TELINGA', '#fde047', 'top')`! WAJIB dipakai jika topik membahas telinga / tekanan udara telinga / pendengaran!
- `stage.addDataCard3D({{x:0, y:1.75, z:0, value:'90 DETIK', label:'TARGET EVAKUASI', color:'#38bdf8'}})` -> Kartu data holografik 3D melayang (HANYA untuk angka kunci atau poin singkat, JANGAN jadikan pengganti objek 3D utama!).
- `stage.addSparkles(18, '#fde047')` -> partikel cahaya (HANYA pakai jika kalimat memang membahas cahaya/kilau/partikel!).
- `stage.addCharacter({{role:'pilot'|'astronaut'|'mechanic'|'scientist', x:-1.2, y:0, z:1.3, rotY:25, scale:0.95, pose:'point'|'talk'|'wave'|'walk'|'float'|'sit'|'hold_head'|'pain'|'shock'}})` -> avatar 3D **Modern Roblox R6/R15** berwajah ekspresif (gunakan `'hold_head'`/`'pain'` saat sakit/pusing/kaget, `'sit'` saat duduk, `'point'`/`'talk'` saat menjelaskan).
- `stage.addArrow3D([x1,y1,z1], [x2,y2,z2], hexColor, 0.045)` -> panah vektor ramping 3D (DILARANG membuat panah tebal atau menembus badan pesawat/karakter! Taruh koordinat panah di samping/depan/atas objek).
- `stage.addCallout3D(targetMeshOrPosArr, 'TEKS LABEL', '#38bdf8', 'top'|'right'|'left')` -> **GARIS PENUNJUK 3D-KE-2D OTOMATIS**. SANGAT DISARANKAN mengirim referensi mesh langsung (contoh: `stage.addCallout3D(eardrumMesh, 'GENDANG TELINGA', '#fef3c7', 'top')`) agar titik penunjuk menempel 100% akurat di mesh dan TIDAK PERNAH menunjuk ruang kosong!
- **DILARANG MERAKIT ULANG LANDASAN/LANTAI:** Jika `env` sudah `"airport"` atau `"cabin_interior"`, **DILARANG** membuat mesh jalan/runway/lantai tambahan di `setup_js` (karena `env` sudah menyediakannya!).
- `stage.addClouds(count, yBase, spread)` & `stage.addTrees([[x,z,scale], ...])`
- `stage.onHUD((ctx, W, H) => {{ ... }})` -> menggambar diagram vektor 2D bersih di atas layar (garis putus-putus, panah, ilustrasi perbandingan sederhana — HINDARI rumus matematika rumit). Area aman Y=340..1240!
- **STANDAR 100% PRO — OBJEK 3D BARU & SINEMATOGRAFI (STANDAR REFERENSI ENGINEERING 3D — DILARANG KELAS BAWAH!):**
  Setiap kali kamu merakit objek 3D baru khusus topik (di luar helper di atas, misal mesin peluncur jembatan, rem cakram, gunung berapi, jantung/otak, sel darah, baterai, perisai magnet, dll), **DILARANG KERAS membuat 1-3 bentuk primitif polos atau donat/bola melayang terpisah di atas piringan hitam!**
  Objek 3D baru WAJIB memenuhi standar studio 100% berikut:
  1. **Minimal 10–16 sub-komponen berlapis di dalam Rumah Fisik Utuh (*Host Housing*):** Organ dalam atau mekanisme mesin cutaway WAJIB berada di dalam blok bodi/rangka induknya (bukan tabung/bola melayang terpisah di udara!) menggunakan `THREE.Group()` (rangka utama + panel bevel + detail mekanis + bagian bercahaya `stage.glowMat` + pijakan fisik).
  2. **Utamakan Dunia Fisik Kontekstual daripada `science_lab`:** Gunakan dunia 3D nyata (`"cabin_interior"`, `"airport"`, `"valley_bridge"` / `"engineering_site"` untuk jembatan/konstruksi/mesin berat, `"underwater"`, `"ocean_coast"`, `"control_room"`, `"deep_space"`) dan pakai `"science_lab"` HANYA untuk diagram mikroskopis/cutaway murni!
  3. **Variasi Material PBR Clearcoat & Animasi Mekanis Fungsional:** kombinasikan `stage.metalMat(...)`, `stage.mat(..., {{clearcoat: 0.5}})`, `stage.glassMat(...)`, dan `stage.glowMat(...)`. Di `update_js`, gerakkan komponen fungsionalnya (kaki penyangga turun, balok bergeser, membran melengkung, katup membuka, roda berputar), bukan sekadar memutar seluruh grup!
  3. **Komposisi 3-Layer + Variasi Sudut Kamera Sinematik:** variasi antar shot WAJIB berganti antara *low-angle hero* (`y=1.1`), *establishing wide* (`z=9.2`), *3/4 dramatic orbit* (`x=±2.4`), dan *macro close-up* (`z=5.6`). Jangan semua shot memakai `[0, 2.2, 8.8]`!
  4. **ANTI-TABRAKAN 3D (WAJIB!):** Dalam satu shot, pasang **MAKSIMAL 1 objek hero besar** (misal `addAirliner` ATAU `addRadarScreen` ATAU `addGlobe`) + **1 karakter Roblox** di sisi depan-kiri/kanan (`x: ±1.6, z: 1.8`, terpisah jarak `>= 2.0` unit dari hero!). DILARANG menumpuk `addRadarScreen` + `addAirliner` + `addStormCloud` berdempetan di koordinat yang sama! Awan badai (`addStormCloud`) WAJIB di ketinggian `y >= 3.0`.
  5. **Skala Hero, Anti-Shot-Kosong & Animasi Hidup:** SETIAP shot penjelasan (`shot_01` s/d `shot_17`) WAJIB punya **minimal 1 objek 3D TOPIK NYATA** (DILARANG hanya menampilkan karakter berdiri sendirian atau hanya `addDataCard3D` tanpa objek 3D topik!). Ukuran objek hero minimal `1.6–2.6` unit di sekitar `[0, 1.3, 0]`, lengkapi `stage.addCallout3D(...)` untuk menunjuk bagian penting, dan WAJIB punya animasi internal halus di `update_js`.

ATURAN KERAS ANTI-BOHONG, BAHASA & VISUAL:
1. BAHASA INDONESIA 100% WAJIB: Semua `narration`, `badges`, label di dalam `stage.addCallout3D(...)`, dan teks `value`/`label` di dalam `stage.addDataCard3D(...)` WAJIB Bahasa Indonesia 100%! DILARANG menyelipkan kalimat/label Inggris (`"SAFE LANDING"`/`"MISSION SUCCESS"`), DILARANG menaruh istilah meta prompt seperti `"TWIST RETENSI"`, `"HOOK"`, `"OUTRO"`, atau `"CTA"` di `badges`! DILARANG tanda kurung `()`, kurung siku `[]`, atau daftar pustaka!
1b. ANTI-ASET-NYASAR (KERAS!):
    - `stage.addGlobe(...)` HANYA boleh dipakai jika topik memang membahas Bumi/planet/rute peta dunia/antariksa! DILARANG menaruh Bola Bumi di landasan bandara atau di topik kabin/jendela pesawat!
    - `stage.addRainbowArc(...)` HANYA untuk topik pelangi/cahaya/spektrum warna!
    - `stage.addMolecule(...)` HANYA untuk topik kimia/molekul/gas/udara/atom!
    - `stage.addRocket(...)` HANYA untuk topik roket/antariksa!
2. HANYA sebutkan angka/tanggal/persen yang ADA di FAKTA TERVERIFIKASI atau Judul/Detail user. Jika tidak ada angka di sumber, jelaskan prosesnya secara kualitatif.
3. Buat PERSIS {n_shots} shot, total kata seluruh narration {word_min}-{word_max} kata (10-15 kata/shot). Tandai 1-2 frasa kunci per shot dengan *bintang* (contoh: *lingkaran besar*).
4. `badges`: array 1-2 pill singkat KAPITAL maks 24 huruf berawalan `"» "` (info) atau `"! "` (kejutan/kontras), contoh `["» RUTE MELENGKUNG", "! PETA DATAR MENIPU"]`.
5. `env`: pilih latar belakang kaya yang 100% cocok dengan shot: `"cabin_interior"` / `"aircraft_cabin"` (interior kabin penumpang pesawat modern — WAJIB untuk semua adegan jendela kabin, kursi penumpang, meja lipat, atau awak kabin!), `"valley_bridge"` / `"engineering_site"` (lembah hijau terbuka dengan pilar beton jembatan viaduk tinggi & sungai — WAJIB untuk topik konstruksi jembatan, alat berat, teknik sipil, kereta/jalan layang!), `"control_room"` (ruang kendali ATC / pusat operasi radar), `"airport"` (eksterior bandara cerah — HANYA untuk pesawat di luar ruangan!), `"underwater"` (kedalaman samudra & dasar laut untuk kapal selam/laut dalam!), `"globe_space"` / `"deep_space"` (antariksa berbintang), `"ocean_coast"` (pantai & ombak laut), atau `"science_lab"` (panggung studio sains bercincin cahaya).
6. KOMPOSISI KONTEKSTUAL & FIELD `action` + `sfx` PER SHOT:
   - Ukuran, posisi objek, dan jarak kamera (`close-up` `z=5.8..6.8`, `medium` `z=7.8..8.8`, `wide` `z=9.2..10.5`) mengikuti konteks cerita tiap shot secara natural — tidak harus kaku seragam di satu titik, yang penting subjek utama terbaca jelas di frame 9:16 (FOV 52°).
   - Setiap shot WAJIB mengisi field `"action"`: satu kalimat singkat tentang apa yang bergerak atau berubah secara visual di `update_js` sesuai isi kalimat narasi!
   - Field opsional `"sfx"`: pasang `null` secara default, atau objek `{{"name": "chime|click|whoosh|beep|jet|sonar|boom|radio", "at": 0.15, "vol": 0.10}}` HANYA pada shot yang aksi visualnya memang cocok diberi efek suara lembut (maksimal 5–6 shot per video, jangan di setiap shot!).
7. SETIAP SHOT HARUS BERBEDA VISUALNYA: dilarang mengulang `setup_js` yang identik. Setiap `update_js` wajib menggerakkan objek di `stage.u` secara halus dengan `p` (0..1) atau `t` (detik lokal) agar selalu hidup & dinamis.
8. KODE JS HARUS VALID & BERSIH: dilarang memakai variabel tak terdefinisi, dilarang memakai `await`/`import`, gunakan sintaks ES6 standar.

Kembalikan JSON object valid:
{{
  "title": "{title}",
  "version": "4.0.0",
  "engine": "html5_threejs",
  "watermark": "Doyanbelajar1",
  "outro_cta": {str(bool(outro_cta)).lower()},
  "target_duration": {float(target_duration)},
  "shots": [
    {{
      "id": "shot_01",
      "duration": 4.2,
      "narration": "Kalimat Bahasa Indonesia dengan *frasa kunci* yang jelas.",
      "action": "Deskripsi singkat komponen 3D yang bergerak/berubah sinkron dengan narasi.",
      "sfx": null,
      "badges": ["» LABEL UTAMA"],
      "env": "science_lab",
      "dusk": false,
      "camera_pos": [0, 2.2, 8.8],
      "camera_look": [0, 1.35, 0],
      "setup_js": "const g = stage.addGlobe({{radius:1.6, y:1.45}}); stage.u.g = g;",
      "update_js": "if (stage.u.g) stage.u.g.rotation.y = p * 0.6;"
    }}
  ]
}}"""
            try:
                cand = self._gemini_json(prompt, timeout=110)
                if isinstance(cand, dict) and isinstance(cand.get("shots"), list) and len(cand["shots"]) >= 6:
                    sb = cand
            except Exception as e:
                if log_cb:
                    log_cb(f"Peringatan Gemini storyboard ({e}), menggunakan generator HTML 3D cadangan.")
                sb = None

        if sb is None:
            fb_facts = ([research_data["details"]] if research_data.get("details") else []) + research_data.get("facts", [])
            sb = self._fallback_html3d_storyboard(title, fb_facts, n_shots, target_duration)

        # Fact-Check Pass + Hard Indonesian Language Gate + Code-Level Visual Quality Gate
        sb = self._verify_and_ground_claims(sb, research_data)
        sb = self._sanitize_html3d_storyboard(sb, title, target_duration)
        sb = self._ensure_indonesian_storyboard(sb, title)
        sb = self._enforce_visual_quality_gate(sb, title, details=details, log_cb=log_cb)

        sb["version"] = "4.0.0"
        sb["engine"] = "html5_threejs"
        sb["watermark"] = "Doyanbelajar1"
        sb["outro_cta"] = bool(outro_cta)

        sb_path = os.path.join(job_dir, "storyboard_v3.json")
        with open(sb_path, "w", encoding="utf-8") as f:
            json.dump(sb, f, indent=2, ensure_ascii=False)

        script_txt = "\n".join(
            f"[{s['id']}] ({(s.get('badges') or ['ADEGAN'])[0]}) {s['narration'].replace('*', '')}"
            for s in sb["shots"]
        )
        with open(os.path.join(job_dir, "script.txt"), "w", encoding="utf-8") as f:
            f.write(script_txt)

        if log_cb:
            log_cb(f"Storyboard Generatif HTML5 Three.js siap ({len(sb['shots'])} shot 3D kustom).")
        return sb_path

    def _sanitize_html3d_storyboard(self, sb: dict, title: str, target_duration: int) -> dict:
        allowed_envs = {"airport", "cabin_interior", "aircraft_cabin", "control_room", "valley_bridge", "engineering_site", "underwater", "globe_space", "deep_space", "ocean_coast", "science_lab"}
        shots = sb.get("shots") or []
        per_dur = round(float(target_duration) / max(1, len(shots)), 2)
        for idx, s in enumerate(shots, 1):
            s["id"] = s.get("id") or f"shot_{idx:02d}"
            try:
                s["duration"] = max(2.2, min(7.0, float(s.get("duration", per_dur))))
            except Exception:
                s["duration"] = per_dur
            nar = str(s.get("narration") or "").strip()
            nar = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", nar)
            nar = re.sub(r"\s{2,}", " ", nar).strip()
            s["narration"] = nar or f"Penjelasan ilmiah mengenai *{title}*."

            raw_badges = s.get("badges")
            clean_badges = []
            if isinstance(raw_badges, list):
                for b in raw_badges[:2]:
                    txt = str(b).strip()
                    if not txt:
                        continue
                    prefix = "! " if txt.startswith("!") else "» "
                    body = re.sub(r"^[»!]+\s*", "", txt).strip()[:26].upper()
                    if len(body) >= 3:
                        clean_badges.append(prefix + body)
            if not clean_badges:
                hl = re.findall(r"\*([^*]+)\*", s["narration"])
                lbl = (hl[0] if hl else title)[:24].upper()
                clean_badges = ["» " + lbl]
            s["badges"] = clean_badges
            # Keep label_events synced for backward compatibility with tts_gemini/qa_video
            s["label_events"] = [{"at": 0.0, "text": re.sub(r"^[»!]+\s*", "", clean_badges[0])}]

            env = str(s.get("env") or "science_lab").strip().lower()
            s["env"] = env if env in allowed_envs else "science_lab"
            s["dusk"] = bool(s.get("dusk", False))

            cpos = s.get("camera_pos")
            if not (isinstance(cpos, list) and len(cpos) == 3):
                s["camera_pos"] = [0.0, 2.2, 8.8]
            else:
                s["camera_pos"] = [float(x) for x in cpos]
            clook = s.get("camera_look")
            if not (isinstance(clook, list) and len(clook) == 3):
                s["camera_look"] = [0.0, 1.35, 0.0]
            else:
                s["camera_look"] = [float(x) for x in clook]

            s["setup_js"] = str(s.get("setup_js") or "").strip()
            s["update_js"] = str(s.get("update_js") or "").strip()
            # Track character presence & asset tags for qa_video.py metrics
            has_char = "addCharacter" in s["setup_js"]
            s["actors"] = [{"role": "PRESENTER"}] if has_char else []
            s["assets"] = [{"id": f"HTML3D_{s['env'].upper()}_{idx:02d}"}]
        sb["shots"] = shots
        return sb

    def _enforce_visual_quality_gate(self, sb: dict, title: str, details: str = "", log_cb=None) -> dict:
        """Zero-Hardcode AI Visual Critic Gate: semantically audits every shot against the topic & narration using Gemini (no brittle keyword if/else)."""
        shots = sb.get("shots") or []
        if not shots:
            return sb

        # 1. Universal non-topic hygiene: generic spoken YouTube Shorts CTA + strip leaked prompt meta labels
        if sb.get("outro_cta", True):
            last_s = shots[-1]
            nar_low = (last_s.get("narration") or "").lower()
            if "subscribe" not in nar_low or "doyan belajar" in nar_low:
                last_s["narration"] = (
                    "Mau tau fakta sains seru lainnya? Langsung *like* dan *subscribe* channel ini sekarang!"
                )
                last_s["badges"] = ["» FAKTA SAINS", "! LIKE & SUBSCRIBE"]
                last_s["label_events"] = [{"at": 0.0, "text": "LIKE & SUBSCRIBE"}]

        meta_bad = ("TWIST RETENSI", "RETENTION TWIST", "OUTRO CTA", "SCROLL STOPPER", "HOOK")
        for s in shots:
            s["badges"] = [
                ("» FAKTA MENARIK" if any(mb in str(b).upper() for mb in meta_bad) else b)
                for b in (s.get("badges") or [])
            ]

        # 2. Semantic AI Visual Director Audit (works for ANY topic in the world without hardcoded rules!)
        if self.env.get("GEMINI_API_KEY"):
            compact_shots = [
                {
                    "id": s.get("id"),
                    "narration": s.get("narration"),
                    "badges": s.get("badges"),
                    "env": s.get("env"),
                    "setup_js": s.get("setup_js"),
                }
                for s in shots
            ]
            critic_prompt = (
                f'Kamu adalah Lead 3D Art Director & QA Critic untuk video YouTube Shorts bertopik: "{title}"'
                f'{(" (" + details + ")") if details else ""}.\n'
                f'Periksa daftar shot Three.js berikut secara SEMANTIK (bukan asal tempel!):\n'
                f'{json.dumps(compact_shots, ensure_ascii=False)}\n\n'
                f'AUDIT WAJIB — Tandai & PERBAIKI SETIAP shot yang melanggar salah satu syarat ini:\n'
                f'1. ASET TIDAK NYAMBUNG TOPIK: misal ada `addGlobe`, `addRainbowArc`, `addMolecule`, `addRocket`, atau `addAirliner` padahal kalimat & topiknya tidak membahas benda itu!\n'
                f'2. VISUAL TERLALU POLOS: `setup_js` hanya membuat 1-2 kotak/bola biasa atau cuma `addDataCard3D` tanpa objek 3D nyata yang menggambarkan kalimat.\n'
                f'3. LABEL/TEKS BAHASA INGGRIS di `badges`, `addCallout3D`, atau `addDataCard3D` (wajib 100% Bahasa Indonesia, tidak boleh terpotong).\n'
                f'4. ORIENTASI / TABRAKAN / LATAR SALAH: `addCabinWindow` atau `addCabinSeat` wajib memakai `env: "cabin_interior"` (bukan `"airport"` di luar ruangan!), `addAirliner` tidak boleh miring 90 derajat menyilang landasan, dan jangan menumpuk >1 hero besar di koordinat yang sama.\n\n'
                f'Helper DioramaStage tersedia: `addAirliner`, `addGlobe`, `addGreatCircleRoute`, `addFlatMapBoard`, `addFlatMapRoute`, `addBlackHole`, `addPlanet`, `addSatellite`, `addSubmarine`, `addSun`, `addRainbowArc`, `addMolecule`, `addRocket`, `addRadarScreen`, `addStormCloud`, `addCutawayEngine`, `addCabinWindow`, `addCabinSeat`, `addEarCutaway`, `addDataCard3D`, `addPedestal`, `snapToFloor`, `allowFloat`, `addSparkles`, `addCharacter`, `addArrow3D`, `addCallout3D`, `roundedBox`, `mat`, `metalMat`, `glassMat`, `glowMat`, dan semua `THREE.*` untuk merakit objek 3D kustom topik apapun (minimal 10-14 sub-mesh jika rakit sendiri). Pilihan `env`: `"cabin_interior"`, `"aircraft_cabin"`, `"valley_bridge"`, `"engineering_site"`, `"control_room"`, `"airport"`, `"underwater"`, `"globe_space"`, `"deep_space"`, `"ocean_coast"`, `"science_lab"`.\n\n'
                f'Kembalikan JSON object berisi HANYA shot yang perlu diperbaiki (jika semua sudah sempurna, kembalikan {{}}):\n'
                f'{{"shot_02": {{"env": "...", "badges": ["..."], "setup_js": "...", "update_js": "..."}}}}'
            )
            try:
                fixes = self._gemini_json(critic_prompt, timeout=65)
                if isinstance(fixes, dict) and fixes:
                    allowed_envs = {"airport", "cabin_interior", "aircraft_cabin", "control_room", "valley_bridge", "engineering_site", "underwater", "globe_space", "deep_space", "ocean_coast", "science_lab"}
                    repaired = 0
                    for s in shots:
                        fx = fixes.get(s.get("id"))
                        if not isinstance(fx, dict):
                            continue
                        if isinstance(fx.get("env"), str) and fx["env"] in allowed_envs:
                            s["env"] = fx["env"]
                        if isinstance(fx.get("badges"), list) and fx["badges"]:
                            s["badges"] = [str(b).strip() for b in fx["badges"][:2] if str(b).strip()]
                            s["label_events"] = [{"at": 0.0, "text": re.sub(r"^[»!]+\s*", "", s["badges"][0])}]
                        if isinstance(fx.get("setup_js"), str) and fx["setup_js"].strip():
                            s["setup_js"] = fx["setup_js"].strip()
                            s["update_js"] = str(fx.get("update_js") or "").strip()
                            s["actors"] = [{"role": "PRESENTER"}] if "addCharacter" in s["setup_js"] else []
                            repaired += 1
                    if repaired and log_cb:
                        log_cb(f"AI Visual Critic: mengaudit & menyempurnakan {repaired} shot secara semantik agar 100% sesuai topik.")
            except Exception as e:
                if log_cb:
                    log_cb(f"Info AI Visual Critic dilewati ({e}).")

        # 3. Universal runtime safety: prevent stale stage.u references in update_js
        for s in shots:
            if "stage.u." not in (s.get("setup_js") or "") and "stage.u." in (s.get("update_js") or ""):
                s["update_js"] = ""
        return sb

    def _fallback_html3d_storyboard(self, title: str, facts: list, n_shots: int, target_duration: int) -> dict:
        """Offline-safe HTML5 Three.js storyboard strictly in Bahasa Indonesia."""
        fact_pool = []
        for f in facts:
            for sent in re.split(r"(?<=[.!?])\s+", f):
                sent = sent.strip()
                if not sent or self._is_english_text(sent):
                    continue
                if any(b in sent.lower() for b in ("==", "rujukan", "referensi", "et al", "ibid", "(", ")", "[", "]")):
                    continue
                w = sent.split()
                if 6 <= len(w) <= 18:
                    fact_pool.append(sent if sent[-1] in ".!?" else sent + ".")

        tc = self._classify_topic(title)
        is_route = self._has_kw(title, ("peta", "melengkung", "rute", "mercator", "lingkaran besar", "geodesik"))
        shots = []
        per_dur = round(float(target_duration) / max(1, n_shots), 2)
        for idx in range(n_shots):
            if idx == 0:
                t_c = title.strip()
                nar = t_c if t_c.endswith("?") else f"Kenapa fenomena *{t_c}* bisa terjadi secara ilmiah?"
            elif idx == n_shots - 1:
                nar = "Begitulah hukum *geometri* dan fisika bekerja nyata di sekitar kita."
            elif idx - 1 < len(fact_pool):
                nar = fact_pool[idx - 1]
            else:
                nar = "Fenomena ilmiah ini bekerja presisi mengikuti prinsip *fisika* yang terukur."

            if is_route or (tc["is_av"] and idx % 3 == 1):
                if idx % 3 == 0:
                    env = "science_lab"
                    setup_js = "const b = stage.addFlatMapBoard({y:1.65}); stage.addFlatMapRoute(b, -6.2, 106.8, 35.7, 139.7, {curved:true, color:'#f5b82e'}); stage.addFlatMapRoute(b, -6.2, 106.8, 35.7, 139.7, {curved:false, color:'#ef4444'}); stage.addCharacter({role:'pilot', x:-1.25, z:1.4, rotY:24, pose:'point'}); stage.u.b = b;"
                    update_js = "stage.u.b.rotation.y = Math.sin(p * Math.PI) * 0.14;"
                elif idx % 3 == 1:
                    env = "globe_space"
                    setup_js = "stage.u.g = stage.addGlobe({radius:1.65, y:1.45, rotY:-0.8}); stage.addGreatCircleRoute(stage.u.g, -6.2, 106.8, 37.6, -122.4, {progress:1.0, showPlane:true});"
                    update_js = "stage.u.g.rotation.y = p * 0.55;"
                else:
                    env = "airport"
                    setup_js = "stage.u.jet = stage.addAirliner({x:0, y:0.69, z:0.2, scale:0.85, gearDown:true}); stage.addCharacter({role:'pilot', x:-1.4, z:1.6, rotY:25, pose:'talk'});"
                    update_js = "stage.u.jet.position.z = 0.2 - p * 1.4;"
            elif tc["is_space"]:
                env = "globe_space"
                setup_js = "stage.u.g = stage.addGlobe({radius:1.65, y:1.45, tiltDeg:23.4}); stage.addCharacter({role:'astronaut', x:-1.35, y:0.15, z:1.4, rotY:25, pose:'float'});"
                update_js = "stage.u.g.rotation.y = p * 0.7;"
            elif tc["is_av"]:
                env = "airport"
                setup_js = "stage.u.jet = stage.addAirliner({x:0, y:0.69, z:0.4, scale:0.85, gearDown:true}); stage.addCharacter({role:'mechanic', x:-1.45, z:1.6, rotY:26, pose:'point'});"
                update_js = "stage.u.jet.position.z = 0.4 - p * 1.6;"
            else:
                env = "science_lab"
                setup_js = (
                    "stage.addPedestal({x:0.45, z:0, radius:1.1, color:'#38bdf8'}); "
                    "const g = new THREE.Group(); g.position.set(0.45, 1.38, 0); "
                    "g.add(new THREE.Mesh(new THREE.OctahedronGeometry(0.48, 1), stage.glowMat('#38bdf8', 1.35))); "
                    "g.add(new THREE.Mesh(new THREE.IcosahedronGeometry(0.76, 1), stage.glassMat('#bae6fd', 0.25))); "
                    "for(let i=0;i<3;i++){const r=new THREE.Mesh(new THREE.TorusGeometry(0.95+i*0.16,0.03,12,48), i===1?stage.glowMat('#facc15',1.2):stage.metalMat('#cbd5e1')); r.rotation.set(i*0.7,i*0.5,i*0.4); g.add(r);} "
                    "for(let k=0;k<4;k++){const a=(k/4)*Math.PI*2; const n=new THREE.Mesh(new THREE.SphereGeometry(0.09,14,12),stage.glowMat('#facc15',1.5)); n.position.set(Math.cos(a)*1.1,Math.sin(a)*0.35,Math.sin(a)*1.1); g.add(n);} "
                    "stage.scene.add(g); stage.addCharacter({role:'scientist', x:-1.25, z:1.15, rotY:24, pose:'point'}); stage.u.g = g;"
                )
                update_js = "stage.u.g.rotation.y = p * 1.2; stage.u.g.rotation.x = Math.sin(p * Math.PI) * 0.25;"

            shots.append({
                "id": f"shot_{idx+1:02d}",
                "duration": per_dur,
                "narration": nar,
                "badges": [f"» {title[:22].upper()}"],
                "env": env,
                "dusk": (idx % 2 == 1),
                "camera_pos": [0.0, 2.2, 8.8],
                "camera_look": [0.0, 1.35, 0.0],
                "setup_js": setup_js,
                "update_js": update_js,
            })
        return {"title": title, "version": "4.0.0", "engine": "html5_threejs", "target_duration": float(target_duration), "shots": shots}

    def _ensure_indonesian_storyboard(self, sb: dict, title: str) -> dict:
        """Hard gate: translates or replaces any English narration/labels so 100% of video text is Bahasa Indonesia."""
        shots = sb.get("shots", [])
        to_fix = {}
        for s in shots:
            sid = s.get("id", "")
            nar = s.get("narration", "")
            lbl = (s.get("label_events") or [{}])[0].get("text", "")
            if self._is_english_text(nar) or self._is_english_text(lbl):
                to_fix[sid] = {"narration": nar, "label": lbl}

        if to_fix and self.env.get("GEMINI_API_KEY"):
            try:
                tr_prompt = (
                    f'Terjemahkan dan tulis ulang bagian "narration" dan "label" berikut ke Bahasa Indonesia dokumenter yang alami.\n'
                    f'ATURAN: pertahankan tanda *bintang* pada kata kunci, pertahankan angka persis, label maksimal 26 huruf KAPITAL.\n'
                    f'Data: {json.dumps(to_fix, ensure_ascii=False)}\n'
                    f'Kembalikan JSON object mapping id -> {{"narration": "...", "label": "..."}}.'
                )
                fixed = self._gemini_json(tr_prompt, timeout=35)
                if isinstance(fixed, dict):
                    for s in shots:
                        item = fixed.get(s.get("id"))
                        if isinstance(item, dict):
                            if isinstance(item.get("narration"), str) and item["narration"].strip():
                                s["narration"] = item["narration"].strip()
                            if isinstance(item.get("label"), str) and item["label"].strip() and s.get("label_events"):
                                s["label_events"][0]["text"] = item["label"].strip()[:28].upper()
            except Exception:
                pass

        # Deterministic offline safety net if any English sentence still survived without Gemini access
        id_templates = [
            f"Fakta ilmiah penting di balik *{title}* telah diuji melalui misi nyata.",
            f"Setiap *komponen* dalam {title} bekerja presisi mengikuti hukum fisika.",
            f"Para ilmuwan menganalisis data *{title}* untuk memahami mekanismenya secara akurat.",
            f"Inilah bukti nyata ketangguhan rekayasa manusia pada *{title}*.",
        ]
        for idx, s in enumerate(shots):
            if self._is_english_text(s.get("narration", "")):
                s["narration"] = id_templates[idx % len(id_templates)]
            if s.get("label_events") and self._is_english_text(s["label_events"][0].get("text", "")):
                s["label_events"][0]["text"] = title[:26].upper()
        return sb

    def _verify_and_ground_claims(self, sb: dict, research_data: dict) -> dict:
        """Code-level anti-hallucination guard: detects numbers >= 10 absent from verified sources + title/details and repairs them."""
        corpus = " ".join([
            research_data.get("title", ""),
            research_data.get("details", ""),
            " ".join((s.get("summary", "") + " " + s.get("raw_summary", "")) for s in research_data.get("sources", [])),
        ]).lower()
        allowed_nums = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", corpus)) | {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"}
        suspect = []
        for s in sb.get("shots", []):
            nar = s.get("narration", "")
            for num in re.findall(r"\b\d+(?:[.,]\d+)?\b", nar):
                if num not in allowed_nums:
                    suspect.append((s.get("id"), num, nar))
        research_data["unverified_numbers_flagged"] = [f"{sid}:{num}" for sid, num, _ in suspect]

        if suspect and self.env.get("GEMINI_API_KEY"):
            try:
                rep_prompt = (
                    f'Audit Anti-Fakta-Palsu: angka berikut di naskah tidak ditemukan dalam sumber terverifikasi: {suspect}.\n'
                    f'Sumber valid hanyalah:\n{corpus[:2500]}\n'
                    f'Perbaiki field "narration" pada shot-shot bermasalah tersebut dengan menghapus angka tak terverifikasi dan menggantinya dengan penjelasan kualitatif yang akurat dalam BAHASA INDONESIA 100%.\n'
                    f'Kembalikan JSON object mapping id -> narration baru, misal {{"shot_03": "..."}}.'
                )
                fixes = self._gemini_json(rep_prompt, timeout=20)
                if isinstance(fixes, dict):
                    for s in sb.get("shots", []):
                        if s.get("id") in fixes and isinstance(fixes[s["id"]], str):
                            s["narration"] = fixes[s["id"]]
            except Exception:
                pass
        return sb

    def _build_missing_custom_assets(self, sb: dict, title: str, details: str = "", log_cb=None, progress_cb=None) -> dict:
        """Build-First gate: if a topic has no curated 3D model and falls on generic SCIENCE_PRISM, synthesize a detailed 8-12 part custom 3D model first."""
        needs_build = []
        for s in sb.get("shots", []):
            for a in s.get("assets", []):
                if a.get("id") == "PROCEDURAL_PROP":
                    kw = a.get("kwargs") or {}
                    has_rich_parts = isinstance(kw.get("parts"), list) and len(kw["parts"]) >= 4
                    if not has_rich_parts and kw.get("archetype") in (None, "", "SCIENCE_PRISM"):
                        needs_build.append(a)
        if not needs_build or not self.env.get("GEMINI_API_KEY"):
            return sb

        if progress_cb:
            progress_cb(21, f"Merakit aset 3D baru khusus topik '{title}'...")
        if log_cb:
            log_cb(f"Aset khusus belum tersedia — sedang membuat aset 3D baru (8–12 parts) untuk topik '{title}'...")

        prompt = (
            f'Buat 1 model 3D diorama Low-Poly ToonLit yang DETAIL (8-12 parts) khusus untuk topik: "{title}"'
            f'{(" (" + details + ")") if details else ""}.\n'
            f'ATURAN WAJIB:\n'
            f'- Rakit objek utama + dudukan/induk/lingkungan fisiknya (origin z=0 di tanah, tinggi ~1.5-2.8m, jangan benda telanjang melayang).\n'
            f'- Setiap part: {{"shape":"cylinder|cube|sphere|cone|torus","pos":[x,y,z],"rot":[rx,ry,rz],"scale":[sx,sy,sz],"token":"<token>","anim":"spin|pulse|bob"(opsional)}}.\n'
            f'- Token warna yang valid: "livery_navy", "livery_gold", "livery_red", "metal_hull", "metal_chrome", "metal_dark", "aircraft_white", "water_blue", "emissive_cyan", "emissive_warm", "emissive_red", "iss_floor_slate", "anchor_warm_brown_6".\n'
            f'- Jangan pernah membuat mesin turbin pesawat jika topik bukan mesin pesawat.\n'
            f'Kembalikan JSON object: {{"parts": [...]}}'
        )
        try:
            res = self._gemini_json(prompt, timeout=35)
            parts = res.get("parts") if isinstance(res, dict) else None
            if isinstance(parts, list) and len(parts) >= 4:
                clean_parts = [p for p in parts[:12] if isinstance(p, dict) and p.get("shape")]
                if len(clean_parts) >= 4:
                    for a in needs_build:
                        a["kwargs"] = {"parts": clean_parts}
        except Exception:
            pass
        return sb

    def _save_new_procedural_assets(self, sb: dict, title: str, log_cb=None) -> dict:
        """Auto-save custom PROCEDURAL_PROP parts to assets/registry.json with 3-layer anti-double checks."""
        if not os.path.exists(self.registry_path):
            return sb
        import hashlib
        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                reg_data = json.load(f)
        except Exception:
            return sb
        reg_assets = reg_data.setdefault("assets", {})
        hash_to_id = {v.get("hash"): k for k, v in reg_assets.items() if isinstance(v, dict) and v.get("hash")}
        slug_base = re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")[:22] or "PROP"
        topic_tags = [w for w in re.split(r"[^a-z0-9]+", title.lower()) if len(w) >= 3][:6]
        changed = False
        saved_ids = []

        for s in sb.get("shots", []):
            for a in s.get("assets", []):
                if a.get("id") != "PROCEDURAL_PROP":
                    continue
                kw = a.get("kwargs") or {}
                parts = kw.get("parts")
                if not isinstance(parts, list) or len(parts) < 2:
                    continue
                h = hashlib.sha256(json.dumps(parts, sort_keys=True).encode("utf-8")).hexdigest()[:16]
                if h in hash_to_id:
                    existing_id = hash_to_id[h]
                    a["id"] = existing_id
                    continue
                cid = f"CUSTOM_{slug_base}"
                if cid in reg_assets:
                    # Same topic slug already exists; avoid creating near-duplicate entries
                    if any(t in (reg_assets[cid].get("tags") or []) for t in topic_tags):
                        a["id"] = cid
                        continue
                    idx_s = 2
                    while f"{cid}_{idx_s}" in reg_assets:
                        idx_s += 1
                    cid = f"{cid}_{idx_s}"
                reg_assets[cid] = {
                    "id": cid,
                    "version": "1.0.0",
                    "category": "hero",
                    "tags": topic_tags or [slug_base.lower()],
                    "source_type": "procedural_saved",
                    "license": "Procedural CC0",
                    "tris": 0,
                    "poly_budget": 8000,
                    "hash": h,
                    "parts": parts,
                }
                hash_to_id[h] = cid
                a["id"] = cid
                changed = True
                saved_ids.append(cid)

        if changed:
            tmp = self.registry_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(reg_data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.registry_path)
            if log_cb:
                log_cb(f"Menyimpan aset 3D baru permanen ke registry: {', '.join(saved_ids)}")
        return sb

    def _sanitize_storyboard_v3(self, sb: dict, assets_list: list, roles_list: list) -> dict:
        """Guarantees 0 errors on lint_scene.py (presets, lenses, hero streaks, actor ratio)."""
        presets = ["wide_high_angle", "dolly_in", "over_shoulder", "reaction_face", "insert_macro", "pan", "orbit"]
        lenses = [28, 35, 50, 85]
        moods = {"day", "dawn", "dusk", "night", "interior", "space"}
        hero_ids = {
            "SPACE_STATION", "CAPSULE", "ISS_HYGIENE_BAY", "EARTH_SHOWER", "ECLSS_WATER_RECYCLER",
            "MISSION_CONTROL", "LANDING_GEAR", "AIRLINER", "RUNWAY", "HANGAR_BAY", "CARRIER_DECK",
            "MOON", "EARTH_MOON_SYSTEM"
        }

        prev_preset = None
        prev_hero = None
        hero_streak = 0
        shots_all = sb.get("shots", [])
        actorless_count = 0
        max_actorless = max(1, len(shots_all) - int(len(shots_all) * 0.72 + 0.99))
        # Prioritize keeping flying+fuel_dump hero shots in flight (within allowed actorless cap)
        flying_priority = {
            idx_s for idx_s, sh in enumerate(shots_all, 1)
            if any(isinstance(a, dict) and str(a.get("id", "")).upper() == "AIRLINER" and (a.get("kwargs") or sh.get("kwargs") or {}).get("fuel_dump") for a in sh.get("assets", []))
        }
        for i, s in enumerate(shots_all, 1):
            s["id"] = s.get("id") or f"shot_{i:02d}"
            s["duration"] = float(s.get("duration", 4.5))
            if s.get("palette") not in moods:
                s["palette"] = "space" if i % 4 == 1 else "interior"

            cam = s.get("camera")
            if not isinstance(cam, dict):
                cam = {}
            pr = cam.get("preset", presets[i % len(presets)])
            if pr == prev_preset or not pr:
                pr = presets[(presets.index(pr) + 1) % len(presets)] if pr in presets else presets[i % len(presets)]
            prev_preset = pr
            cam["preset"] = pr
            lens = cam.get("lens_mm", 35)
            cam["lens_mm"] = int(lens) if int(lens) in lenses else 35
            if not cam.get("dolly"):
                cam["dolly"] = [[0.55, -2.35, 1.50], [0.35, -1.95, 1.44]]
            if not cam.get("target"):
                cam["target"] = [0.0, 0.35, 1.25]
            s["camera"] = cam

            raw_le = s.get("label_events")
            hl_words = re.findall(r"\*([^*]+)\*", s.get("narration", ""))
            fallback_lbl = (" ".join(hl_words[:2]) if hl_words else (s.get("title") or sb.get("title") or f"ADEGAN {i}")).strip()[:26].upper()
            if isinstance(raw_le, str):
                lbl_txt = raw_le.strip()[:28].upper()
            elif isinstance(raw_le, list) and raw_le:
                if isinstance(raw_le[0], str):
                    lbl_txt = raw_le[0].strip()[:28].upper()
                elif isinstance(raw_le[0], dict):
                    lbl_txt = str(raw_le[0].get("text", "")).strip()[:28].upper()
                else:
                    lbl_txt = ""
            else:
                lbl_txt = ""
            if len(lbl_txt) < 4:
                lbl_txt = fallback_lbl or f"ADEGAN {i}"
            s["label_events"] = [{"at": 0.0, "text": lbl_txt}]

            shot_kw = s.pop("kwargs", None)
            norm_assets = []
            for idx_a, a in enumerate(s.get("assets", [])):
                if isinstance(a, str):
                    aid = a.upper()
                    pos = [0, 0, 0] if idx_a == 0 else ([1.2, 0.4, 0] if idx_a == 1 else [-1.2, 0.6, 0])
                    a = {"id": aid, "pos": pos, "scale": 1.0}
                elif isinstance(a, dict):
                    a = dict(a)
                    a["id"] = str(a.get("id", "")).upper()
                    if "pos" not in a:
                        a["pos"] = [0, 0, 0] if idx_a == 0 else [1.1 * idx_a, 0.4, 0]
                else:
                    continue
                if a["id"] in assets_list:
                    if idx_a == 0 and isinstance(shot_kw, dict) and not a.get("kwargs"):
                        a["kwargs"] = dict(shot_kw)
                    norm_assets.append(a)
            valid_assets = norm_assets
            tc = self._classify_topic(sb.get("title") or "")
            tl = (sb.get("title") or "").lower()
            is_naval = tc["is_naval"]
            is_moon = tc["is_moon"]
            is_av = tc["is_av"]
            is_sp = tc["is_space"]
            is_iss = tc["is_iss"]
            is_mc = tc["is_mc"]
            topic_arch = tc["arch"]

            nar_low = s.get("narration", "").lower()
            av_allowed = is_av
            if not av_allowed and not is_naval:
                norm_assets = [a for a in norm_assets if a["id"] not in ("AIRLINER", "RUNWAY", "LANDING_GEAR", "AIRCRAFT_TIRE", "NITROGEN_CART", "HANGAR_BAY")]
            if is_naval:
                norm_assets = [a for a in norm_assets if a["id"] not in ("AIRLINER", "RUNWAY", "HANGAR_BAY", "LANDING_GEAR", "AIRCRAFT_TIRE", "NITROGEN_CART")]
            if not is_sp:
                norm_assets = [a for a in norm_assets if a["id"] not in ("EARTH", "SPACE_STATION", "CAPSULE", "ISS_HYGIENE_BAY", "STARFIELD", "MOON", "EARTH_MOON_SYSTEM")]
            if is_moon:
                norm_assets = [a for a in norm_assets if a["id"] not in ("SPACE_STATION", "ISS_HYGIENE_BAY", "CAPSULE", "MISSION_CONTROL")]
            if not is_iss:
                norm_assets = [a for a in norm_assets if a["id"] not in ("SPACE_STATION", "ISS_HYGIENE_BAY", "CAPSULE")]
            if not (av_allowed or is_naval or is_iss or is_mc):
                norm_assets = [a for a in norm_assets if a["id"] != "MISSION_CONTROL"]
            if any(a["id"] in ("AIRLINER", "PROCEDURAL_PROP") for a in norm_assets):
                norm_assets = [a for a in norm_assets if a["id"] != "HANGAR_BAY"]
            for a in norm_assets:
                if isinstance(a.get("kwargs"), dict):
                    a["kwargs"] = {k: v for k, v in a["kwargs"].items() if k not in ("name", "location", "rotation", "scale", "pos", "rot")}
                if a["id"] == "STARFIELD":
                    a["pos"] = [0, 44, 6]
                    a["scale"] = 2.4
                if a["id"] == "EARTH":
                    ep = list(a.get("pos") or [0, 54.0, -10.0])
                    if ep[1] < 25:
                        a["pos"] = [0.0, 54.0, -10.0]
                if a["id"] == "PROCEDURAL_PROP":
                    kw_a = dict(a.get("kwargs") or {})
                    raw_parts = kw_a.get("parts")
                    has_parts = isinstance(raw_parts, list) and len(raw_parts) >= 4
                    if not has_parts:
                        kw_a.pop("parts", None)
                    allowed_arch = {"SUBMARINE", "VOLCANO", "BATTERY_CELL", "REACTOR_CORE", "ROCKET_BOOSTER", "TURBINE_ENGINE", "EMALS_TRACK", "ICE_CRYSTAL", "SCIENCE_PRISM", "BLACK_HOLE"}
                    cand_arch = str(kw_a.get("archetype") or "").upper()
                    # Domain compatibility guard: never let TURBINE_ENGINE leak onto Rocket/Space/Science shots!
                    domain_bad = (
                        (cand_arch == "TURBINE_ENGINE" and not (is_av or tc["is_engine"]))
                        or (cand_arch == "EMALS_TRACK" and not is_naval)
                        or (cand_arch == "BLACK_HOLE" and not tc["is_blackhole"])
                        or (cand_arch == "ROCKET_BOOSTER" and not self._has_kw(tl, ("roket", "rocket", "peluncuran", "khatulistiwa")))
                        or (cand_arch == "SUBMARINE" and not self._has_kw(tl, ("selam", "laut", "kapal", "submarine")))
                        or (cand_arch == "VOLCANO" and not self._has_kw(tl, ("gunung", "lava", "vulkan", "magma", "meletus")))
                    )
                    if not has_parts:
                        if cand_arch not in allowed_arch or domain_bad:
                            kw_a["archetype"] = topic_arch
                        else:
                            kw_a["archetype"] = cand_arch
                    a["kwargs"] = kw_a
                    a["pos"] = [0, 0, 0]

            valid_assets = norm_assets
            if not valid_assets:
                if is_naval:
                    valid_assets = [{"id": "CARRIER_DECK", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"mode": "deck" if i % 3 != 1 else "console"}}]
                elif is_moon:
                    valid_assets = [{"id": "MOON" if i % 2 == 0 else "EARTH_MOON_SYSTEM", "pos": [0, 0, 0], "scale": 0.9}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                elif is_av:
                    valid_assets = [{"id": "AIRCRAFT_TIRE", "pos": [0, 0, 0], "scale": 1.15}]
                elif is_sp:
                    if topic_arch == "BLACK_HOLE":
                        valid_assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": "BLACK_HOLE"}}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                    elif topic_arch == "ROCKET_BOOSTER":
                        valid_assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": "ROCKET_BOOSTER"}}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                    else:
                        valid_assets = [{"id": "EARTH", "pos": [-10, 46, -10], "scale": 2.2}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                else:
                    valid_assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": topic_arch}}]

            # Outdoor sets look far better under crisp sky/dusk light; space scenes stay space; console interior stays interior
            is_console_mode = any(a["id"] == "CARRIER_DECK" and (a.get("kwargs") or {}).get("mode") == "console" for a in valid_assets)
            has_space_hero = any(a["id"] in ("EARTH", "MOON", "EARTH_MOON_SYSTEM", "SPACE_STATION", "CAPSULE", "STARFIELD") for a in valid_assets) and not any((a.get("kwargs") or {}).get("archetype") == "ROCKET_BOOSTER" for a in valid_assets)
            if is_console_mode:
                s["palette"] = "interior"
            elif has_space_hero:
                s["palette"] = "space"
            elif (any(a["id"] in ("AIRLINER", "RUNWAY", "CARRIER_DECK") for a in valid_assets) or (any(a["id"] == "PROCEDURAL_PROP" for a in valid_assets) and not any(a["id"] in ("HANGAR_BAY", "MISSION_CONTROL", "ISS_HYGIENE_BAY") for a in valid_assets))) and s["palette"] == "interior":
                s["palette"] = "day" if i % 2 == 1 else "dusk"

            # Never strand an empty RUNWAY shot without an aviation hero subject
            if valid_assets and all(a["id"] == "RUNWAY" for a in valid_assets):
                valid_assets.append({"id": "AIRLINER", "pos": [0, 2.5, 0], "scale": 0.95, "kwargs": {"flying": False}})
            for a in valid_assets:
                if a["id"] == "AIRLINER" and (a.get("kwargs") or {}).get("fuel_dump"):
                    a["kwargs"]["flying"] = True

            first_hero = next((a["id"] for a in valid_assets if a["id"] in hero_ids), None)
            if first_hero and first_hero == prev_hero:
                hero_streak += 1
                if hero_streak >= 3:
                    valid_assets = [a for a in valid_assets if a["id"] not in hero_ids] or (
                        [{"id": "PROCEDURAL_PROP", "pos": [0.0, 0.0, 0.0], "scale": 1.0, "kwargs": {"archetype": "EMALS_TRACK"}}]
                        if is_naval else
                        ([{"id": "AIRCRAFT_TIRE", "pos": [0.0, 0.0, 0.0], "scale": 1.2}, {"id": "NITROGEN_CART", "pos": [1.1, 0.3, 0.0], "scale": 1.0}]
                        if is_av else [{"id": "PROCEDURAL_PROP", "pos": [0.0, 0.0, 0.0], "scale": 1.0, "kwargs": {"archetype": topic_arch}}])
                    )
                    first_hero = None
                    hero_streak = 0
            else:
                hero_streak = 1 if first_hero else 0
            prev_hero = first_hero
            s["assets"] = valid_assets

            # Enforce obstruction-free camera framing per asset (prevents wall/mesh clipping from LLM coords)
            SAFE_RIGS = {
                "AIRLINER": (
                    ([(-8.2, -14.2, 4.8), (-6.4, -12.0, 4.0)], [0.0, 0.2, 1.8]),
                    ([(8.4, -13.6, 4.6), (6.5, -11.4, 3.8)], [0.0, 0.2, 1.8]),
                    ([(-7.4, -13.8, 5.4), (-5.8, -11.6, 4.5)], [0.0, 0.0, 1.9]),
                    ([(7.8, -12.4, 5.6), (6.0, -10.6, 4.6)], [0.0, 0.0, 1.9]),
                ),
                "RUNWAY": (
                    ([(-4.6, -9.2, 2.6), (-3.0, -6.8, 2.1)], [0.0, 1.5, 1.2]),
                    ([(4.4, -8.8, 2.8), (2.8, -6.2, 2.2)], [0.0, 1.5, 1.2]),
                    ([(-3.5, -7.8, 1.7), (-2.0, -5.8, 1.5)], [0.0, 1.8, 1.1]),
                    ([(3.6, -7.5, 1.9), (2.4, -5.4, 1.6)], [0.0, 1.5, 1.1]),
                ),
                "HANGAR_BAY": (
                    ([(1.9, -3.5, 1.85), (1.3, -2.8, 1.58)], [0.0, 0.6, 1.15]),
                    ([(-2.1, -3.6, 1.95), (-1.4, -2.7, 1.60)], [0.0, 0.5, 1.15]),
                    ([(2.4, -2.9, 1.45), (1.7, -2.3, 1.35)], [0.0, 0.8, 1.10]),
                    ([(-1.6, -4.1, 2.25), (-0.9, -3.1, 1.75)], [0.0, 0.6, 1.20]),
                ),
                "LANDING_GEAR": (
                    ([(-2.6, -5.6, 2.05), (-1.9, -4.7, 1.78)], [-0.48, 0.05, 1.48]),
                    ([(2.3, -5.5, 2.00), (1.6, -4.6, 1.72)], [-0.45, 0.05, 1.48]),
                    ([(-2.2, -5.3, 1.65), (-1.5, -4.4, 1.52)], [-0.48, 0.05, 1.42]),
                    ([(2.1, -5.7, 2.35), (1.4, -4.7, 1.92)], [-0.45, 0.05, 1.52]),
                ),
                "AIRCRAFT_TIRE": (
                    ([(-1.55, -3.9, 1.44), (-1.10, -3.2, 1.26)], [-0.52, 0.14, 0.85]),
                    ([(1.45, -3.8, 1.40), (0.95, -3.15, 1.20)], [-0.48, 0.14, 0.84]),
                    ([(-1.35, -3.65, 1.08), (-0.95, -3.05, 1.08)], [-0.52, 0.12, 0.80]),
                    ([(1.30, -3.9, 1.70), (0.85, -3.25, 1.38)], [-0.48, 0.14, 0.85]),
                ),
                "NITROGEN_CART": (
                    ([(1.6, -2.4, 1.45), (1.1, -1.95, 1.30)], [0.0, 0.2, 0.85]),
                    ([(-1.7, -2.3, 1.40), (-1.2, -1.85, 1.25)], [0.0, 0.2, 0.85]),
                ),
                "MISSION_CONTROL": (
                    ([(-1.6, -4.30, 2.25), (-0.9, -3.55, 2.00)], [0.0, 2.2, 1.45]),
                    ([(1.7, -4.20, 2.20), (1.0, -3.40, 1.95)], [0.0, 2.2, 1.40]),
                    ([(-0.9, -4.00, 1.95), (-0.3, -3.25, 1.80)], [0.0, 2.2, 1.42]),
                ),
                "ISS_HYGIENE_BAY": (
                    ([(0.55, -2.35, 1.55), (0.35, -1.95, 1.48)], [0.0, 0.4, 1.22]),
                    ([(-0.65, -2.40, 1.60), (-0.40, -1.95, 1.48)], [0.0, 0.4, 1.22]),
                ),
                "CAPSULE": (
                    ([(-7.8, -11.5, 4.4), (-5.8, -9.2, 3.6)], [0.0, 0.0, 2.0]),
                    ([(7.6, -11.0, 4.2), (5.8, -8.8, 3.5)], [0.0, 0.0, 2.0]),
                    ([(-6.5, 9.8, 3.8), (-4.8, 7.8, 3.2)], [0.0, 0.0, 2.0]),
                ),
                "SPACE_STATION": (
                    ([(-34.0, -125.0, 42.0), (-22.0, -108.0, 34.0)], [0.0, 0.0, -2.0]),
                    ([(38.0, -118.0, 36.0), (24.0, -102.0, 28.0)], [0.0, 0.0, -2.0]),
                ),
                "EARTH": (
                    ([(-8.0, -12.0, 4.0), (-5.0, -9.0, 3.0)], [0.0, 48.0, -9.0]),
                ),
                "MOON": (
                    ([(-1.2, -3.9, 1.55), (-0.8, -3.2, 1.45)], [0.0, 0.0, 1.35]),
                    ([(1.4, -3.8, 1.65), (0.9, -3.1, 1.50)], [0.0, 0.0, 1.35]),
                    ([(-0.4, -3.3, 1.25), (0.2, -2.8, 1.32)], [0.0, 0.0, 1.35]),
                ),
                "EARTH_MOON_SYSTEM": (
                    ([(-0.8, -5.6, 3.2), (0.2, -4.8, 2.8)], [0.0, 0.0, 1.45]),
                    ([(1.4, -5.4, 2.9), (0.6, -4.6, 2.5)], [0.0, 0.0, 1.45]),
                    ([(-1.5, -5.2, 2.6), (-0.7, -4.4, 2.3)], [0.0, 0.0, 1.45]),
                ),
                "CARRIER_DECK": (
                    ([(-5.2, -13.2, 6.4), (-4.0, -10.5, 5.1)], [0.0, 7.5, 1.2]),
                    ([(-2.0, -5.6, 1.75), (-1.7, -5.0, 1.68)], [-0.75, 2.5, 1.25]),
                    ([(2.6, -4.8, 2.05), (2.0, -4.0, 1.85)], [-0.75, 5.5, 1.25]),
                ),
                "PROCEDURAL_PROP": (
                    ([(-5.4, -7.8, 2.65), (-4.2, -6.4, 2.20)], [0.0, 0.0, 1.15]),
                    ([(5.4, -7.8, 2.65), (4.2, -6.4, 2.20)], [0.0, 0.0, 1.15]),
                    ([(-5.0, -7.4, 2.15), (-4.1, -6.3, 1.90)], [0.0, 0.0, 1.05]),
                ),
            }
            MIN_RADIUS = {
                "AIRLINER": 8.5,
                "RUNWAY": 3.2,
                "HANGAR_BAY": 2.4,
                "LANDING_GEAR": 4.2,
                "AIRCRAFT_TIRE": 3.1,
                "NITROGEN_CART": 1.75,
                "MISSION_CONTROL": 2.8,
                "ISS_HYGIENE_BAY": 1.5,
                "CARRIER_DECK": 2.0,
                "PROCEDURAL_PROP": 5.0,
                "CAPSULE": 7.0,
                "SPACE_STATION": 68.0,
                "EARTH": 26.0,
                "MOON": 2.4,
                "EARTH_MOON_SYSTEM": 3.8,
            }
            aids = [a["id"] for a in valid_assets]
            pri = next((x for x in ("EARTH_MOON_SYSTEM", "MOON", "SPACE_STATION", "CAPSULE", "CARRIER_DECK", "AIRLINER", "LANDING_GEAR", "AIRCRAFT_TIRE", "NITROGEN_CART", "PROCEDURAL_PROP", "MISSION_CONTROL", "ISS_HYGIENE_BAY", "HANGAR_BAY", "RUNWAY", "EARTH") if x in aids), None)
            if pri is None:
                pri = next((x for x in aids if x.startswith("CUSTOM_")), None)
            if pri in ("AIRLINER", "PROCEDURAL_PROP", "RUNWAY", "LANDING_GEAR", "CAPSULE", "SPACE_STATION", "CARRIER_DECK"):
                cam["lens_mm"] = 28 if pri in ("AIRLINER", "PROCEDURAL_PROP", "SPACE_STATION", "CAPSULE", "CARRIER_DECK") else 35
            elif pri == "MISSION_CONTROL" and cam["lens_mm"] > 35:
                cam["lens_mm"] = 35
            if pri == "EARTH":
                for a in valid_assets:
                    if a["id"] == "EARTH":
                        ap = list(a.get("pos", [0, 54, -10]))
                        if ap[1] < 25:
                            a["pos"] = [ap[0], 54.0, -10.0]
            if pri == "CARRIER_DECK" and is_console_mode:
                cam["lens_mm"] = 35
                cam["dolly"] = [[-1.55, -2.35, 2.25], [-1.18, -1.92, 1.96]]
                cam["target"] = [0.0, 0.15, 0.96]
                s["camera"] = cam
            elif pri == "CARRIER_DECK" and any(k in nar_low for k in ("detik", "kecepatan", "waktu", "sekon")):
                # Tight expressive hero stopwatch close-up matching qSPLHlrF6DE hq3.jpg
                cam["lens_mm"] = 50
                cam["dolly"] = [[-0.55, -4.25, 1.48], [-0.45, -3.95, 1.45]]
                cam["target"] = [-0.75, -2.50, 1.32]
                s["camera"] = cam
            elif pri in SAFE_RIGS:
                dolly = cam.get("dolly") or []
                tgt_chk = cam.get("target") or [0, 0, 1]
                invalid = not isinstance(dolly, list) or len(dolly) < 2
                if pri == "EARTH":
                    invalid = True
                if not invalid:
                    mid_x = 0.5 * (dolly[0][0] + dolly[1][0])
                    mid_y = 0.5 * (dolly[0][1] + dolly[1][1])
                    if "AIRLINER" in aids and (mid_x ** 2 + mid_y ** 2) ** 0.5 < 6.0:
                        invalid = True
                    for pt in dolly[:2]:
                        if not isinstance(pt, (list, tuple)) or len(pt) < 3 or (pri != "SPACE_STATION" and pt[2] < 0.45):
                            invalid = True
                            break
                        if "HANGAR_BAY" in aids and (pt[1] > 3.6 or pt[1] < -6.2 or pt[2] > 3.7 or abs(pt[0]) > 4.6):
                            invalid = True
                            break
                        if "MISSION_CONTROL" in aids and (pt[1] > -2.5 or pt[1] < -4.35 or pt[2] > 3.6 or tgt_chk[1] <= pt[1]):
                            invalid = True
                            break
                        if "PROCEDURAL_PROP" in aids and (pt[1] > -4.8 or pt[2] > 3.4):
                            invalid = True
                            break
                        if "RUNWAY" in aids and (pt[2] > 3.8 or pt[1] > -2.5):
                            invalid = True
                            break
                        if "CAPSULE" in aids and ((pt[0] ** 2 + pt[1] ** 2) ** 0.5 < 7.0):
                            invalid = True
                            break
                        if "SPACE_STATION" in aids and ((pt[0] ** 2 + pt[1] ** 2) ** 0.5 < 68.0):
                            invalid = True
                            break
                        if "MISSION_CONTROL" in aids and i > 4 and dolly == [[-1.8, -4.4, 2.25], [-1.0, -3.6, 2.0]]:
                            invalid = True
                            break
                        if "ISS_HYGIENE_BAY" in aids and (pt[1] > -0.9 or pt[1] < -3.8 or abs(pt[0]) > 1.8):
                            invalid = True
                            break
                        if "CARRIER_DECK" in aids and not is_console_mode and (pt[1] > -3.5 or pt[1] < -14.5 or pt[2] < 1.5 or pt[2] > 6.8):
                            invalid = True
                            break
                        for a in valid_assets:
                            mr = MIN_RADIUS.get(a["id"], 0.0)
                            if mr > 0 and a["id"] not in ("HANGAR_BAY", "MISSION_CONTROL", "ISS_HYGIENE_BAY", "RUNWAY", "CARRIER_DECK"):
                                ap = a.get("pos", [0, 0, 0])
                                d2 = ((pt[0] - ap[0]) ** 2 + (pt[1] - ap[1]) ** 2) ** 0.5
                                if d2 < mr * float(a.get("scale", 1.0)):
                                    invalid = True
                                    break
                        if invalid:
                            break
                if invalid:
                    rigs = SAFE_RIGS[pri]
                    d_pts, tgt = rigs[(i - 1) % len(rigs)]
                    pri_pos = next((a.get("pos", [0, 0, 0]) for a in valid_assets if a["id"] == pri), [0, 0, 0])
                    ox, oy = (pri_pos[0], pri_pos[1]) if pri not in ("HANGAR_BAY", "MISSION_CONTROL", "ISS_HYGIENE_BAY", "EARTH") else (0.0, 0.0)
                    is_fly = any(a["id"] == "AIRLINER" and (a.get("kwargs") or {}).get("flying") for a in valid_assets)
                    if is_fly:
                        d_pts = [(p[0], p[1], min(3.4, max(2.2, p[2] - 1.8))) for p in d_pts]
                        tgt = [tgt[0], tgt[1], 3.3]
                    cam["dolly"] = [[round(p[0] + ox, 2), round(p[1] + oy, 2), round(p[2], 2)] for p in d_pts]
                    cam["target"] = [round(tgt[0] + ox, 2), round(tgt[1] + oy, 2), round(tgt[2], 2)]
                    s["camera"] = cam

            # Asset-aware safe actor placement (prevents heads inside airplane wings / props or actors standing in thin air!)
            if pri in ("SPACE_STATION", "CAPSULE", "EARTH"):
                if is_iss:
                    if actorless_count < max_actorless:
                        actorless_count += 1
                        s["actors"] = []
                        continue
                    prev_actual = shots_all[i - 2]["camera"].get("preset") if i >= 2 else None
                    iss_preset = next(p for p in ("over_shoulder", "reaction_face", "pan", "wide_high_angle") if p != prev_actual)
                    prev_preset = iss_preset
                    s["assets"] = [{"id": "ISS_HYGIENE_BAY", "pos": [0, 0, 0], "scale": 1.0}]
                    s["palette"] = "interior"
                    s["camera"] = {"preset": iss_preset, "lens_mm": 35, "dolly": [[0.55, -2.35, 1.55], [0.35, -1.95, 1.48]], "target": [0.0, 0.4, 1.22]}
                    s["actors"] = [{"role": "ASTRONAUT_IVA", "pos": [0.0, 0.30, 0.16], "rot": 165, "action": "talk"}]
                    continue
                else:
                    # Non-ISS astronomy/Earth topic: NEVER hijack into ISS_HYGIENE_BAY bathroom!
                    if actorless_count < max_actorless:
                        actorless_count += 1
                        s["actors"] = []
                    else:
                        s["actors"] = [{"role": "ASTRONAUT", "pos": [-2.2, 41.0, -10.5], "rot": 155, "action": "float"}]
                    continue
            air_asset = next((a for a in valid_assets if a["id"] == "AIRLINER"), None)
            is_flying_shot = bool(air_asset and (air_asset.get("kwargs") or {}).get("flying"))
            if is_flying_shot:
                has_non_fuel_left = any(idx_s in flying_priority and idx_s > i for idx_s in flying_priority)
                reserve = len([idx_s for idx_s in flying_priority if idx_s > i]) if i not in flying_priority else 0
                if actorless_count + reserve < max_actorless:
                    actorless_count += 1
                    s["actors"] = []
                    continue
                air_asset["kwargs"]["flying"] = False
            is_sub_underwater = any(a["id"] == "PROCEDURAL_PROP" and (a.get("kwargs") or {}).get("archetype") == "SUBMARINE" for a in valid_assets) and "HANGAR_BAY" not in aids and "MISSION_CONTROL" not in aids
            if is_sub_underwater:
                if actorless_count < max_actorless:
                    actorless_count += 1
                    s["actors"] = []
                    continue
                # Put crew-accompanied submarine cutaway on dry-dock cradle in bright daylight (never black sky!)
                for a in valid_assets:
                    if a["id"] == "PROCEDURAL_PROP":
                        a["kwargs"] = dict(a.get("kwargs") or {})
                        a["kwargs"]["dry_dock"] = True
                if s["palette"] in ("night", "space", "interior"):
                    s["palette"] = "day" if i % 2 == 1 else "dusk"
            elif pri == "PROCEDURAL_PROP" and any((a.get("kwargs") or {}).get("archetype") == "BLACK_HOLE" for a in valid_assets):
                s["palette"] = "space"
                if "STARFIELD" not in aids:
                    valid_assets.append({"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4})
                if actorless_count < max_actorless:
                    actorless_count += 1
                    s["actors"] = []
                    continue
            elif pri == "PROCEDURAL_PROP" and s["palette"] in ("night", "space", "interior") and not is_sp:
                s["palette"] = "day" if i % 2 == 1 else "dusk"

            cam_x0 = (cam.get("dolly") or [[0]])[0][0]
            prop_actor = ([-0.35, -2.75, 0.0], -145) if cam_x0 < 0 else ([0.35, -2.75, 0.0], 145)
            SAFE_ACTOR_POS = {
                "AIRLINER": ([3.0, -4.2, 0.0], 155),
                "RUNWAY": ([-2.4, -3.2, 0.0], 145),
                "LANDING_GEAR": ([-1.25, 0.25, 0.0], 150),
                "AIRCRAFT_TIRE": ([-1.08, 0.32, 0.0], 150),
                "PROCEDURAL_PROP": prop_actor,
                "MISSION_CONTROL": ([0.0, -1.25, 0.0], 22),
                "HANGAR_BAY": ([-0.35, 0.35, 0.0], 155),
                "ISS_HYGIENE_BAY": ([0.0, 0.30, 0.16], 165),
                "CARRIER_DECK": ([0.0, -0.58, 0.0], 12) if is_console_mode else ([-0.75, -2.50, 0.0], 160),
            }
            def_role = "MECHANIC" if (is_av or not is_sp) else "ASTRONAUT_IVA"
            norm_actors = []
            for idx_ac, ac in enumerate(s.get("actors", [])):
                if isinstance(ac, str):
                    ac = {"role": ac.upper(), "action": "talk"}
                elif isinstance(ac, dict):
                    ac = dict(ac)
                else:
                    continue
                r = str(ac.get("role", def_role)).upper()
                ac["role"] = r if r in roles_list else def_role
                if not is_sp and ac["role"] in ("ASTRONAUT", "ASTRONAUT_IVA"):
                    ac["role"] = def_role
                ac["scale"] = min(1.1, max(0.9, float(ac.get("scale", 1.0))))
                safe_p, safe_rot = SAFE_ACTOR_POS.get(pri, ([-1.35, 0.25, 0.0], 155))
                ac_pos = ac.get("pos")
                inside_plane = (pri == "AIRLINER" and ac_pos and abs(ac_pos[0]) < 4.3 and abs(ac_pos[1]) < 3.6)
                inside_prop = (pri == "PROCEDURAL_PROP" and ac_pos and abs(ac_pos[0]) < 2.25 and abs(ac_pos[1]) < 2.35)
                bad_z = ac_pos and ("ISS_HYGIENE_BAY" not in aids and abs(float(ac_pos[2])) > 0.05)
                force_safe = pri in ("PROCEDURAL_PROP", "MISSION_CONTROL", "ISS_HYGIENE_BAY", "CARRIER_DECK", "AIRCRAFT_TIRE", "LANDING_GEAR", "NITROGEN_CART") or (pri or "").startswith("CUSTOM_")
                if not ac_pos or force_safe or inside_plane or inside_prop or bad_z or (pri in ("RUNWAY", "HANGAR_BAY") and abs(ac_pos[0] + 0.95) < 0.35):
                    ac["pos"] = [round(safe_p[0] + idx_ac * 1.1, 2), safe_p[1], round(safe_p[2], 2)]
                    ac["rot"] = safe_rot
                elif "rot" not in ac:
                    ac["rot"] = safe_rot
                # Universal collision guard: never allow any actor inside ANY solid hero asset bounding radius
                CLEARANCE = {"AIRCRAFT_TIRE": 1.05, "LANDING_GEAR": 1.15, "NITROGEN_CART": 1.05, "AIRLINER": 4.4, "PROCEDURAL_PROP": 2.30, "MOON": 1.45, "EARTH_MOON_SYSTEM": 2.20}
                for a_chk in valid_assets:
                    clr = CLEARANCE.get(a_chk["id"], 2.20 if a_chk["id"].startswith("CUSTOM_") else 0.0) * float(a_chk.get("scale", 1.0))
                    if clr > 0:
                        ap = a_chk.get("pos", [0, 0, 0])
                        dx = float(ac["pos"][0]) - float(ap[0])
                        dy = float(ac["pos"][1]) - float(ap[1])
                        dist = (dx * dx + dy * dy) ** 0.5
                        if dist < clr:
                            side_x = -clr if cam_x0 <= float(ap[0]) else clr
                            ac["pos"] = [round(float(ap[0]) + side_x + idx_ac * 0.8, 2), round(float(ap[1]) - 0.35, 2), round(float(ac["pos"][2]), 2)]
                if pri == "CARRIER_DECK" and is_console_mode:
                    ac["action"] = "operate"
                elif pri == "CARRIER_DECK" and any(k in nar_low for k in ("detik", "kecepatan", "waktu", "sekon")):
                    ac["action"] = "talk"
                    ac["prop"] = "stopwatch"
                if not ac.get("action"):
                    ac["action"] = "talk"
                norm_actors.append(ac)
            if not norm_actors:
                if i % 4 == 1 and actorless_count < max_actorless:
                    actorless_count += 1
                else:
                    safe_p, safe_rot = SAFE_ACTOR_POS.get(pri, ([-0.85 if is_av else -0.1, 0.25, 0.0], 165))
                    norm_actors = [{"role": def_role, "pos": list(safe_p), "rot": safe_rot, "action": "point" if is_av else "talk"}]
            s["actors"] = norm_actors
        return sb

    def _fallback_v3_storyboard(self, title: str, facts: list, n_shots: int, target_duration: int) -> dict:
        """Offline-safe v3 storyboard strictly in Bahasa Indonesia (filters out raw English sentences)."""
        fact_pool = []
        for f in facts:
            for sent in re.split(r"(?<=[.!?])\s+", f):
                sent = sent.strip()
                if not sent or self._is_english_text(sent):
                    continue
                if any(b in sent.lower() for b in ("==", "rujukan", "referensi", "et al", "ibid", "(", ")", "[", "]")):
                    continue
                w = sent.split()
                if 6 <= len(w) <= 16:
                    fact_pool.append(sent if sent[-1] in ".!?" else sent + ".")
                elif 17 <= len(w) <= 28 and "," in sent:
                    head = sent.split(",", 1)[0].strip()
                    if 6 <= len(head.split()) <= 16:
                        fact_pool.append(head + ".")
        tc = self._classify_topic(title)
        is_naval = tc["is_naval"]
        is_moon = tc["is_moon"]
        is_iss = tc["is_iss"]
        is_space = tc["is_space"]
        is_av = tc["is_av"]
        tl = title.lower()
        arch = tc["arch"]
        naval_pool = [
            "Tanjakan *ski jump* pada kapal induk lama membatasi bobot bahan bakar serta senjata pesawat.",
            "Ketapel *elektromagnetik* meluncurkan jet tempur dengan kendali daya arus searah tegangan menengah.",
            "Sistem tenaga terintegrasi *MVDC* memasok dorongan magnet instan tanpa mengandalkan reaktor nuklir.",
            "Kekuatan dorong ketapel dapat diatur presisi untuk meluncurkan *drone* ringan hingga pesawat berat.",
            "Rel induksi linier mengakselerasi jet tempur penuh hingga kecepatan lepas landas hanya dalam hitungan *detik*.",
        ]
        presets = ["wide_high_angle", "dolly_in", "over_shoulder", "reaction_face", "pan"]
        shots = []
        for idx in range(n_shots):
            if idx == 0:
                t_clean = title.strip()
                if re.match(r"^(?:kenapa|mengapa|bagaimana|apa|benarkah)\b", t_clean, re.I):
                    nar = t_clean if t_clean.endswith("?") else t_clean + "?"
                else:
                    nar = f"Kenapa fenomena *{t_clean.rstrip('?')}* bisa terjadi secara alami?"
            elif idx == n_shots - 1:
                nar = "Mekanisme fisika di balik fenomena tersebut menjelaskan semuanya secara *terukur*."
            elif idx - 1 < len(fact_pool):
                nar = fact_pool[idx - 1]
            elif is_naval:
                nar = naval_pool[idx % len(naval_pool)]
            else:
                nar = "Setiap proses alam bekerja presisi mengikuti hukum *fisika* yang dapat diukur."

            if is_moon and idx % 2 == 0:
                assets = [{"id": "EARTH_MOON_SYSTEM", "pos": [0, 0, 0], "scale": 0.9, "kwargs": {"mode": "polar"}}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                actors = [] if idx == 0 else [{"role": "ASTRONAUT_IVA", "pos": [-1.05, -0.85, 0.0], "rot": 165, "action": "talk"}]
                palette = "space"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-0.5, -5.8, 2.7], [0.2, -5.1, 2.4]], "target": [0.0, 0.0, 1.38]}
            elif is_moon:
                assets = [{"id": "MOON", "pos": [0.42, 0.30, 0.05], "scale": 0.78}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                actors = [{"role": "ASTRONAUT", "pos": [-0.55, -0.35, 0.0], "rot": 165, "action": "point"}]
                palette = "space"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[-0.3, -4.9, 1.75], [0.1, -4.3, 1.58]], "target": [0.0, 0.05, 1.20]}
            elif is_naval and idx % 4 == 0:
                assets = [{"id": "CARRIER_DECK", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"mode": "deck"}}]
                actors = [] if idx == 0 else [{"role": "GROUND_CREW", "pos": [-0.75, -2.50, 0.0], "rot": 160, "action": "talk"}]
                palette = "dusk"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-5.2, -13.2, 6.4], [-4.0, -10.5, 5.1]], "target": [0.0, 7.5, 1.2]}
            elif is_naval and idx % 4 == 1:
                assets = [{"id": "CARRIER_DECK", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"mode": "console"}}]
                actors = [{"role": "GROUND_CREW", "pos": [0.0, -0.78, 0.0], "rot": 12, "action": "operate"}]
                palette = "interior"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[-1.55, -2.35, 2.25], [-1.18, -1.92, 1.96]], "target": [0.0, 0.15, 0.96]}
            elif is_naval and idx % 4 == 2:
                assets = [{"id": "CARRIER_DECK", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"mode": "deck"}}]
                actors = [{"role": "MECHANIC" if idx % 8 == 6 else "GROUND_CREW", "pos": [-0.75, -2.50, 0.0], "rot": 160, "action": "talk"}]
                palette = "dusk" if idx % 2 == 0 else "day"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[-2.0, -5.6, 1.75], [-1.7, -5.0, 1.68]], "target": [-0.75, 2.5, 1.25]}
            elif is_naval:
                assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": "EMALS_TRACK"}}]
                actors = [{"role": "MECHANIC", "pos": [-0.35, -2.75, 0.0], "rot": -145, "action": "point"}]
                palette = "day"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-5.4, -7.8, 2.65], [-4.2, -6.4, 2.20]], "target": [0.0, 0.0, 1.15]}
            elif is_av and idx % 3 == 0:
                assets = [{"id": "RUNWAY", "pos": [0, 0, 0], "scale": 1.0}, {"id": "AIRLINER", "pos": [0, 2.0, 0], "scale": 1.0}]
                actors = [{"role": "GROUND_CREW", "pos": [-2.8, -1.5, 0.0], "rot": 140, "action": "point"}]
                palette = "dusk"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-5.5, -9.5, 3.2], [-3.8, -7.2, 2.6]], "target": [0, 1.5, 1.4]}
            elif is_av and idx % 3 == 1:
                assets = [{"id": "HANGAR_BAY", "pos": [0, 0, 0], "scale": 1.0}, {"id": "LANDING_GEAR", "pos": [0.2, 0.6, 0], "scale": 1.0}, {"id": "NITROGEN_CART", "pos": [-1.2, 0.8, 0], "scale": 1.0}]
                actors = [{"role": "MECHANIC", "pos": [-0.7, 0.1, 0.0], "rot": 145, "action": "operate"}]
                palette = "interior"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[1.8, -3.4, 1.8], [1.2, -2.7, 1.55]], "target": [0.0, 0.5, 1.1]}
            elif is_av:
                assets = [{"id": "AIRCRAFT_TIRE", "pos": [0, 0.2, 0], "scale": 1.25}]
                actors = [{"role": "CAPTAIN", "pos": [-0.95, 0.3, 0.0], "rot": 135, "action": "talk"}]
                palette = "day"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 50, "dolly": [[-1.6, -2.6, 1.5], [-1.1, -2.1, 1.35]], "target": [-0.2, 0.2, 0.75]}
            elif is_iss and idx % 3 == 0:
                assets = [{"id": "SPACE_STATION", "pos": [0, 0, 0], "scale": 1.0, "anim": {"type": "float_bob"}}, {"id": "EARTH", "pos": [-25, 110, -45], "scale": 4.2}, {"id": "STARFIELD", "pos": [0, 80, 10], "scale": 3.5}]
                actors = []
                palette = "space"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-35, -135, 48], [-20, -112, 38]], "target": [0, 5, -6]}
            elif is_iss and idx % 3 == 1:
                assets = [{"id": "ISS_HYGIENE_BAY", "pos": [0, 0, 0], "scale": 1.0}]
                actors = [{"role": "ASTRONAUT_IVA", "pos": [-0.1, 0.25, 0.18], "rot": 175, "action": "talk"}]
                palette = "interior"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[0.55, -2.35, 1.55], [0.35, -1.95, 1.48]], "target": [0.0, 0.5, 1.25]}
            elif is_space:
                if arch == "BLACK_HOLE":
                    assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": "BLACK_HOLE"}}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                    actors = [] if idx % 2 == 0 else [{"role": "ASTRONAUT", "pos": [-2.15, -0.8, 0.0], "rot": 155, "action": "float"}]
                    palette = "space"
                    cam = {"preset": presets[idx % len(presets)], "lens_mm": 28, "dolly": [[-4.2, -7.2, 2.3], [-3.1, -5.8, 2.0]], "target": [-0.55 if actors else 0.0, 0.0, 1.38]}
                else:
                    assets = [{"id": "PROCEDURAL_PROP" if arch == "ROCKET_BOOSTER" else "EARTH", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": arch}} if arch == "ROCKET_BOOSTER" else {"id": "EARTH", "pos": [0, 2.0, 0], "scale": 0.9}, {"id": "STARFIELD", "pos": [0, 44, 6], "scale": 2.4}]
                    actors = [{"role": "ASTRONAUT_IVA", "pos": [-1.0, -0.7, 0.0], "rot": 165, "action": "talk"}]
                    palette = "space"
                    cam = {"preset": presets[idx % len(presets)], "lens_mm": 35, "dolly": [[-0.4, -4.8, 1.8], [0.1, -4.1, 1.6]], "target": [0.0, 0.0, 1.2]}
            else:
                assets = [{"id": "PROCEDURAL_PROP", "pos": [0, 0, 0], "scale": 1.0, "kwargs": {"archetype": arch}}]
                actors = [{"role": "MECHANIC", "pos": [-1.8, -0.4, 0.0], "rot": 145, "action": "point" if idx % 2 == 0 else "talk"}]
                palette = "day" if idx % 2 == 0 else "dusk"
                cam = {"preset": presets[idx % len(presets)], "lens_mm": 35 if idx % 2 == 0 else 50, "dolly": [[-3.2, -4.9, 2.40], [-2.4, -4.0, 2.05]], "target": [0.0, 0.2, 1.0]}

            plain_words = [w.strip(".,;:!?*") for w in nar.split() if len(w.strip(".,;:!?*")) >= 4]
            kw_m = re.findall(r"\*([^*]+)\*", nar)
            cand_words = (kw_m[0].split() if kw_m else plain_words[:3])
            lbl_fb = ""
            for cw in cand_words:
                nxt = f"{lbl_fb} {cw}".strip() if lbl_fb else cw
                if len(nxt) <= 24:
                    lbl_fb = nxt
                else:
                    break
            lbl_fb = (lbl_fb or f"ADEGAN {idx+1}").upper()
            shots.append({
                "id": f"shot_{idx+1:02d}",
                "duration": round(target_duration / n_shots, 2),
                "palette": palette,
                "camera": cam,
                "narration": nar,
                "label_events": [{"at": 0.0, "text": lbl_fb}],
                "assets": assets,
                "actors": actors,
            })
        return {"title": title, "version": "3.0.0", "target_duration": float(target_duration), "shots": shots}

    # -------------------------------------------------------------------------
    # FASE 3: VOICEOVER GEMINI TTS & ANCHOR ALIGNMENT
    # -------------------------------------------------------------------------
    def generate_voiceover(self, sb_path: str, job_dir: str, voice: str = "Orus") -> bool:
        tts_cli = os.path.join(ENGINE_DIR, "tts_gemini.py")
        res = subprocess.run(
            [self.py_exe, tts_cli, sb_path, "--voice", voice, "--out-dir", job_dir],
            capture_output=True, text=True, cwd=HERE
        )
        ok = res.returncode == 0 and os.path.exists(os.path.join(job_dir, "narration_master.wav"))
        if not ok:
            tail = ((res.stderr or "") + "\n" + (res.stdout or "")).strip().splitlines()[-4:]
            print("[generate_voiceover ERROR]", " | ".join(tail), flush=True)
        return ok

    # -------------------------------------------------------------------------
    # FASE 4: HTML5 THREE.JS PREVIEW SHEET + REAL WEBGL 3D QUALITY GATE & AUTO-UPGRADE
    # -------------------------------------------------------------------------
    def _repair_broken_shot_js(self, sb_path: str, shot_errors: list) -> bool:
        if not shot_errors or not self.env.get("GEMINI_API_KEY"):
            return False
        sb = json.load(open(sb_path, "r", encoding="utf-8"))
        title = sb.get("title", "Sains & Teknologi")
        err_map = {}
        for e in shot_errors:
            if isinstance(e, dict) and e.get("id"):
                sid = e["id"]
                err_map[sid] = (err_map.get(sid, "") + " | " + str(e.get("error", ""))).strip(" |")
        broken = {
            s["id"]: {
                "narration": s.get("narration"),
                "action": s.get("action", ""),
                "env": s.get("env"),
                "setup_js": s.get("setup_js"),
                "update_js": s.get("update_js"),
                "issue": err_map[s["id"]],
            }
            for s in sb.get("shots", []) if s.get("id") in err_map
        }
        if not broken:
            return False
        allowed_envs = {"airport", "cabin_interior", "aircraft_cabin", "control_room", "valley_bridge", "engineering_site", "underwater", "globe_space", "deep_space", "ocean_coast", "science_lab"}
        prompt = (
            f'Perbaiki dan UPGRADE kode Three.js (DioramaStage) berikut untuk video bertopik "{title}" yang gagal audit kualitas WebGL 3D:\n'
            f"{json.dumps(broken, ensure_ascii=False)}\n\n"
            f"ATURAN PERBAIKAN WAJIB (STANDAR STUDIO 100%):\n"
            f"1. Jika issue mengandung `LOW_DETAIL_3D`, `MISSING_TOPIC_3D`, `FLOATING_PROP_3D`, atau cacat bentuk visual dari Vision QA: DILARANG KERAS menambahkan `new THREE.Mesh(...)` kecil berjumlah 1-2 mesh langsung ke `stage.scene.add(...)` (seperti bola permen / nampan kecil melayang di udara — itu langsung memicu `FLOATING_PROP_3D`!)! HAPUS mesh kecil melayang tersebut, dan gunakan helper utuh (`stage.addCabinSeat`, `stage.addEarCutaway`, dll.) ATAU rakit objek lengkap di dalam SATU `new THREE.Group()` berisi **10–14 sub-mesh berlapis** yang menapak lantai (`stage.snapToFloor(grp)`) atau di atas `stage.addPedestal({{x:0, z:0}})`!\n"
            f"2. Jika issue menyebut pose karakter atau `ORPHAN_CALLOUT` / `COLLIDING_3D` / `CLIPPED_OR_OFFSCREEN_3D`: sesuaikan `pose` karakter dengan `narration` & `action` (`pose: 'hold_head'` atau `'pain'` saat kesakitan/barotrauma, `pose: 'sit'` bersama `stage.addCabinSeat(...)` saat duduk santai/menelan/mengunyah di kabin, `pose: 'talk'` / `'point'` saat menjelaskan), dan ikatkan `stage.addCallout3D(targetMesh, 'LABEL', '#4ade80', 'top')` langsung ke variabel `THREE.Mesh` (utamakan `'top'` atau `'right'`)!\n"
            f"3. Pilihan `env` yang valid: `cabin_interior`, `aircraft_cabin`, `valley_bridge`, `engineering_site`, `control_room`, `airport`, `underwater`, `globe_space`, `deep_space`, `ocean_coast`, `science_lab`.\n"
            f"4. API valid: `stage.scene`, `stage.camera`, `stage.u`, `stage.mat`, `stage.metalMat`, `stage.glassMat`, `stage.glowMat`, `stage.roundedBox`, `stage.addPedestal`, `stage.snapToFloor`, `stage.allowFloat`, "
            f"`stage.addGlobe`, `stage.addGreatCircleRoute`, `stage.addFlatMapBoard`, `stage.addFlatMapRoute`, `stage.addAirliner`, `stage.addBlackHole`, `stage.addPlanet`, `stage.addSatellite`, `stage.addSubmarine`, "
            f"`stage.addSun`, `stage.addRainbowArc`, `stage.addMolecule`, `stage.addRocket`, `stage.addRadarScreen`, `stage.addStormCloud`, "
            f"`stage.addCutawayEngine`, `stage.addCabinWindow`, `stage.addCabinSeat`, `stage.addEarCutaway({{strained, blocked, equalizing}})` (memiliki `ear.userData.parts.eardrum/middleEar/eustachian/cochlea` untuk diikat ke `addCallout3D` — WAJIB pakai `addEarCutaway` untuk anatomi telinga!), `stage.addDataCard3D`, `stage.addSparkles`, "
            f"`stage.addCharacter({{role, x, z, rotY, pose:'point'|'talk'|'wave'|'walk'|'float'|'sit'|'hold_head'|'pain'|'shock'}})`, `stage.addArrow3D`, `stage.addCallout3D`, `stage.onHUD`, dan `THREE.*`.\n"
            f'Kembalikan JSON object mapping id -> {{"env": "...", "setup_js": "...", "update_js": "..."}}.'
        )
        try:
            fixes = self._gemini_json(prompt, timeout=60)
            if isinstance(fixes, dict):
                changed = False
                for s in sb.get("shots", []):
                    fx = fixes.get(s.get("id"))
                    if isinstance(fx, dict):
                        if isinstance(fx.get("env"), str) and fx["env"] in allowed_envs:
                            s["env"] = fx["env"]
                        if isinstance(fx.get("setup_js"), str) and fx["setup_js"].strip():
                            s["setup_js"] = fx["setup_js"].strip()
                            changed = True
                        if isinstance(fx.get("update_js"), str):
                            s["update_js"] = fx["update_js"].strip()
                            changed = True
                if changed:
                    with open(sb_path, "w", encoding="utf-8") as f:
                        json.dump(sb, f, indent=2, ensure_ascii=False)
                    return True
        except Exception:
            pass
        return False

    def _vision_audit_preview_sheet(self, sb_path: str, sheet_png: str) -> list:
        """Multimodal AI Vision QA Gate: visually inspects the actual rendered preview_sheet.png image like a strict human art director!"""
        if not sheet_png or not os.path.exists(sheet_png) or not self.env.get("GEMINI_API_KEY"):
            return []
        try:
            sb = json.load(open(sb_path, "r", encoding="utf-8"))
        except Exception:
            return []
        shots_meta = [
            {"id": s.get("id"), "panel": f"#{i+1:02d}", "narration": s.get("narration"), "action": s.get("action", "")}
            for i, s in enumerate(sb.get("shots", []))
        ]
        prompt = (
            f'Kamu adalah Penguji QA Visual 3D yang SANGAT KETAT untuk video "{sb.get("title", "")}".\n'
            f'Lihat gambar contact sheet hasil render WebGL terlampir secara langsung panel demi panel, dan cocokkan dengan daftar shot ini:\n'
            f'{json.dumps(shots_meta, ensure_ascii=False)}\n\n'
            f'CATATAN ELEMEN UI STANDAR (DESAIN BENAR, BUKAN BUG!):\n'
            f'- Teks di pojok kiri atas dengan garis vertikal (contoh: "| TEKANAN UDARA") adalah Header Bab HUD 2D, BUKAN callout.\n'
            f'- Kotak persegi besar gelap melayang di atas objek berisi nilai & sublabel (contoh: "TEKANAN TINGGI / ATMOSFER LUAR") adalah Kartu Data Holografik 3D (`addDataCard3D`), memang melayang di atas panggung tanpa tiang.\n'
            f'- Kotak pill label kecil (`addCallout3D`) memang ditempatkan di ATAS atau SAMPING objek dengan garis tipis menuju titik lingkaran kecil pada permukaan objek agar tidak menutupi objek — itu POSISI BENAR (jangan pernah menandai kotak teks callout di atas model sebagai melayang!).\n\n'
            f'Tandai HANYA panel/shot yang jelas memiliki CACAT GEOMETRI 3D PARAH pada gambar:\n'
            f'1. MEJA PEDESTAL KOSONG TERPISAH: piringan bundar pedestal berdiri kosong melompong di satu sisi sementara objek 3D utamanya terlempar jauh di sisi lain.\n'
            f'2. OBJEK 3D HANCUR / SALING MENEMBUS KASAR: pipa/panah raksasa menembus badan pesawat/karakter, dua landasan aspal bertumpuk menyilang 90 derajat, atau objek utama terpotong separuh keluar layar.\n'
            f'3. WAJAH KARAKTER TERTUTUP / MEMBELAKANGI KAMERA: karakter utama berdiri/duduk membelakangi kamera sehingga hanya punggungnya yang terlihat.\n\n'
            f'Kembalikan JSON object: {{"bad_shots": {{"shot_01": "VISION_QA: jelaskan cacat geometri 3D persis yang terlihat di panel", ...}}}} (jika semua panel rapi tanpa cacat geometri parah di atas, WAJIB kembalikan {{"bad_shots": {{}}}}).'
        )
        res = self._gemini_json(prompt, timeout=55, image_path=sheet_png)
        bad = (res or {}).get("bad_shots") if isinstance(res, dict) else None
        if not isinstance(bad, dict):
            return []
        valid_ids = {s.get("id") for s in sb.get("shots", [])}
        return [
            {"id": sid, "phase": "vision_qa", "error": str(reason)}
            for sid, reason in bad.items()
            if sid in valid_ids and str(reason).strip()
        ]

    def render_preview(self, sb_path: str, job_dir: str) -> str:
        sheet_png, errs = html3d_renderer.validate_and_render_preview(sb_path, job_dir)
        # Combine deterministic 3-point Box3 telemetry WITH real multimodal Vision QA inspection of preview_sheet.png!
        for attempt in range(3):
            vision_errs = self._vision_audit_preview_sheet(sb_path, sheet_png)
            all_errs = list(errs or []) + vision_errs
            if not all_errs:
                break
            prev_sb_raw = open(sb_path, "r", encoding="utf-8").read()
            prev_box3_ids = {e.get("id") for e in (errs or []) if isinstance(e, dict)}
            print(f"[html3d strict QA gate] Pass {attempt + 1}: fixing {len(all_errs)} geometric/visual issue(s)...", all_errs[:4])
            if not self._repair_broken_shot_js(sb_path, all_errs):
                break
            new_sheet, new_errs = html3d_renderer.validate_and_render_preview(sb_path, job_dir)
            # Guard: never keep an LLM rewrite on a shot that previously had 0 Box3 errors if the rewrite introduced a NEW Box3 error!
            new_box3_ids = {e.get("id") for e in (new_errs or []) if isinstance(e, dict)}
            regressed_ids = new_box3_ids - prev_box3_ids
            if regressed_ids:
                prev_sb = json.loads(prev_sb_raw)
                cur_sb = json.load(open(sb_path, "r", encoding="utf-8"))
                prev_map = {s.get("id"): s for s in prev_sb.get("shots", [])}
                for idx, s in enumerate(cur_sb.get("shots", [])):
                    if s.get("id") in regressed_ids and s.get("id") in prev_map:
                        cur_sb["shots"][idx] = prev_map[s["id"]]
                with open(sb_path, "w", encoding="utf-8") as f:
                    json.dump(cur_sb, f, indent=2, ensure_ascii=False)
                new_sheet, new_errs = html3d_renderer.validate_and_render_preview(sb_path, job_dir)
            sheet_png, errs = new_sheet, new_errs
        return sheet_png if sheet_png and os.path.exists(sheet_png) else ""

    # -------------------------------------------------------------------------
    # FASE 5: HTML5 THREE.JS WEBGL STREAM -> FFMPEG 1080x1920 -> QA
    # -------------------------------------------------------------------------
    def render_video(self, sb_path: str, job_dir: str, out_mp4: str, render_size: str = "540x960", log_cb=None, progress_cb=None) -> bool:
        words_path = os.path.join(job_dir, "words_master.json")
        audio_wav = os.path.join(job_dir, "narration_master.wav")
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)

        ok = html3d_renderer.render_mp4(
            sb_path=sb_path,
            words_path=words_path,
            audio_wav=audio_wav,
            out_mp4=out_mp4,
            render_size=render_size,
            fps=30,
            log_cb=log_cb,
            progress_cb=progress_cb,
        )
        if not ok or not os.path.exists(out_mp4):
            if log_cb:
                log_cb("GAGAL: Render HTML5 Three.js -> FFmpeg tidak menghasilkan file MP4 valid.")
            return False

        if progress_cb:
            progress_cb(95, "Verifikasi QA Video & Audio")
        qa_json_path = os.path.join(job_dir, "qa.json")
        qa = qa_video.run_qa(out_mp4, sb_path, words_path, out_json=qa_json_path)
        self._write_qa_md(job_dir, qa)
        if not qa.get("passed", True):
            reasons = "; ".join(qa.get("failures") or ["Metrik QA di luar ambang batas"])
            if log_cb:
                log_cb(f"PERINGATAN/GAGAL GERBANG QA: {reasons}")
            if qa.get("color", {}).get("luminance_p95", 0) < 0.10:
                return False

        # Auto-clean heavy intermediate TTS/SFX audio dumps (keep narration_master.wav for Live 3D playback)
        for pat in ("narration_dry.wav", "narration_tempo.wav", "narration_vo_dsp.wav", "narration_premaster.wav", "vo_chunk_*.wav", "*.browser.log"):
            for fp in glob.glob(os.path.join(job_dir, pat)):
                try:
                    os.remove(fp)
                except Exception:
                    pass
        shutil.rmtree(os.path.join(job_dir, "audio"), ignore_errors=True)
        return True

    def _write_qa_md(self, job_dir: str, qa: dict):
        aud = qa.get("audio", {})
        col = qa.get("color", {})
        status_str = "LULUS (100%)" if qa.get("passed", True) else ("PERLU PERHATIAN: " + "; ".join(qa.get("failures", [])))
        sync_stat = qa.get("caption_sync_status", "TIDAK DICEK")
        sync_pct = f"{round(qa['caption_sync_within_025_ratio']*100, 1)}%" if qa.get("caption_sync_within_025_ratio") is not None else sync_stat
        md = f"""# QA Report — {os.path.basename(qa.get('video_path', ''))}

- **Status Gerbang QA:** **{status_str}**
- **Durasi:** `{qa.get('duration_s')} dtk` | **Cuts:** `{qa.get('cut_count')}` (`{qa.get('cuts_per_100s')}/100s`)
- **Sinkronisasi Caption:** `{sync_pct}` (`{sync_stat}`) | **Stray `*` / `()`:** `{qa.get('stray_asterisks')} / {qa.get('stray_parens')}`
- **Warna:** Saturasi `{col.get('saturation_mean')}`, Luminance `{col.get('luminance_mean')}`, `p5={col.get('luminance_p5')}`
- **Audio:** `{aud.get('integrated_lufs')} LUFS`, True Peak `{aud.get('true_peak_dbfs')} dBFS`, LRA `{aud.get('lra_lu')} LU`, Jeda `{aud.get('pauses_32db_count')} kali`, Digital Silence `{aud.get('digital_silence_60db_count')} kali`
"""
        with open(os.path.join(job_dir, "QA_REPORT.md"), "w", encoding="utf-8") as f:
            f.write(md)

    def generate_publish_suggestions(self, sb_path: str, job_dir: str, research_data: dict = None) -> dict:
        """Generates 3 Shorts/Reels title options and a ready-to-paste description grounded in storyboard facts."""
        sb = json.load(open(sb_path, "r", encoding="utf-8"))
        title = sb.get("title", "Video Diorama 3D")
        narration_summary = " ".join(s.get("narration", "").replace("*", "") for s in sb.get("shots", [])[:6])

        res = None
        if self.env.get("GEMINI_API_KEY"):
            prompt = (
                f'Buat saran publikasi YouTube Shorts / TikTok / Reels bahasa Indonesia untuk video berjudul "{title}".\n'
                f'Cuplikan narasi terverifikasi: "{narration_summary}"\n'
                f'Aturan: jangan mengarang angka/fakta di luar narasi; judul singkat tajam (<=65 karakter); '
                f'deskripsi 2-3 kalimat padat + 5 hashtag relevan.\n'
                f'Kembalikan JSON object: {{"titles": ["judul 1", "judul 2", "judul 3"], "description": "teks deskripsi + hashtag"}}'
            )
            try:
                cand = self._gemini_json(prompt, timeout=20)
                if isinstance(cand, dict) and isinstance(cand.get("titles"), list) and cand.get("description"):
                    res = {
                        "titles": [str(t).strip() for t in cand["titles"][:3] if str(t).strip()],
                        "description": str(cand["description"]).strip(),
                    }
            except Exception:
                res = None

        if not res or not res.get("titles"):
            tc_pub = self._classify_topic(title)
            tags = "#LuarAngkasa #Astronomi #Sains #Shorts #Edukasi" if tc_pub["is_space"] else ("#Aviasi #Pesawat #Teknik #Shorts #Edukasi" if tc_pub["is_av"] else "#Sains #FaktaUnik #Edukasi #Shorts #DoyanBelajar")
            res = {
                "titles": [
                    title if len(title) <= 65 else title[:62] + "...",
                    f"Fakta Sains: {title}"[:65],
                    f"Penjelasan 3D: {title}"[:65],
                ],
                "description": f"{title}. {narration_summary[:180].strip()}...\n\n{tags}",
            }

        out_p = os.path.join(job_dir, "publish_suggestions.json")
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        return res
