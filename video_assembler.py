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


def render_shot(source: Path, target: Path, duration: float) -> None:
    """
    Render a normalized 1080p30 shot without drawtext.

    The previous implementation burned long narration strings into each shot
    using FFmpeg's drawtext filter. That was fragile because narration text can
    contain characters that alter filter parsing. Captions are now rendered
    once at final-video level from the generated SRT instead.
    """
    vf = (
        "scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,setsar=1,fps=30,format=yuv420p,"
        "fade=t=in:st=0:d=0.18,"
        f"fade=t=out:st={max(0.1, duration - 0.18):.3f}:d=0.18"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source),
        "-t", f"{duration:.3f}",
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-pix_fmt", "yuv420p",
        str(target),
    ]
    run(cmd)


def build_final_render(concat_list: Path, timeline: float, has_music: bool, burn_captions: bool) -> None:
    if has_music:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,"
            "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[voice];"
            "[2:a]volume=0.055,afade=t=in:st=0:d=1.5,afade=t=out:st="
            f"{max(0.1, timeline-2.0):.3f}:d=2[bg];"
            "[voice][bg]amix=inputs=2:duration=first:dropout_transition=2,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        inputs = [
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE),
            "-stream_loop", "-1", "-i", str(MUSIC_FILE),
        ]
    else:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        inputs = [
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE),
        ]

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", audio_filter,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest",
    ]

    # Apply captions once to the complete timeline. This avoids all of the
    # drawtext escaping problems seen when narration was embedded per shot.
    if burn_captions:
        caption_path = SRT_FILE.as_posix().replace(":", "\\:")
        cmd.extend([
            "-vf",
            f"subtitles='{caption_path}':force_style='FontName=DejaVu Sans,FontSize=20,PrimaryColour=&H00FFFFFF&,OutlineColour=&H00101010&,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=70'",
        ])

    cmd.append(str(FINAL_VIDEO))
    run(cmd)


def assemble_video() -> int:
    print("=" * 72)
    print("PRO VIDEO ASSEMBLER V5")
    print("1080p30 • robust shot rendering • SRT captions • audio mastering")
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

        try:
            render_shot(source, target, duration)
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"[!] Normal render failed for shot {number}: {exc}")
            print(f"[!] Retrying shot {number} with minimal normalization.")
            retry_vf = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps=30,format=yuv420p"
            retry_cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source),
                "-t", f"{duration:.3f}",
                "-vf", retry_vf,
                "-an",
                "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "21", "-pix_fmt", "yuv420p",
                str(target),
            ]
            try:
                run(retry_cmd)
            except (subprocess.CalledProcessError, OSError) as retry_exc:
                print(f"[!] Failed shot {number} after retry: {retry_exc}")
                continue

        valid_clips.append(target)
        caption_rows.append((timeline, timeline + duration, caption))
        timeline += duration

    if not valid_clips:
        print("ERROR: No valid visual clips were produced.")
        return 1

    concat_list = TEMP_DIR / "concat_list.txt"
    concat_list.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in valid_clips),
        encoding="utf-8",
    )

    with SRT_FILE.open("w", encoding="utf-8") as f:
        for idx, (start, end, caption) in enumerate(caption_rows, 1):
            f.write(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{caption}\n\n")

    has_music = MUSIC_FILE.exists()

    try:
        print("[*] Rendering complete timeline with embedded captions...")
        build_final_render(concat_list, timeline, has_music, burn_captions=True)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"[!] Captioned final render failed: {exc}")
        print("[*] Retrying final render without burned captions; SRT remains available.")
        try:
            build_final_render(concat_list, timeline, has_music, burn_captions=False)
        except (subprocess.CalledProcessError, OSError) as final_exc:
            print(f"ERROR: Final render failed: {final_exc}")
            return 1

    print(f"SUCCESS: {FINAL_VIDEO}")
    print(f"CAPTIONS: {SRT_FILE}")
    print(f"Rendered shots: {len(valid_clips)}/{len(shots)}")
    if len(valid_clips) != len(shots):
        print("[!] WARNING: Some shots were unavailable or could not be rendered.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(assemble_video())
