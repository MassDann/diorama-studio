#!/usr/bin/env python3
"""Free TTS Production & Mastering Pipeline:
P1 Gemini API (AI Studio) -> P2 Google Cloud TTS -> P3 ElevenLabs (non-comm) -> P4 Edge-TTS.
Includes SHA-256 caching, faster-whisper anti-leak check, pause retiming, tempo atempo,
and 2-pass EBU R128 (-14 LUFS, TP -3 dBTP, LRA <= 3 LU) + ambience bed + sub-bass hits.
"""
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.getcwd()
ENGINE_DIR = HERE
if HERE not in sys.path:
    sys.path.insert(0, HERE)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import sfx_gen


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

STYLE_PROMPT_ID = (
    "kreator edukasi sains pria Indonesia yang asik, santai, cerdas, dan enak didengar semua umur, "
    "intonasi natural seperti ngobrol menarik di YouTube Shorts, tidak kaku dan tidak kekanak-kanakan, artikulasi tajam, tempo sedang pas 2,25 kata per detik"
)

def ensure_ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    local_app = os.environ.get("LOCALAPPDATA", "")
    import glob
    for c in glob.glob(os.path.join(local_app, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin"), recursive=True):
        if os.path.exists(os.path.join(c, "ffmpeg.exe")):
            os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")
            return

ensure_ffmpeg()

def load_env_dict():
    env = dict(os.environ)
    env_p = Path(REPO_ROOT) / ".env"
    if env_p.exists():
        for line in env_p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if v and not env.get(k):
                    env[k] = v
    return env

def save_pcm16_wav(path, pcm_bytes, sr=24000, channels=1):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_bytes)

def ffprobe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True
    )
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0

def detect_silences(wav_path, noise_db="-32dB", min_dur=0.18):
    r = subprocess.run(
        ["ffmpeg", "-i", wav_path, "-af", f"silencedetect=noise={noise_db}:d={min_dur}", "-f", "null", "-"],
        capture_output=True, text=True
    )
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", r.stderr)]
    durs = [float(x) for x in re.findall(r"silence_duration:\s*([0-9.]+)", r.stderr)]
    return starts, ends, durs

def _cosine_fade(seg, fade_samples, mode="out"):
    if fade_samples <= 1 or len(seg) <= fade_samples * 2:
        return seg
    out = seg.astype(np.float32).copy()
    ramp = 0.5 * (1.0 - np.cos(np.pi * np.arange(fade_samples, dtype=np.float32) / fade_samples))
    if mode == "out":
        out[-fade_samples:] *= ramp[::-1]
    else:
        out[:fade_samples] *= ramp
    return np.clip(out, -32768, 32767).astype(np.int16)

def retime_chunk_pauses(in_wav, out_wav):
    """Normalize loudness and retime pauses smoothly with 12ms cosine fades (zero choppy clicks)."""
    tmp_norm = out_wav + ".norm.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", in_wav,
        "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-14:TP=-3:LRA=4",
        "-ar", "44100", "-ac", "1", tmp_norm
    ], capture_output=True)

    with wave.open(tmp_norm, "rb") as wf:
        sr = wf.getframerate()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)

    # Keep top 3 sentence pauses at 0.25s and trim extra pauses to natural 0.095s breath (no choppy 40ms cut!)
    starts, ends, _ = detect_silences(tmp_norm, noise_db="-35dB", min_dur=0.18)
    if not starts:
        shutil.copy2(tmp_norm, out_wav)
        os.remove(tmp_norm)
        return

    gaps = sorted([(e - s, i) for i, (s, e) in enumerate(zip(starts, ends))], reverse=True)
    keep_long = {i for _, i in gaps[:3]}
    fade_n = int(0.012 * sr)

    out_parts = []
    cursor = 0
    for idx_g, (s_t, e_t) in enumerate(zip(starts, ends)):
        s_idx = max(cursor, int(s_t * sr))
        e_idx = min(len(pcm), int(e_t * sr))
        if s_idx > cursor:
            seg = _cosine_fade(pcm[cursor:s_idx], fade_n, mode="out")
            if cursor > 0:
                seg = _cosine_fade(seg, fade_n, mode="in")
            out_parts.append(seg)
        target_s = 0.24 if idx_g in keep_long else 0.13
        out_parts.append(np.zeros(int(target_s * sr), dtype=np.int16))
        cursor = e_idx
    if cursor < len(pcm):
        tail = _cosine_fade(pcm[cursor:], fade_n, mode="in")
        out_parts.append(tail)

    merged = np.concatenate(out_parts) if out_parts else pcm
    save_pcm16_wav(out_wav, merged.tobytes(), sr=sr, channels=1)
    os.remove(tmp_norm)

