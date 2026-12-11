#!/usr/bin/env python3
"""Autonomous Video Production Agent v3 (Blender 3D Diorama + Gemini TTS).

Pipeline:
1. Factual Research (Wikipedia ID/EN + optional Gemini query expansion, zero fabricated facts).
2. Storyboard v3 Generation (Style Bible + Registry assets + lint_scene auto-repair).
3. Voiceover & Anchor Sync (tts_gemini.py -> Gemini 3.8 Flash TTS / Edge-TTS fallback).
4. 3D Preview Sheet (Blender EEVEE Next + stitch_preview.py).
5. Parallel Blender Render -> 1080x1920 Overlay Encode -> out/Hasil_Video/ + QA.
"""
import concurrent.futures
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

import lint_scene
import qa_video


def find_blender_exe() -> str:
    cand = os.path.join(HERE, ".blender", "blender-4.2.4-windows-x64", "blender.exe")
    if os.path.exists(cand):
        return cand
    found = shutil.which("blender")
    if found:
        return found
    raise FileNotFoundError("Blender 4.2+ tidak ditemukan di .blender/ maupun PATH.")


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

    def _gemini_json(self, prompt: str, timeout: int = 45):
        api_key = self.env.get("GEMINI_API_KEY", "")
        if not api_key:
            return None
        default_models = [
            "gemini-4-hydrogen",
            "gemini-3-flash-preview",
            "gemini-3.1-flash-lite-preview",
            "gemini-flash-lite-latest",
        ]
        candidates = default_models
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        }
        for model in candidates:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            for attempt in range(2):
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
        is_av = cls._has_kw(tl, ("pesawat", "roda pendarat", "ban pesawat", "landing gear", "sayap pesawat", "kokpit", "jet tempur", "pesawat jet", "aviasi", "avtur", "turbin", "turbofan", "pilot", "boeing", "airbus", "penerbangan", "bandara")) and not is_naval and not is_space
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
    # FASE 2: STORYBOARD v3 (3D BLENDER ASSETS + LINTER AUTO-REPAIR)
    # -------------------------------------------------------------------------
    def _load_allowed_vocab(self):
        assets = ["SPACE_STATION", "CAPSULE", "ISS_HYGIENE_BAY", "EARTH_SHOWER", "WATER_POUCH", "HYGIENE_KIT", "WATER_BLOB", "ECLSS_WATER_RECYCLER", "MISSION_CONTROL", "EARTH", "STARFIELD"]
        if os.path.exists(self.registry_path):
            reg = json.load(open(self.registry_path, "r", encoding="utf-8")).get("assets", {})
            if reg:
                assets = list(reg.keys())
        roles = ["ASTRONAUT_IVA", "ASTRONAUT", "CONTROLLER", "CAPTAIN", "COPILOT", "GROUND_CREW", "MECHANIC", "ATC", "PASSENGER_A", "PASSENGER_B"]
        if os.path.exists(self.bible_path):
            cb = json.load(open(self.bible_path, "r", encoding="utf-8")).get("cast_bible", {})
            if cb:
                roles = list(cb.keys())
        return assets, roles

    def generate_storyboard_v3(self, research_data: dict, job_dir: str, target_duration: int = 90, outro_cta: bool = True, log_cb=None, progress_cb=None) -> str:
        os.makedirs(job_dir, exist_ok=True)
        title = research_data["title"]
        details = research_data.get("details", "")
        facts_block = "\n\n".join(f"- {s['title']}: {s['summary']}" for s in research_data.get("sources", [])[:4])
        assets_list, roles_list = self._load_allowed_vocab()

        n_shots = 20 if target_duration >= 75 else 11
        word_min = 215 if target_duration >= 75 else 110
        word_max = 245 if target_duration >= 75 else 135

        sb = None
        if self.env.get("GEMINI_API_KEY"):
            prompt = f"""Kamu adalah sutradara dokumenter 3D Diorama Shorts.
Buat storyboard JSON v3 untuk topik: "{title}".
Detail/sudut pandang user: "{details or '(Kosong - susun alur edukatif terbaik dari fakta)'}".

FAKTA TERVERIFIKASI (SATU-SATUNYA SUMBER KLAIM):
{facts_block}

ATURAN KERAS ANTI-BOHONG & BAHASA:
0. BAHASA INDONESIA 100% WAJIB: SEMUA kalimat `narration` dan `label_events` WAJIB menggunakan Bahasa Indonesia yang alami dan baku. Jika ada fakta sumber berbahasa Inggris, terjemahkan maknanya ke Bahasa Indonesia — DILARANG KERAS menyelipkan kalimat Bahasa Inggris!
1. HANYA sebutkan angka, tanggal, persen, tekanan, suhu, atau nama tokoh yang ADA di FAKTA TERVERIFIKASI atau Judul/Detail Topik user. Jika angka tidak tercantum di sumber, jelaskan mekanisme fisika/prosesnya secara kualitatif — DILARANG KERAS mengarang angka atau statistik palsu!
2. Buat PERSIS {n_shots} shot, total kata seluruh narration antara {word_min}-{word_max} kata (Bahasa Indonesia dokumenter, 10-14 kata per shot).
3. Tandai 1-2 frasa kunci per shot dengan *bintang* (contoh: *gas nitrogen*).
4. "label_events": WAJIB array berisi 1 dict berteks 2-4 kata BAHASA INDONESIA (minimal 6 huruf, JANGAN 1 huruf): [{{"at": 0.0, "text": "PROSEDUR FUEL DUMPING"}}].
5. "palette" hanya boleh: ["day", "dawn", "dusk", "night", "interior", "space"].
6. "camera": {{"preset": salah satu ["wide_high_angle","dolly_in","over_shoulder","reaction_face","insert_macro","pan","orbit"], "lens_mm": salah satu [28,35,50], "dolly": [[x0,y0,z0],[x1,y1,z1]], "target": [tx,ty,tz]}}.
   JANGAN mengulang preset kamera yang sama dua shot berturut-turut!
7. "assets": pilih 1-3 ID dari {assets_list}. "kwargs" HARUS ditaruh DI DALAM object asset, JANGAN di root shot!
   - ATURAN KERAS ANTI-FOOTAGE-ASAL: DILARANG meminjam aset yang tidak sesuai konteks topik hanya karena sudah tersedia! Setiap objek visual WAJIB sesuai dengan isi kalimat.
   - Topik AVIASI: gunakan `RUNWAY`, `AIRLINER` (bila adegan terbang membuang bahan bakar di udara, set `"kwargs":{{"flying":true,"fuel_dump":true}}` + `"actors":[]` pada 2-3 shot udara saja), `LANDING_GEAR` (anim `{{"type":"touchdown"}}`), `AIRCRAFT_TIRE` (boleh tambah `"kwargs":{{"cutaway":true}}`), `HANGAR_BAY`, `NITROGEN_CART`, `MISSION_CONTROL`.
   - Topik BULAN / ORBIT / GERHANA / ASTRONOMI BUMI-BULAN: WAJIB gunakan `MOON`, `EARTH_MOON_SYSTEM`, `EARTH`, `STARFIELD` (DILARANG memakai `ISS_HYGIENE_BAY`, `SPACE_STATION`, `MISSION_CONTROL`).
   - Topik KAPAL INDUK / KETAPEL ELEKTROMAGNETIK / ANGKATAN LAUT: gunakan `CARRIER_DECK` (`"kwargs":{{"mode":"deck"}}` atau `"mode":"console"`), `PROCEDURAL_PROP` (`"kwargs":{{"archetype":"EMALS_TRACK"}}`), dan `MISSION_CONTROL`.
   - Topik STASIUN ISS / KAPSUL ASTRONOT: gunakan `SPACE_STATION`, `CAPSULE`, `ISS_HYGIENE_BAY`, `EARTH`, `STARFIELD` HANYA jika topiknya memang membahas ISS/kapsul/stasiun antariksa.
   - Topik SAINS/TEKNIK/UMUM LAIN (atau objek khusus yang belum ada di registry): WAJIB pakai `PROCEDURAL_PROP` dengan `archetype` yang tepat (`TURBINE_ENGINE|SUBMARINE|VOLCANO|ROCKET_BOOSTER|REACTOR_CORE|BATTERY_CELL|EMALS_TRACK|ICE_CRYSTAL|SCIENCE_PRISM`) ATAU rakit model prosedural spesifik konteks yang **DETAIL (8–12 parts)** lewat custom `"parts":[{{"shape":"cylinder|cube|sphere|cone|torus","pos":[x,y,z],"rot":[rx,ry,rz],"scale":[sx,sy,sz],"token":"livery_gold|metal_hull|emissive_cyan|emissive_warm|aircraft_white|livery_red","anim":"spin|pulse"}}]` — **WAJIB sertakan konteks dudukan/induk fisiknya** (misal komponen mesin menempel di sayap/rangka, katup menempel di pipa, bukan benda telanjang melayang atau berdiri sendirian tanpa konteks). JANGAN PERNAH memakai `MISSION_CONTROL` atau `ISS_HYGIENE_BAY` sebagai pelarian!
   - Boleh tambahkan `"infographics": [{{"type":"flow_arrow","start":[x0,y0,z0],"end":[x1,y1,z1],"token":"livery_gold"}}]` untuk panah aliran udara/gaya/tekanan 3D!
   - Set darat/hangar (`RUNWAY`, `HANGAR_BAY`, `MISSION_CONTROL`) letakkan pada pos [0,0,0]. Jangan ulangi aset hero yang sama >2 shot berturut-turut!
8. "actors": pilih role dari {roles_list} (aviasi: `CAPTAIN`, `COPILOT`, `MECHANIC`, `GROUND_CREW`, `ATC`; antariksa: `ASTRONAUT`, `ASTRONAUT_IVA`, `CONTROLLER`; topik umum: `MECHANIC`, `CAPTAIN`, `PASSENGER_A`), action dari ["idle","float","talk","operate","point","react","walk","run"], opsional `"beat_action":"react|point"`, minimal 75% shot memiliki actor!

Kembalikan JSON object valid dengan struktur:
{{
  "title": "{title}",
  "version": "3.0.0",
  "watermark": "Doyanbelajar1",
  "outro_cta": {str(bool(outro_cta)).lower()},
  "target_duration": {float(target_duration)},
  "shots": [ ... ]
}}"""
            try:
                cand = self._gemini_json(prompt, timeout=90)
                if isinstance(cand, dict) and isinstance(cand.get("shots"), list) and len(cand["shots"]) >= 8:
                    sb = cand
            except Exception:
                sb = None

        if sb is None:
            fb_facts = ([research_data["details"]] if research_data.get("details") else []) + research_data.get("facts", [])
            sb = self._fallback_v3_storyboard(title, fb_facts, n_shots, target_duration)

        # Fact-Check Pass + Hard Indonesian Language Gate + Build-First Custom 3D Asset Gate
        sb = self._verify_and_ground_claims(sb, research_data)
        sb = self._sanitize_storyboard_v3(sb, assets_list, roles_list)
        sb = self._ensure_indonesian_storyboard(sb, title)
        sb = self._build_missing_custom_assets(sb, title, research_data.get("details", ""), log_cb=log_cb, progress_cb=progress_cb)

        # Laporkan jika pipeline membuat aset 3D prosedural baru (anti-aset-asal)
        proc_desc = []
        for s in sb.get("shots", []):
            for a in s.get("assets", []):
                if a.get("id") == "PROCEDURAL_PROP":
                    kw = a.get("kwargs") or {}
                    if isinstance(kw.get("parts"), list) and kw["parts"]:
                        proc_desc.append(f"custom 3D ({len(kw['parts'])} parts)")
                    elif kw.get("archetype"):
                        proc_desc.append(str(kw["archetype"]))
        if proc_desc:
            uniq = ", ".join(dict.fromkeys(proc_desc))
            msg = f"Sedang membuat aset 3D baru (prosedural): {uniq} untuk topik '{title}'"
            if progress_cb:
                progress_cb(22, msg)
            if log_cb:
                log_cb(msg)
        sb = self._save_new_procedural_assets(sb, title, log_cb=log_cb)
        sb["watermark"] = "Doyanbelajar1"
        sb["outro_cta"] = bool(outro_cta)

        sb_path = os.path.join(job_dir, "storyboard_v3.json")
        with open(sb_path, "w", encoding="utf-8") as f:
            json.dump(sb, f, indent=2, ensure_ascii=False)

        script_txt = "\n".join(
            f"[{s['id']}] ({s['label_events'][0]['text']}) {s['narration'].replace('*', '')}"
            for s in sb["shots"]
        )
        with open(os.path.join(job_dir, "script.txt"), "w", encoding="utf-8") as f:
            f.write(script_txt)

        return sb_path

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
        return res.returncode == 0 and os.path.exists(os.path.join(job_dir, "narration_master.wav"))

    # -------------------------------------------------------------------------
    # FASE 4: 3D PREVIEW SHEET
    # -------------------------------------------------------------------------
    def render_preview(self, sb_path: str, job_dir: str) -> str:
        blender_exe = find_blender_exe()
        thumbs_dir = os.path.join(job_dir, "preview_thumbs")
        sheet_png = os.path.join(job_dir, "preview_sheet.png")
        r_cli = os.path.join(ENGINE_DIR, "render_preview_sheet.py")
        s_cli = os.path.join(ENGINE_DIR, "stitch_preview.py")
        br = subprocess.run([blender_exe, "-b", "--python-exit-code", "1", "-P", r_cli, "--", sb_path, thumbs_dir], capture_output=True, text=True, cwd=HERE)
        if br.returncode != 0:
            print("[preview blender error]", (br.stderr or br.stdout)[-400:])
        subprocess.run([self.py_exe, s_cli, sb_path, thumbs_dir, sheet_png], capture_output=True, cwd=HERE)
        return sheet_png if os.path.exists(sheet_png) else ""

    # -------------------------------------------------------------------------
    # FASE 5: PARALLEL BLENDER RENDER -> OVERLAY -> QA -> CLEANUP
    # -------------------------------------------------------------------------
    def _inject_word_beats(self, sb_path: str, words_path: str):
        """Sync shot beat_frame to exact high-impact spoken word timestamps from words_master.json."""
        if not os.path.exists(words_path) or not os.path.exists(sb_path):
            return
        try:
            sb = json.load(open(sb_path, "r", encoding="utf-8"))
            wdata = json.load(open(words_path, "r", encoding="utf-8"))
            words = wdata.get("words", wdata) if isinstance(wdata, dict) else wdata
            if not words:
                return
            beat_kw = ("sentuh", "gesek", "rem", "panas", "meledak", "tekan", "nitrogen", "lapisan", "aliran", "melayang", "semprot", "hisap", "kecepatan", "km", "260", "200")
            t_cur = 0.0
            for s in sb.get("shots", []):
                dur = float(s.get("duration", 4.0))
                t0, t1 = t_cur, t_cur + dur
                total_f = max(12, int(round(dur * 30.0)))
                in_win = [w for w in words if t0 + 0.25 <= float(w.get("start", 0)) <= t1 - 0.35]
                hit = next((w for w in in_win if any(k in str(w.get("word", w.get("text", ""))).lower() for k in beat_kw)), None)
                if not hit and in_win:
                    hit = in_win[len(in_win) // 2]
                if hit:
                    rel_f = int(round((float(hit["start"]) - t0) * 30.0))
                    s["beat_frame"] = max(8, min(total_f - 8, rel_f))
                    s["beat_word"] = str(hit.get("word", hit.get("text", "")))
                t_cur = t1
            with open(sb_path, "w", encoding="utf-8") as f:
                json.dump(sb, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def render_video(self, sb_path: str, job_dir: str, out_mp4: str, render_size: str = "540x960", log_cb=None, progress_cb=None) -> bool:
        self._inject_word_beats(sb_path, os.path.join(job_dir, "words_master.json"))
        blender_exe = find_blender_exe()
        build_cli = os.path.join(ENGINE_DIR, "blender", "build_scene.py")
        overlay_cli = os.path.join(ENGINE_DIR, "overlay.py")
        frames_dir = os.path.join(job_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)

        shots = json.load(open(sb_path, "r", encoding="utf-8")).get("shots", [])
        n_shots = max(1, len(shots))
        done_count = 0

        def run_shot(idx: int):
            nonlocal done_count
            proc = subprocess.run(
                [blender_exe, "-b", "--python-exit-code", "1", "-P", build_cli, "--", sb_path, frames_dir, render_size, "30", str(idx)],
                capture_output=True, text=True, cwd=HERE
            )
            shot_pngs = glob.glob(os.path.join(frames_dir, f"shot_{idx:02d}", "*.png"))
            rc = proc.returncode if shot_pngs else (proc.returncode or 1)
            done_count += 1
            pct = 45 + int(43 * done_count / n_shots)
            if progress_cb:
                progress_cb(pct, f"Render Blender 3D ({done_count}/{n_shots} shot)")
            if log_cb:
                if rc != 0:
                    err_tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
                    log_cb(f"ERROR Blender Shot {idx} (code {rc}, {len(shot_pngs)} frames): {' | '.join(err_tail)}")
                else:
                    log_cb(f"Blender Shot {idx} selesai ({done_count}/{n_shots}, {len(shot_pngs)} frame).")
            return rc

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            codes = list(ex.map(run_shot, range(1, n_shots + 1)))
        if any(codes):
            if log_cb:
                log_cb("GAGAL: Ada shot Blender yang error/kosong. Produksi dihentikan agar tidak menghasilkan video hitam.")
            return False

        if progress_cb:
            progress_cb(90, "Komposit Overlay 1080p, Watermark Doyanbelajar1 & Audio")
        if log_cb:
            log_cb("Mengomposit overlay 1080x1920, watermark Doyanbelajar1 & audio mastering...")
        ov = subprocess.run(
            [self.py_exe, overlay_cli, sb_path, frames_dir, "-o", out_mp4, "--size", "1080x1920", "--fps", "30"],
            capture_output=True, text=True, cwd=HERE
        )
        if ov.returncode != 0 or not os.path.exists(out_mp4):
            return False

        if progress_cb:
            progress_cb(95, "Verifikasi QA Video & Audio")
        words_path = os.path.join(job_dir, "words_master.json")
        qa_json_path = os.path.join(job_dir, "qa.json")
        qa = qa_video.run_qa(out_mp4, sb_path, words_path, out_json=qa_json_path)
        self._write_qa_md(job_dir, qa)
        if qa.get("color", {}).get("luminance_p95", 0) < 0.08:
            if log_cb:
                log_cb("GAGAL QA: Video terdeteksi gelap/kosong (luminance_p95 < 0.08).")
            return False

        # Auto-clean heavy intermediate frame dumps to keep disk clean
        shutil.rmtree(frames_dir, ignore_errors=True)
        shutil.rmtree(os.path.join(job_dir, "preview_thumbs"), ignore_errors=True)
        return True

    def _write_qa_md(self, job_dir: str, qa: dict):
        aud = qa.get("audio", {})
        col = qa.get("color", {})
        md = f"""# QA Report — {os.path.basename(qa.get('video_path', ''))}

- **Durasi:** `{qa.get('duration_s')} dtk` | **Cuts:** `{qa.get('cut_count')}` (`{qa.get('cuts_per_100s')}/100s`)
- **Karakter Beranimasi:** `{round(qa.get('character_ratio', 0)*100, 1)}%` | **Stray `*`:** `{qa.get('stray_asterisks')}`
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
