from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN_FILE = ROOT / "visuals" / "enriched_shot_plan.json"
VISUALS_DIR = ROOT / "visuals" / "production"
VOICE_FILE = ROOT / "voice" / "voiceover.mp3"
MUSIC_FILE = ROOT / "music" / "background.mp3"
OUTPUT_DIR = ROOT / "output"
TEMP_DIR = OUTPUT_DIR / "temp_clips"
FINAL_VIDEO = OUTPUT_DIR / "final_youtube_video.mp4"
SRT_FILE = OUTPUT_DIR / "captions.srt"


def clean_caption(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value.replace("\n", " ")[:180]


def srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def assemble_video() -> int:
    print("=" * 72)
    print("PRO VIDEO ASSEMBLER V4")
    print("1080p30 • captions • fades • audio mastering • music ducking")
    print("=" * 72)

    if not PLAN_FILE.exists() or not VOICE_FILE.exists():
        print("ERROR: Missing shot plan or voiceover.")
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    shots = manifest.get("shots", [])
    if not shots:
        print("ERROR: No shots found.")
        return 1

    valid_clips: list[Path] = []
    caption_rows: list[tuple[float, float, str]] = []
    timeline = 0.0

    for shot in shots:
        number = int(shot.get("shot_number", 0))
        duration = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        source = VISUALS_DIR / f"shot_{number:03d}.mp4"
        if not source.exists():
            print(f"[!] Missing shot {number}; skipping.")
            continue

        target = TEMP_DIR / f"shot_{number:03d}.mp4"
        caption = clean_caption(shot.get("narration", ""))

        # Normalize every visual to a broadcast-safe 1080p30 format and add
        # subtle entrance/exit fades. Captions are burned into the individual
        # shot so the final concat remains simple and reliable.
        escaped = (
            caption.replace("\\", "\\\\")
            .replace(":", "\\:")
            .replace("'", "\\'")
            .replace("%", "\\%")
            .replace(",", "\\,")
            .replace("[", "\\[")
            .replace("]", "\\]")
        )
        vf = (
            "scale=1920:1080:force_original_aspect_ratio=increase,"
            "crop=1920:1080,setsar=1,fps=30,"
            "format=yuv420p,"
            "fade=t=in:st=0:d=0.18,"
            f"fade=t=out:st={max(0.1, duration - 0.18):.3f}:d=0.18,"
            "drawtext="
            f"text='{escaped}':fontcolor=white:fontsize=42:"
            "fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
            "x=(w-text_w)/2:y=h-190:"
            "box=1:boxcolor=black@0.62:boxborderw=24:"
            "enable='between(t,0.15,999)'"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source), "-t", f"{duration:.3f}",
            "-vf", vf,
            "-an", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "21", "-pix_fmt", "yuv420p", str(target),
        ]
        try:
            run(cmd)
            valid_clips.append(target)
            caption_rows.append((timeline, timeline + duration, caption))
            timeline += duration
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"[!] Failed shot {number}: {exc}")

    if not valid_clips:
        print("ERROR: No valid visual clips were produced.")
        return 1

    concat_list = TEMP_DIR / "concat_list.txt"
    concat_list.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in valid_clips),
        encoding="utf-8",
    )

    # Keep a clean SRT beside the final render for future editing/re-captioning.
    with SRT_FILE.open("w", encoding="utf-8") as f:
        for idx, (start, end, caption) in enumerate(caption_rows, 1):
            f.write(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{caption}\n\n")

    has_music = MUSIC_FILE.exists()
    if has_music:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,loudnorm=I=-16:TP=-1.5:LRA=11,"
            "aresample=48000[voice];"
            "[2:a]volume=0.055,afade=t=in:st=0:d=1.5,afade=t=out:st="
            f"{max(0.1, timeline-2.0):.3f}:d=2[bg];"
            "[voice][bg]amix=inputs=2:duration=first:dropout_transition=2,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE), "-stream_loop", "-1", "-i", str(MUSIC_FILE),
            "-filter_complex", audio_filter,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-shortest", str(FINAL_VIDEO),
        ]
    else:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE), "-filter_complex", audio_filter,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-shortest", str(FINAL_VIDEO),
        ]

    try:
        run(cmd)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"ERROR: Final render failed: {exc}")
        return 1

    print(f"SUCCESS: {FINAL_VIDEO}")
    print(f"CAPTIONS: {SRT_FILE}")
    print(f"Rendered shots: {len(valid_clips)}/{len(shots)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(assemble_video())