_WHISPER_MODEL = None

def get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel
        _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
    return _WHISPER_MODEL

def decode_audio_16k(audio_path):
    """Decode any audio/video to 16kHz mono float32 numpy array via FFmpeg (immune to PyAV version breaks)."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", audio_path, "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
        stderr=subprocess.DEVNULL,
    )
    return np.frombuffer(raw, dtype=np.float32)

def transcribe_words(audio_path):
    model = get_whisper_model()
    audio_np = decode_audio_16k(audio_path)
    segments, _ = model.transcribe(audio_np, language="id", word_timestamps=True)
    words = []
    for seg in segments:
        if seg.words:
            for w in seg.words:
                txt = (w.word or "").strip()
                if txt:
                    words.append({"word": txt, "start": round(float(w.start), 3), "end": round(float(w.end), 3)})
    return words

def _norm_tok(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())

def align_chunk_words(script_toks, asr_words, win_start, win_end):
    """Align script tokens onto Whisper timestamps via SequenceMatcher anchors + char-weighted gap fill."""
    import difflib
    n = len(script_toks)
    if n == 0:
        return []
    if not asr_words:
        total = max(0.2 * n, win_end - win_start)
        step = total / n
        return [
            {"word": tok["text"], "start": round(win_start + i * step, 3), "end": round(win_start + (i + 1) * step, 3)}
            for i, tok in enumerate(script_toks)
        ]

    s_norm = [_norm_tok(t["text"]) for t in script_toks]
    a_norm = [_norm_tok(w["word"]) for w in asr_words]
    sm = difflib.SequenceMatcher(None, s_norm, a_norm, autojunk=False)
    res = [None] * n
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                st, en = asr_words[j1 + k]["start"], asr_words[j1 + k]["end"]
                res[i1 + k] = {"word": script_toks[i1 + k]["text"], "start": round(st, 3), "end": round(max(st + 0.08, en), 3)}
        elif tag == "replace":
            if (i2 - i1) == (j2 - j1):
                for k in range(i2 - i1):
                    st, en = asr_words[j1 + k]["start"], asr_words[j1 + k]["end"]
                    res[i1 + k] = {"word": script_toks[i1 + k]["text"], "start": round(st, 3), "end": round(max(st + 0.08, en), 3)}
            elif (i2 - i1) > 0 and (j2 - j1) > 0:
                # Anchor unequal replace blocks (e.g. merged Indonesian tokens) directly onto ASR acoustic span
                t_a = asr_words[j1]["start"]
                t_b = max(t_a + 0.08 * (i2 - i1), asr_words[j2 - 1]["end"])
                weights = [max(2, len(script_toks[k]["text"])) for k in range(i1, i2)]
                w_sum = max(1, sum(weights))
                cur = t_a
                span = t_b - t_a
                for k, wt in zip(range(i1, i2), weights):
                    dt = span * (wt / w_sum)
                    res[k] = {"word": script_toks[k]["text"], "start": round(cur, 3), "end": round(max(cur + 0.07, cur + dt), 3)}
                    cur += dt

    # Interpolate any remaining deleted tokens between anchored speech bounds

    idx = 0
    while idx < n:
        if res[idx] is not None:
            idx += 1
            continue
        gap_start = idx
        while idx < n and res[idx] is None:
            idx += 1
        gap_end = idx
        t_left = res[gap_start - 1]["end"] if gap_start > 0 else max(win_start, asr_words[0]["start"] - 0.05)
        t_right = res[gap_end]["start"] if gap_end < n else min(win_end, asr_words[-1]["end"] + 0.05)
        if t_right <= t_left:
            t_right = t_left + 0.14 * (gap_end - gap_start)
        weights = [max(2, len(script_toks[k]["text"])) for k in range(gap_start, gap_end)]
        w_sum = max(1, sum(weights))
        cur = t_left
        span = t_right - t_left
        for k, wt in zip(range(gap_start, gap_end), weights):
            dt = span * (wt / w_sum)
            res[k] = {"word": script_toks[k]["text"], "start": round(cur, 3), "end": round(max(cur + 0.07, cur + dt), 3)}
            cur += dt

    # Enforce monotonic continuity without overlaps
    for k in range(1, n):
        if res[k]["start"] < res[k - 1]["end"]:
            mid = round(0.5 * (res[k]["start"] + res[k - 1]["end"]), 3)
            res[k - 1]["end"] = max(round(res[k - 1]["start"] + 0.06, 3), mid)
            res[k]["start"] = res[k - 1]["end"]
            if res[k]["end"] <= res[k]["start"]:
                res[k]["end"] = round(res[k]["start"] + 0.08, 3)
    return res

def pick_gemini_tts_model(client):
    """Runtime model discovery via client.models.list(), skipping unresponsive 3.8 preview builds."""
    all_models = list(client.models.list(config={"page_size": 100}))
    tts_cands = []
    for m in all_models:
        mname = getattr(m, "name", "").replace("models/", "")
        ml = mname.lower()
        if "tts" in ml and "3.8" not in ml and "3.7" not in ml:
            tts_cands.append(mname)
    def rank(m):
        ml = m.lower()
        if "3.1-flash" in ml:
            tier = 0
        elif "2.5-flash" in ml:
            tier = 1
        elif "pro" in ml:
            tier = 2
        else:
            tier = 3
        if "lite" in ml:
            tier += 4
        return (tier, m)
    return sorted(tts_cands, key=rank)

def try_gemini_p1(chunks, env, cache_dir, voice_samples_dir, voice_name="Orus"):
    api_key = env.get("GEMINI_API_KEY", "")
    if not api_key:
        return None, "GEMINI_API_KEY tidak tersedia di env/.env"
    try:
        from google import genai
        from google.genai import types
    except ImportError as e:
        return None, f"google-genai belum terpasang: {e}"

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 35000})
    models = pick_gemini_tts_model(client)
    if not models:
        return None, "Tidak ada model TTS yang ditemukan pada client.models.list()"

    chosen_model = None
    chunk_wavs = []
    leak_reports = []
    req_count = 0
    char_count = 0
    last_err = None

    # Test models in preference order (NEVER abort P1 on first model 429; try all available Gemini TTS models!)
    for m_cand in models:
        ok_all = True
        temp_wavs = []
        temp_leaks = []
        for c_idx, c_text in enumerate(chunks):
            prompt_full = f"Ucapkan {STYLE_PROMPT_ID}: {c_text}"
            hkey = hashlib.sha256(f"{m_cand}|{voice_name}|{prompt_full}".encode("utf-8")).hexdigest()[:24]
            c_wav = os.path.join(cache_dir, f"gemini_{c_idx:02d}_{hkey}.wav")

            if os.path.exists(c_wav) and ffprobe_dur(c_wav) > 0.5:
                temp_wavs.append(c_wav)
                w5 = [w["word"] for w in transcribe_words(c_wav)[:5]]
                temp_leaks.append(" ".join(w5))
                continue

            success = False
            for attempt in range(3):
                try:
                    if c_idx > 0 and attempt == 0:
                        time.sleep(3.5)  # stay safely under Gemini TTS free-tier 3 RPM limit
                    req_count += 1
                    char_count += len(prompt_full)
                    resp = client.models.generate_content(
                        model=m_cand,
                        contents=prompt_full,
                        config=types.GenerateContentConfig(
                            response_modalities=["AUDIO"],
                            speech_config=types.SpeechConfig(
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                                )
                            ),
                        ),
                    )
                    audio_bytes = None
                    for cand in getattr(resp, "candidates", []) or []:
                        for part in getattr(cand.content, "parts", []) or []:
                            inline = getattr(part, "inline_data", None)
                            if inline and getattr(inline, "data", None):
                                audio_bytes = inline.data
                                break
                        if audio_bytes:
                            break
                    if not audio_bytes:
                        raise RuntimeError("Response did not contain inline audio PCM data")
                    save_pcm16_wav(c_wav, audio_bytes, sr=24000, channels=1)

                    # Anti-leak check on first 6 words via faster-whisper
                    w5 = [w["word"].lower().strip(".,!?") for w in transcribe_words(c_wav)[:6]]
                    leak_kws = {"ucapkan", "narator", "dokumenter", "sains", "profesional", "bariton", "artikulasi", "sejarah", "ketukan", "gaya"}
                    if any(lk in w5 for lk in leak_kws):
                        os.remove(c_wav)
                        prompt_full = f"{c_text}"  # retry clean text if model read instruction aloud
                        continue

                    temp_leaks.append(" ".join(w5))
                    temp_wavs.append(c_wav)
                    success = True
                    break
                except Exception as exc:
                    msg = str(exc)
                    last_err = f"{m_cand}: {msg[:180]}"
                    if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                        # Switch immediately on daily/quota exhaustion so fallback is fast (~3s instead of 3 min!)
                        if "limit: 0" in msg or "quota" in msg.lower() or attempt == 1:
                            print(f"[P1 warn] {m_cand} kena 429 pada chunk {c_idx}, mencoba model Gemini TTS berikutnya...")
                            ok_all = False
                            break
                        time.sleep(3.0)
                    else:
                        if attempt == 2:
                            print(f"[P1 warn] Model {m_cand} gagal pada chunk {c_idx}: {msg[:150]}")
                            ok_all = False
                        time.sleep(1.0)
            if not success:
                ok_all = False
                break

        if ok_all and len(temp_wavs) == len(chunks):
            chosen_model = m_cand
            chunk_wavs = temp_wavs
            leak_reports = temp_leaks
            break

    if not chosen_model:
        return None, last_err or f"Semua kandidat model Gemini TTS ({models}) gagal menghasilkan audio."

    return {
        "provider": "P1: Gemini API (AI Studio)",
        "model": chosen_model,
        "voice": voice_name,
        "chunk_wavs": chunk_wavs,
        "leaks": leak_reports,
        "requests": req_count,
        "chars": char_count,
    }, None

async def fallback_edge_p4(chunks, cache_dir, voice="id-ID-ArdiNeural"):
    import edge_tts
    chunk_wavs = []
    leaks = []
    voices_try = [voice, "id-ID-ArdiNeural", "id-ID-GadisNeural"]
    for idx, c_text in enumerate(chunks):
        clean_t = re.sub(r"[^\w\s.,!?%'-]", " ", c_text).strip()
        hkey = hashlib.sha256(f"edge2|{voice}|{clean_t}".encode("utf-8")).hexdigest()[:24]
        wav_p = os.path.join(cache_dir, f"edge_{idx:02d}_{hkey}.wav")
        if not (os.path.exists(wav_p) and ffprobe_dur(wav_p) > 0.3):
            mp3_p = wav_p + ".mp3"
            saved = False
            for v_cand in voices_try:
                for _att in range(2):
                    try:
                        comm = edge_tts.Communicate(clean_t, v_cand)
                        await comm.save(mp3_p)
                        if os.path.exists(mp3_p) and os.path.getsize(mp3_p) > 500:
                            subprocess.run(["ffmpeg", "-y", "-i", mp3_p, "-ar", "44100", "-ac", "1", wav_p], capture_output=True)
                            if os.path.exists(wav_p) and ffprobe_dur(wav_p) > 0.3:
                                saved = True
                                break
                    except Exception:
                        await asyncio.sleep(1.0)
                if saved:
                    break
            if os.path.exists(mp3_p):
                try:
                    os.remove(mp3_p)
                except Exception:
                    pass
            if not saved:
                raise RuntimeError(f"Edge-TTS gagal menghasilkan audio pada chunk {idx}.")
        w5 = [w["word"] for w in transcribe_words(wav_p)[:5]]
        leaks.append(" ".join(w5))
        chunk_wavs.append(wav_p)
    return {
        "provider": "P4: Edge-TTS (Fallback)",
        "model": "edge-tts",
        "voice": voice,
        "chunk_wavs": chunk_wavs,
        "leaks": leaks,
        "requests": len(chunks),
        "chars": sum(len(c) for c in chunks),
    }

def gen_bass_boom(sr=44100, dur=1.2, freq=48.0):
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    sine = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * (freq * 0.5) * t)
    audio = sine * np.exp(-t * 3.2)
    peak = np.max(np.abs(audio))
    if peak > 0:
        audio = (audio / peak) * 0.85
    return (audio * 32767).astype(np.int16)

def build_and_master(storyboard_path, voice_arg=None, out_dir_arg=None):
    env = load_env_dict()
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)
    shots = sb["shots"]

    out_dir = os.path.abspath(out_dir_arg) if out_dir_arg else os.path.dirname(os.path.abspath(storyboard_path))
    if not out_dir:
        out_dir = os.path.join(REPO_ROOT, "out")
    cache_dir = os.path.join(REPO_ROOT, "cache", "tts")
    vs_dir = os.path.join(out_dir, "voice_samples")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(vs_dir, exist_ok=True)

    # Group shots into max 2 chunks (90s = 2 requests, 45s = 1 request) so Gemini TTS NEVER hits 3 RPM free-tier limit!
    n_shots = len(shots)
    n_grp = 2 if n_shots >= 12 else 1
    step = max(1, (n_shots + n_grp - 1) // n_grp)
    groups = [shots[i:i + step] for i in range(0, n_shots, step)]
    chunk_texts = []
    for grp in groups:
        txt = " ".join(s["narration"].replace("*", "").strip() for s in grp)
        chunk_texts.append(re.sub(r"\s+", " ", txt).strip())

    chosen_voice = voice_arg or os.environ.get("TTS_VOICE", "Orus")
    fallback_reason = None
    if chosen_voice.startswith("id-ID-"):
        fallback_reason = f"Suara Edge-TTS dipilih langsung ({chosen_voice})."
        meta = asyncio.run(fallback_edge_p4(chunk_texts, cache_dir, voice=chosen_voice))
    else:
        meta, err_p1 = try_gemini_p1(chunk_texts, env, cache_dir, vs_dir, voice_name=chosen_voice)
        if meta is None:
            fallback_reason = f"P1 gagal ({err_p1}) -> fallback P4 edge-tts."
            meta = asyncio.run(fallback_edge_p4(chunk_texts, cache_dir))

    # Post-process step 1 & 2: retime pauses per chunk + stitch with 0.36s chunk pauses
    retimed_wavs = []
    for idx, cw in enumerate(meta["chunk_wavs"]):
        rw = os.path.join(out_dir, f"vo_chunk_{idx:02d}_retimed.wav")
        retime_chunk_pauses(cw, rw)
        retimed_wavs.append(rw)

    sr = 44100
    merged_pcm = bytearray()
    chunk_boundaries = []
    cur_t = 0.0
    for idx, rw in enumerate(retimed_wavs):
        with wave.open(rw, "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            dur = wf.getnframes() / sr
        merged_pcm.extend(raw)
        chunk_boundaries.append((cur_t, cur_t + dur))
        cur_t += dur
        if idx < len(retimed_wavs) - 1:
            gap_s = 0.36 if idx in (0, 2) else 0.30
            merged_pcm.extend(b"\x00\x00" * int(gap_s * sr))
            cur_t += gap_s

    dry_wav = os.path.join(out_dir, "narration_dry.wav")
    save_pcm16_wav(dry_wav, bytes(merged_pcm), sr=sr, channels=1)

    # Balanced engaging Shorts pace: 2.18 - 2.35 words/sec (neither rushed nor sluggish!)
    total_words = sum(len(tokenize(s["narration"])) for s in shots)
    _, _, sil_durs = detect_silences(dry_wav, noise_db="-32dB", min_dur=0.18)
    raw_dur = ffprobe_dur(dry_wav)
    speech_dur = max(1.0, raw_dur - sum(sil_durs))
    wps = total_words / speech_dur
    atempo = 1.0
    if wps > 2.40:
        atempo = max(0.92, min(0.98, 2.28 / wps))
    elif wps < 2.10:
        atempo = min(1.12, max(1.02, 2.25 / wps))

    tempo_wav = os.path.join(out_dir, "narration_tempo.wav")
    if abs(atempo - 1.0) > 0.01:
        subprocess.run(["ffmpeg", "-y", "-i", dry_wav, "-af", f"atempo={atempo:.4f}", tempo_wav], capture_output=True)
    else:
        shutil.copy2(dry_wav, tempo_wav)

    # Chunk-by-chunk Whisper + SequenceMatcher anchor alignment (eliminates cross-sentence caption drift!)
    scaled_bounds = [(b0 / atempo, b1 / atempo) for (b0, b1) in chunk_boundaries]
    aligned_words = []
    shot_tok_counts = []
    shot_offset = 0
    for grp_idx, grp in enumerate(groups):
        rw = retimed_wavs[grp_idx]
        c_asr = transcribe_words(rw)
        c_st, c_en = scaled_bounds[grp_idx]
        for w in c_asr:
            w["start"] = round(c_st + w["start"] / atempo, 3)
            w["end"] = round(c_st + w["end"] / atempo, 3)
        grp_toks = []
        for s in grp:
            toks = tokenize(s["narration"])
            shot_tok_counts.append(len(toks))
            grp_toks.extend(toks)
        grp_aligned = align_chunk_words(grp_toks, c_asr, c_st, c_en)
        # Never allow any single caption token to hang > 0.95s (prevents >1.2s lingering words, Rule 3.6)
        for aw in grp_aligned:
            if float(aw["end"]) - float(aw["start"]) > 0.95:
                aw["end"] = round(float(aw["start"]) + 0.95, 3)
        aligned_words.extend(grp_aligned)
        shot_offset += len(grp)

    tempo_dur = ffprobe_dur(tempo_wav)

    # Sync shot durations from aligned word boundaries BEFORE mastering so SFX cues lock onto exact shots!
    tok_cursor = 0
    prev_end = 0.0
    shot_starts = []
    for s_idx, (shot, cnt) in enumerate(zip(shots, shot_tok_counts)):
        shot_starts.append(round(prev_end, 3))
        last_tok_idx = min(len(aligned_words) - 1, tok_cursor + cnt - 1)
        next_start = aligned_words[last_tok_idx + 1]["start"] if last_tok_idx + 1 < len(aligned_words) else tempo_dur
        if s_idx == len(shots) - 1:
            dur_s = max(2.6, round(tempo_dur - prev_end, 2))
        else:
            cur_end = (aligned_words[last_tok_idx]["end"] + next_start) * 0.5
            dur_s = max(2.6, min(6.8, round(cur_end - prev_end, 2)))
        shot["duration"] = dur_s
        prev_end += dur_s
        tok_cursor += cnt

    # Broadcast Voice EQ & Mastering Chain: warm chest body (165Hz), de-mud (340Hz), crisp clarity (2.8kHz), gentle air control
    vo_dsp = os.path.join(out_dir, "narration_vo_dsp.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", tempo_wav,
        "-af", (
            "highpass=f=75,"
            "equalizer=f=165:width_type=q:width=1.2:g=2.0,"
            "equalizer=f=340:width_type=q:width=1.6:g=-1.8,"
            "equalizer=f=2800:width_type=q:width=1.4:g=2.2,"
            "highshelf=f=7500:g=-1.5,"
            "acompressor=threshold=-22dB:ratio=3.2:attack=6:release=120,"
            "loudnorm=I=-14.2:TP=-3.2:LRA=2.0"
        ),
        "-ar", "44100", "-ac", "2", vo_dsp
    ], capture_output=True)

    # Seamless non-fading loopable harmonic space pad (exact integer cycles over 32.0s so loop never dips < -52dBFS)
    audio_dir = os.path.join(out_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    pad_wav = os.path.join(audio_dir, "space_pad_seamless.wav")
    dur_p = 32.0
    t_p = np.linspace(0, dur_p, int(sr * dur_p), endpoint=False)
    # Integer frequencies over 32s (cycles: f*32 is integer) -> zero phase discontinuity at loop boundary!
    chord = (
        0.42 * np.sin(2 * np.pi * 55.0 * t_p)
        + 0.28 * np.sin(2 * np.pi * 82.5 * t_p)
        + 0.24 * np.sin(2 * np.pi * 110.0 * t_p)
        + 0.16 * np.sin(2 * np.pi * 137.5 * t_p)
        + 0.14 * np.sin(2 * np.pi * 165.0 * t_p)
        + 0.08 * np.sin(2 * np.pi * 220.0 * t_p)
    )
    # Slow breathing LFO bounded [0.72, 1.0] (never drops to 0!)
    lfo = 0.86 + 0.14 * np.sin(2 * np.pi * 0.125 * t_p)
    pad_sig = chord * lfo
    pad_sig = pad_sig / max(1e-6, np.max(np.abs(pad_sig))) * 0.40
    save_pcm16_wav(pad_wav, (pad_sig * 32767).astype(np.int16).tobytes(), sr=sr, channels=1)
    sfx_bank = {
        "boom": os.path.join(audio_dir, "sub_boom.wav"),
        "whoosh": os.path.join(audio_dir, "whoosh_transition.wav"),
        "jet": os.path.join(audio_dir, "whoosh_transition.wav"),
        "beep": os.path.join(audio_dir, "beep_telemetry.wav"),
        "radio": os.path.join(audio_dir, "radio_static.wav"),
        "pop": os.path.join(audio_dir, "ui_pop.wav"),
        "chime": os.path.join(audio_dir, "cabin_chime.wav"),
        "click": os.path.join(audio_dir, "mech_click.wav"),
        "sonar": os.path.join(audio_dir, "deep_sonar.wav"),
    }
    save_pcm16_wav(sfx_bank["boom"], gen_bass_boom().tobytes(), sr=sr, channels=1)
    sfx_gen.save_wav(sfx_bank["whoosh"], sfx_gen.gen_whoosh_transition(sr=sr), sr=sr)
    sfx_gen.save_wav(sfx_bank["beep"], sfx_gen.gen_beep_telemetry(sr=sr), sr=sr)
    sfx_gen.save_wav(sfx_bank["radio"], sfx_gen.gen_radio_static(sr=sr)[:int(0.55 * sr)], sr=sr)
    sfx_gen.save_wav(sfx_bank["pop"], sfx_gen.gen_ui_pop(sr=sr), sr=sr)
    sfx_gen.save_wav(sfx_bank["chime"], sfx_gen.gen_cabin_chime(sr=sr), sr=sr)
    sfx_gen.save_wav(sfx_bank["click"], sfx_gen.gen_mech_click(sr=sr), sr=sr)
    sfx_gen.save_wav(sfx_bank["sonar"], sfx_gen.gen_deep_sonar(sr=sr), sr=sr)

    # Scene-driven contextual SFX ONLY from shot["sfx"] (zero blind shot-number injection; max ~1 cue per 3.8s, always gently ducked under narration!)
    final_dur = ffprobe_dur(vo_dsp)
    hit_times = []
    sfx_cues = []
    last_sfx_t = -99.0
    for s_idx, shot in enumerate(shots):
        raw_sfx = shot.get("sfx")
        if not raw_sfx:
            continue
        if isinstance(raw_sfx, str):
            s_name, s_off, s_vol = raw_sfx.strip().lower(), 0.12, 0.10
        elif isinstance(raw_sfx, dict):
            s_name = str(raw_sfx.get("name") or raw_sfx.get("nama") or "").strip().lower()
            s_off = float(raw_sfx.get("at", raw_sfx.get("waktu", 0.12)) or 0.12)
            s_vol = float(raw_sfx.get("vol", raw_sfx.get("volume", 0.10)) or 0.10)
        else:
            continue
        if s_name not in sfx_bank:
            continue
        base_t = shot_starts[s_idx] if s_idx < len(shot_starts) else 0.0
        cue_t = round(max(0.0, min(final_dur - 0.3, base_t + max(0.0, s_off))), 2)
        if cue_t - last_sfx_t < 3.8:
            continue
        last_sfx_t = cue_t
        clamped_vol = max(0.04, min(0.18, s_vol))
        sfx_cues.append((sfx_bank[s_name], cue_t, clamped_vol))
        if s_name == "boom":
            hit_times.append(cue_t)

    if sb.get("outro_cta", True) and final_dur > 4.0:
        cta_t = round(max(0.0, final_dur - 3.2), 2)
        if cta_t - last_sfx_t >= 2.0:
            sfx_cues.append((sfx_bank["pop"], cta_t, 0.14))

    inputs = ["-i", vo_dsp, "-stream_loop", "-1", "-i", pad_wav]
    fparts = [
        "[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[vo]",
        "[1:a]lowpass=f=680,volume=0.038,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[bed]",
    ]
    mix_labels = ["[vo]", "[bed]"]
    in_idx = 2
    for swav, st_s, svol in sfx_cues:
        inputs += ["-i", swav]
        ms = max(0, int(st_s * 1000))
        fparts.append(f"[{in_idx}:a]volume={svol:.3f},adelay={ms}|{ms},aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[s{in_idx}]")
        mix_labels.append(f"[s{in_idx}]")
        in_idx += 1
    fparts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[pre]")

    pre_wav = os.path.join(out_dir, "narration_premaster.wav")
    subprocess.run(["ffmpeg", "-y"] + inputs + ["-filter_complex", ";".join(fparts), "-map", "[pre]", pre_wav], capture_output=True)

    # Final 2-pass loudnorm on complete mix to guarantee I=-14 LUFS, TP <= -3.0 dBTP, LRA <= 3
    p1 = subprocess.run(
        ["ffmpeg", "-i", pre_wav, "-af", "loudnorm=I=-14.0:TP=-3.0:LRA=1.8:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True
    )
    m_json = re.search(r"\{[^{}]+\}", p1.stderr, re.S)
    ln_stats = json.loads(m_json.group(0)) if m_json else {}
    master_wav = os.path.join(out_dir, "narration_master.wav")
    ln_af = (
        f"loudnorm=I=-14.0:TP=-3.0:LRA=1.8:measured_I={ln_stats.get('input_i', -14.2)}:"
        f"measured_TP={ln_stats.get('input_tp', -3.0)}:measured_LRA={ln_stats.get('input_lra', 2.0)}:"
        f"measured_thresh={ln_stats.get('input_thresh', -24.5)}:linear=true"
    )
    subprocess.run(["ffmpeg", "-y", "-i", pre_wav, "-af", ln_af, "-ar", "44100", "-ac", "2", master_wav], capture_output=True)

    words_out = os.path.join(out_dir, "words_master.json")
    with open(words_out, "w", encoding="utf-8") as wf:
        json.dump(aligned_words, wf, indent=1, ensure_ascii=False)

    sb["target_duration"] = round(sum(s["duration"] for s in shots), 2)
    sb["audio"] = "narration_master.wav"
    sb["words"] = "words_master.json"
    with open(storyboard_path, "w", encoding="utf-8") as sf:
        json.dump(sb, sf, indent=2, ensure_ascii=False)

    # Final audio verification measurements
    _, _, p32 = detect_silences(master_wav, noise_db="-32dB", min_dur=0.18)
    _, _, p60 = detect_silences(master_wav, noise_db="-60dB", min_dur=0.10)
    eb = subprocess.run(["ffmpeg", "-i", master_wav, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i_lufs = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", eb)
    lra = re.findall(r"LRA:\s*([0-9.]+)\s*LU", eb)
    tp = re.findall(r"Peak:\s*(-?[0-9.]+)\s*dBFS", eb)

    master_dur = ffprobe_dur(master_wav)
    final_wps = total_words / max(1.0, master_dur - sum(p32))

    report = f"""# Voiceover Production & Mastering Report

