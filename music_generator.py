from __future__ import annotations

import json
import math
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "visuals" / "shot_plan.json"
MUSIC_DIR = ROOT / "music"
WAV_FILE = MUSIC_DIR / "background_documentary.wav"
MP3_FILE = MUSIC_DIR / "background.mp3"
SR = 48000
CHANNELS = 2


def timeline_seconds() -> float:
    if not PLAN.exists():
        return 210.0
    try:
        data = json.loads(PLAN.read_text(encoding="utf-8"))
        shots = data.get("shots", [])
        return max(30.0, sum(float(s.get("estimated_duration", 4.0)) for s in shots))
    except Exception:
        return 210.0


def midi_hz(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def fade_envelope(t: float, duration: float, attack: float = 2.5, release: float = 3.5) -> float:
    a = min(1.0, t / max(0.001, attack))
    r = min(1.0, (duration - t) / max(0.001, release))
    return max(0.0, min(a, r))


def synth_music(duration: float) -> None:
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    total = int(duration * SR)

    # Original, royalty-safe documentary bed: warm pad, low pulse, soft bass
    # and subtle high-frequency movement. Kept deliberately sparse for VO.
    progression = [
        [60, 64, 67, 71],  # Cmaj7
        [57, 60, 64, 67],  # Am7
        [53, 57, 60, 64],  # Fmaj7
        [55, 59, 62, 67],  # G7/sus
        [62, 65, 69, 72],  # Dm7
        [55, 59, 64, 67],  # G
        [60, 64, 67, 71],  # Cmaj7
        [57, 60, 64, 69],  # Am7/9
    ]
    bar = 8.0

    with wave.open(str(WAV_FILE), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SR)

        for base in range(0, total, SR):
            frames = bytearray()
            end = min(total, base + SR)
            for i in range(base, end):
                t = i / SR
                chord = progression[int(t // bar) % len(progression)]
                local = t % bar

                pad = 0.0
                for j, note in enumerate(chord):
                    hz = midi_hz(note)
                    pad += math.sin(2.0 * math.pi * hz * t + j * 0.15) * (0.016 - j * 0.002)

                pulse_phase = t % 0.5
                pulse_env = math.exp(-pulse_phase * 9.0)
                pulse = math.sin(2.0 * math.pi * midi_hz(chord[0] + 12) * t) * 0.007 * pulse_env

                bass_phase = local % 2.0
                bass_env = math.exp(-bass_phase * 2.2)
                bass = math.sin(2.0 * math.pi * midi_hz(chord[0] - 24) * t) * 0.018 * bass_env

                sparkle = (
                    math.sin(2.0 * math.pi * 1760.0 * t) * 0.0010
                    + math.sin(2.0 * math.pi * 2349.0 * t) * 0.0007
                )

                v = (pad + pulse + bass + sparkle) * fade_envelope(t, duration)
                pan = 0.5 + 0.12 * math.sin(2.0 * math.pi * t / 31.0)
                left = v * (1.0 - 0.18 * pan)
                right = v * (0.82 + 0.18 * pan)

                frames.extend(max(-32767, min(32767, int(left * 32767))).to_bytes(2, "little", signed=True))
                frames.extend(max(-32767, min(32767, int(right * 32767))).to_bytes(2, "little", signed=True))
            wf.writeframes(frames)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(WAV_FILE),
        "-codec:a", "libmp3lame", "-b:a", "96k",
        str(MP3_FILE),
    ], check=True)
    WAV_FILE.unlink(missing_ok=True)
    print(f"Background music generated: {MP3_FILE}")


if __name__ == "__main__":
    synth_music(timeline_seconds())
