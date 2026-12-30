#!/usr/bin/env python3
"""Procedural SFX and Ambient Pad Generator using pure numpy and wave.

Generates:
  out/audio/rocket_rumble.wav
  out/audio/radio_static.wav
  out/audio/beep_telemetry.wav
  out/audio/whoosh_transition.wav
  out/audio/countdown_tick.wav
  out/audio/space_pad.wav
"""
import os
import wave
import numpy as np


def save_wav(path, data, sr=44100):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    # Normalize and clip
    peak = np.max(np.abs(data))
    if peak > 0:
        data = data / peak * 0.90
    pcm = (data * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"Generated: {path} ({len(data)/sr:.2f}s)")


def gen_rocket_rumble(sr=44100):
    dur = 5.0
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # White noise
    wn = np.random.uniform(-1, 1, n)
    # Low-pass filter (brown noise approximation)
    brown = np.zeros(n)
    val = 0.0
    for i in range(n):
        val = 0.965 * val + 0.035 * wn[i]
        brown[i] = val
    # Add deep sub-bass drone
    sub = 0.4 * np.sin(2 * np.pi * 42 * t) + 0.25 * np.sin(2 * np.pi * 84 * t)
    audio = brown + sub
    # Envelope: 1s rise, 2.5s hold, 1.5s decay
    env = np.ones(n)
    rise_n = int(sr * 1.0)
    decay_n = int(sr * 1.5)
    env[:rise_n] = np.sin(np.linspace(0, np.pi / 2, rise_n)) ** 2
    env[-decay_n:] = np.cos(np.linspace(0, np.pi / 2, decay_n)) ** 2
    return audio * env


def gen_radio_static(sr=44100):
    dur = 1.8
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Filtered noise
    wn = np.random.uniform(-1, 1, n)
    # Bandpass emulation via diff of low passes
    lp1 = np.zeros(n)
    lp2 = np.zeros(n)
    v1, v2 = 0.0, 0.0
    for i in range(n):
        v1 = 0.85 * v1 + 0.15 * wn[i]
        v2 = 0.98 * v2 + 0.02 * wn[i]
        lp1[i], lp2[i] = v1, v2
    bp = lp1 - lp2
    # Quirk: carrier whistle / morse tone
    tone = 0.15 * np.sin(2 * np.pi * 1850 * t)
    # Mic click at start and end
    click_s = int(0.015 * sr)
    click = np.sin(np.linspace(0, np.pi, click_s)) * 0.8
    audio = bp + tone
    audio[:click_s] += click
    audio[-click_s:] += click
    return audio


def gen_beep_telemetry(sr=44100):
    dur = 0.12
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # 1050 Hz sine with soft envelope
    sine = np.sin(2 * np.pi * 1050 * t)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return sine * env


def gen_whoosh_transition(sr=44100):
    dur = 1.2
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    wn = np.random.uniform(-1, 1, n)
    # Swept filter
    audio = np.zeros(n)
    val = 0.0
    for i in range(n):
        # Swept cutoff
        freq_fac = np.sin(np.pi * (i / n))
        alpha = 0.02 + 0.30 * freq_fac
        val = (1 - alpha) * val + alpha * wn[i]
        audio[i] = val
    env = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return audio * env


def gen_countdown_tick(sr=44100):
    dur = 0.08
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # High frequency woodblock / relay click
    click = np.sin(2 * np.pi * 1600 * t) * np.exp(-t * 80)
    return click


def gen_ui_pop(sr=44100):
    """Crisp two-note tactile pop-chime for outro Like & Subscribe CTA."""
    dur = 0.22
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    note1 = np.sin(2 * np.pi * 660 * t) * np.exp(-t * 28)
    t2 = np.maximum(0.0, t - 0.065)
    note2 = np.where(t >= 0.065, np.sin(2 * np.pi * 990 * t2) * np.exp(-t2 * 22), 0.0)
    return 0.65 * note1 + 0.85 * note2


def gen_cabin_chime(sr=44100):
    """Authentic warm two-tone aircraft cabin seatbelt / attendant chime (G5 -> D#5)."""
    dur = 0.85
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    hi = (np.sin(2 * np.pi * 783.99 * t) + 0.25 * np.sin(2 * np.pi * 1567.98 * t)) * np.exp(-t * 5.5)
    t2 = np.maximum(0.0, t - 0.26)
    lo = np.where(
        t >= 0.26,
        (np.sin(2 * np.pi * 622.25 * t2) + 0.25 * np.sin(2 * np.pi * 1244.5 * t2)) * np.exp(-t2 * 4.5),
        0.0,
    )
    return 0.7 * hi + 0.8 * lo


def gen_mech_click(sr=44100):
    """Crisp mechanical latch / tray-table / switch lock click."""
    dur = 0.11
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    snap1 = np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 110)
    t2 = np.maximum(0.0, t - 0.028)
    snap2 = np.where(t >= 0.028, np.sin(2 * np.pi * 1450 * t2) * np.exp(-t2 * 95), 0.0)
    return 0.8 * snap1 + 0.9 * snap2


def gen_deep_sonar(sr=44100):
    """Submarine / deep-space radar sonar ping with soft echo tail."""
    dur = 1.1
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    ping = np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 7.5)
    t_echo = np.maximum(0.0, t - 0.38)
    echo = np.where(t >= 0.38, 0.32 * np.sin(2 * np.pi * 1315 * t_echo) * np.exp(-t_echo * 6.0), 0.0)
    return ping + echo


def gen_space_pad(sr=44100):
    # Ethereal, low-frequency atmospheric ambient drone (30 seconds, loopable)
    dur = 32.0
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Chords: A1 (55Hz), E2 (82.4Hz), A2 (110Hz), C#3 (138.6Hz), E3 (164.8Hz), A3 (220Hz)
    freqs = [55.0, 82.4, 110.0, 138.6, 164.8, 220.0, 329.6]
    audio = np.zeros(n)
    for i, f in enumerate(freqs):
        # Detuned oscillators for lush chorus
        lfo = 1.0 + 0.08 * np.sin(2 * np.pi * (0.05 + 0.02 * i) * t)
        sine1 = np.sin(2 * np.pi * f * t)
        sine2 = np.sin(2 * np.pi * (f * 1.003) * t)
        weight = 1.0 / (1.0 + 0.4 * i)
        audio += (sine1 + sine2) * weight * lfo
    # Soft fade in / fade out at edges
    edge_n = int(sr * 2.0)
    env = np.ones(n)
    env[:edge_n] = np.sin(np.linspace(0, np.pi / 2, edge_n)) ** 2
    env[-edge_n:] = np.cos(np.linspace(0, np.pi / 2, edge_n)) ** 2
    return audio * env


def main():
    out_dir = r"c:\Code\remo\out\audio"
    os.makedirs(out_dir, exist_ok=True)
    save_wav(os.path.join(out_dir, "rocket_rumble.wav"), gen_rocket_rumble())
    save_wav(os.path.join(out_dir, "radio_static.wav"), gen_radio_static())
    save_wav(os.path.join(out_dir, "beep_telemetry.wav"), gen_beep_telemetry())
    save_wav(os.path.join(out_dir, "whoosh_transition.wav"), gen_whoosh_transition())
    save_wav(os.path.join(out_dir, "countdown_tick.wav"), gen_countdown_tick())
    save_wav(os.path.join(out_dir, "space_pad.wav"), gen_space_pad())
    print("All procedural audio assets generated successfully!")


if __name__ == "__main__":
    main()