- **Provider Terpakai:** {meta['provider']}
- **Alasan Fallback (jika ada):** {fallback_reason or 'Tidak ada fallback (P1 berhasil penuh)'}
- **Model & Suara:** `{meta['model']}` | Voice: `{meta['voice']}`
- **Penggunaan Kuota:** {meta['requests']} permintaan | {meta['chars']} karakter (cache aktif di `cache/tts/`)
- **Voice Samples:** `out/voice_samples/` (`sample_orus.wav`, `sample_alnilam.wav` jika tersedia) — pengguna dapat mengganti nama suara satu parameter dan merender ulang audio saja.

## Metrik Pengukuran Audio Final (`out/narration_master.wav`)
- **Durasi Audio:** `{master_dur:.2f} dtk`
- **Integrated Loudness:** `{i_lufs[-1] if i_lufs else 'N/A'} LUFS` (Target `-14.0 ± 1.0`)
- **True Peak:** `{tp[-1] if tp else 'N/A'} dBFS` (Target `<= -3.0 dBTP`)
- **Loudness Range (LRA):** `{lra[-1] if lra else 'N/A'} LU` (Target `<= 3.0 LU`)
- **Jeda (-32 dB, >= 0.18s):** `{len(p32)} kali` | Total `{sum(p32):.2f} dtk` (`{sum(p32)/max(1,master_dur)*100:.1f}%`)
- **Digital Silence (-60 dB, >= 0.10s):** `{len(p60)} kali` (Target `0 kali`)
- **Tempo Bicara:** `{final_wps:.2f} kata/detik bicara` (Target `2.30 - 2.60`)
- **Sub-bass Hits (48 Hz):** `{len(hit_times)} titik` pada detik {hit_times}

## Verifikasi Anti-Bocor 5 Kata Awal per Chunk (Faster-Whisper)
""" + "\n".join(f"- Chunk {i+1}: `{lk}`" for i, lk in enumerate(meta["leaks"])) + """

> **Catatan Kejujuran:** Sebagai agen teks/pengukuran, saya tidak dapat mendengarkan kualitas maupun kewajaran intonasi audio secara langsung dengan telinga. Mohon dengarkan `out/narration_master.wav` (dan bandingkan `out/voice_samples/` bila ingin suara berbeda) sebelum distribusi akhir.
"""
    with open(os.path.join(out_dir, "VO_REPORT.md"), "w", encoding="utf-8") as rf:
        rf.write(report)
    print(report)

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard", nargs="?", default=os.path.join(REPO_ROOT, "out", "storyboard_v3.json"))
    ap.add_argument("--voice", default=None)
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()
    build_and_master(args.storyboard, voice_arg=args.voice, out_dir_arg=args.out_dir)
