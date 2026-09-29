from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "visuals" / "shot_plan.json"
SFX_DIR = ROOT / "sfx"
WAV_FILE = SFX_DIR / "sfx_track.wav"
MP3_FILE = SFX_DIR / "sfx_track.mp3"
SR = 48000


def load_timeline() -> tuple[float, list[dict]]:
    data = json.loads(PLAN.read_text(encoding="utf-8"))
    shots = data.get("shots", [])
    timeline = 0.0
    rows = []
    for shot in shots:
        d = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        rows.append((timeline, d, shot))
        timeline += d
    return timeline, rows


def add_sample(buf: list[float], start: int, values: list[float]) -> None:
    end = min(len(buf), start + len(values))
    for i in range(start, end):
        buf[i] += values[i - start]


def make_whoosh(duration: float = 0.32) -> list[float]:
    n = int(duration * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = math.sin(math.pi * min(1.0, t / duration)) ** 1.6
        sweep = 280.0 + 1800.0 * (t / duration) ** 2
        v = math.sin(2 * math.pi * sweep * t) * env
        v += math.sin(2 * math.pi * (sweep * 0.53) * t) * env * 0.28
        out.append(v * 0.10)
    return out


def make_ping(duration: float = 0.22) -> list[float]:
    n = int(duration * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-18.0 * t)
        v = math.sin(2 * math.pi * 1046.5 * t) * env
        v += math.sin(2 * math.pi * 1568.0 * t) * env * 0.35
        out.append(v * 0.11)
    return out


def important_text(shot: dict) -> bool:
    text = f"{shot.get('narration', '')} {shot.get('visual_idea', '')}".lower()
    return any(ch.isdigit() for ch in text) or any(
        term in text for term in (
            "funding", "valuation", "billion", "million", "launches",
            "acquired", "announces", "breakthrough", "first", "new",
            "openai", "sierra", "robotics", "agent"
        )
    )


def main() -> int:
    if not PLAN.exists():
        print("ERROR: shot plan missing")
        return 1
    duration, rows = load_timeline()
    total = int(duration * SR)
    track = [0.0] * total

    whoosh = make_whoosh()
    ping = make_ping()

    # Very restrained documentary SFX: scene-change whooshes plus occasional
    # information-callout pings.
    for idx, (start, shot_duration, shot) in enumerate(rows):
        if idx > 0:
            add_sample(track, int(start * SR), whoosh)
        if important_text(shot):
            ping_at = start + min(1.1, shot_duration * 0.35)
            add_sample(track, int(ping_at * SR), ping)

    SFX_DIR.mkdir(parents=True, exist_ok=True)
    with wave.open(str(WAV_FILE), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        chunk = bytearray()
        for i, v in enumerate(track):
            # Master the generated effects below voice level.
            v = max(-0.35, min(0.35, v))
            chunk.extend(struct.pack("<h", int(v * 32767)))
            if len(chunk) >= 65536:
                wf.writeframes(chunk)
                chunk.clear()
        if chunk:
            wf.writeframes(chunk)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(WAV_FILE),
        "-codec:a", "libmp3lame", "-b:a", "64k",
        str(MP3_FILE),
    ], check=True)
    WAV_FILE.unlink(missing_ok=True)
    print(f"SFX track generated: {MP3_FILE} ({len(rows)} shots)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
