#!/usr/bin/env python3
"""Narration -> audio file + words.json (word-level timestamps for karaoke captions).

Providers
  edge        free Microsoft neural voices, needs internet.   pip install edge-tts
              default voice id-ID-ArdiNeural (male) / id-ID-GadisNeural (female)
              gives EXACT word timings, so captions line up perfectly.
  elevenlabs  needs ELEVENLABS_API_KEY and --voice <voice_id>. pip install requests
              uses the /with-timestamps endpoint (character timings grouped into words).

Input is either --text-file, or --storyboard (all scene narrations joined in order).
The *emphasis* markers used in storyboards are stripped before synthesis.

NOTE: these code paths call external services and were NOT exercised in the sandbox where the
skill was written (no access to those hosts). If one fails, fall back to a human recording
(or any audio file) + align_words.py, then pass --audio/--words to make_video.py.
"""
import argparse
import asyncio
import base64
import json
import os
import sys


def narration_from_storyboard(path):
    sb = json.load(open(path, encoding="utf-8"))
    return " ".join(sc.get("narration", "") for sc in sb["scenes"]).replace("*", "")


async def run_edge(text, voice, out, rate):
    import edge_tts
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:                      # older edge-tts versions only emit word boundaries
        comm = edge_tts.Communicate(text, voice, rate=rate)
    words = []
    with open(out, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s, d = ch["offset"] / 1e7, ch["duration"] / 1e7
                words.append({"word": ch["text"], "start": round(s, 3), "end": round(s + d, 3)})
    return words


def run_elevenlabs(text, voice_id, out, model):
    import requests
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise SystemExit("set ELEVENLABS_API_KEY")
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
                      headers={"xi-api-key": key}, json={"text": text, "model_id": model}, timeout=300)
    r.raise_for_status()
    j = r.json()
    open(out, "wb").write(base64.b64decode(j["audio_base64"]))
    al = j.get("alignment") or j.get("normalized_alignment")
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, s0, e0 = [], "", None, None
    for c, a, b in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"word": cur, "start": round(s0, 3), "end": round(e0, 3)})
            cur, s0 = "", None
        else:
            if s0 is None:
                s0 = a
            cur, e0 = cur + c, b
    if cur:
        words.append({"word": cur, "start": round(s0, 3), "end": round(e0, 3)})
    return words


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text-file")
    src.add_argument("--storyboard")
    ap.add_argument("--provider", choices=["edge", "elevenlabs"], default="edge")
    ap.add_argument("--voice", default="id-ID-ArdiNeural")
    ap.add_argument("--rate", default="+0%", help="edge only, e.g. +10%%")
    ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--out", default="narration.mp3")
    ap.add_argument("--words-out", default="words.json")
    a = ap.parse_args()

    text = narration_from_storyboard(a.storyboard) if a.storyboard else open(a.text_file, encoding="utf-8").read().replace("*", "")
    if a.provider == "edge":
        words = asyncio.run(run_edge(text, a.voice, a.out, a.rate))
    else:
        words = run_elevenlabs(text, a.voice, a.out, a.model)
    if not words:
        sys.exit("provider returned no word timings - run align_words.py on the audio instead")
    json.dump(words, open(a.words_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"audio -> {a.out}, {len(words)} words -> {a.words_out}")


if __name__ == "__main__":
    main()
