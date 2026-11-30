#!/usr/bin/env python3
"""Diorama Explainer Shorts - Studio CLI Entrypoint.

Usage:
  python make_video.py out/storyboard.json --preview out/preview.png
  python make_video.py out/storyboard.json -o out/draft.mp4 --size 540x960 --ss 1
  python make_video.py out/storyboard.json -o out/final.mp4 --size 1080x1920 --ss 2
"""
import glob
import os
import shutil
import sys

def ensure_ffmpeg_in_path():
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

ensure_ffmpeg_in_path()

ENGINE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".agents", "skills", "diorama-explainer-shorts", "scripts")
sys.path.insert(0, ENGINE_DIR)

if __name__ == "__main__":
    import make_video
    make_video.main()
