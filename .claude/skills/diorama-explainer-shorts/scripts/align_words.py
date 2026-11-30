#!/usr/bin/env python3
"""Any narration audio (human recording, other TTS) -> words.json with word timestamps.

  pip install faster-whisper          (first run downloads the model; CPU is fine)
  python align_words.py narration.mp3 --lang id --out words.json

Captions always show the text from the storyboard; this file only supplies TIMING. If the
ASR word count differs from the storyboard token count, make_video.py maps them
proportionally and prints a warning. Fix the narration or transcript if drift is visible.

NOTE: not exercised in the sandbox where the skill was written (needs model download).
"""
import argparse
import json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--lang", default="id")
    ap.add_argument("--model", default="small", help="tiny|base|small|medium (bigger = more accurate, slower)")
    ap.add_argument("--out", default="words.json")
    a = ap.parse_args()
    from faster_whisper import WhisperModel
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, _info = model.transcribe(a.audio, language=a.lang, word_timestamps=True)
    words = [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
             for s in segs for w in (s.words or []) if w.word.strip()]
    json.dump(words, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(words)} words -> {a.out}")


if __name__ == "__main__":
    main()
