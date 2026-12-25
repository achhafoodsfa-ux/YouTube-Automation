"""Short-form 9:16 vertical video assembler helpers and FFmpeg builder.

Produces 1080x1920 @ 30fps H.264/AAC MP4 with:
- Fast-paced 1.5-3.0s vertical shots
- Safe-zone ASS captions (avoiding TikTok/Reels/Shorts UI chrome)
- Loudness normalization (-14 LUFS) via FFmpeg loudnorm
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output" / "shorts"
DEFAULT_CAPTIONS = OUT_DIR / "short_captions.ass"
DEFAULT_VIDEO = OUT_DIR / "short_master_9x16.mp4"


def _ass_timestamp(seconds: float) -> str:
    total = max(0.0, float(seconds))
    hours = int(total // 3600)
    minutes = int((total % 3600) // 60)
    secs = total % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def plan_short_shots(script_text: str, total_duration: float, *, min_shot: float = 1.5, max_shot: float = 3.0) -> list[dict]:
    words = re.findall(r"\S+", script_text or "")
    if not words or total_duration <= 0:
        return []
    wps = len(words) / float(total_duration)
    shots: list[dict] = []
    bucket: list[str] = []
    shot_num = 1
    elapsed = 0.0

    for word in words:
        bucket.append(word)
        est = len(bucket) / wps
        is_break = bool(re.search(r"[.?!,;:\u2014]$", word))
        if est >= max_shot or (est >= min_shot and is_break):
            shots.append({
                "shot_number": shot_num,
                "start": round(elapsed, 2),
                "duration": round(est, 2),
                "text": " ".join(bucket),
            })
            elapsed += est
            shot_num += 1
            bucket = []

    if bucket:
        est = max(0.5, len(bucket) / wps)
        shots.append({
            "shot_number": shot_num,
            "start": round(elapsed, 2),
            "duration": round(est, 2),
            "text": " ".join(bucket),
        })
    return shots


def generate_vertical_ass_captions(
    script_text: str,
    total_duration: float,
    output_path: Path = DEFAULT_CAPTIONS,
    *,
    words_per_chunk: int = 3,
) -> Path:
    """Create safe-zone 1080x1920 ASS captions (bottom margin 420px for UI clearance)."""
    words = re.findall(r"\S+", script_text or "")
    if not words or total_duration <= 0:
        raise ValueError("Cannot generate captions from empty script or zero duration.")

    chunks = [words[i:i + words_per_chunk] for i in range(0, len(words), words_per_chunk)]
    total_words = len(words)
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: ShortDefault,Arial,68,&H00FFFFFF,&H0000FFFF,&H00000000,&H99000000,-1,0,0,0,"
        "100,100,0,0,1,4,2,2,90,90,420,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    lines = [header]
    cursor = 0.0
    for chunk in chunks:
        chunk_dur = total_duration * (len(chunk) / total_words)
        start = _ass_timestamp(cursor)
        end = _ass_timestamp(cursor + max(0.25, chunk_dur))
        safe_text = " ".join(chunk).replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{start},{end},ShortDefault,,0,0,0,,{safe_text}\n")
        cursor += chunk_dur

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(lines), encoding="utf-8")
    return output_path


def build_ffmpeg_vertical_cmd(
    *,
    input_video: Path,
    input_audio: Path,
    captions_ass: Path,
    output_video: Path = DEFAULT_VIDEO,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    target_lufs: float = -14.0,
) -> list[str]:
    """Build deterministic FFmpeg command for 9:16 vertical master with loudnorm."""
    escaped_ass = str(captions_ass).replace("\\", "/").replace(":", "\\:")
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps={fps},"
        f"ass='{escaped_ass}'"
    )
    af = f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11"
    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(input_video),
        "-i", str(input_audio),
        "-vf", vf,
        "-af", af,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        str(output_video),
    ]


def probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def assemble_short_video(
    *,
    input_video: Path,
    input_audio: Path,
    script_text: str,
    output_video: Path = DEFAULT_VIDEO,
    captions_path: Path = DEFAULT_CAPTIONS,
    target_lufs: float = -14.0,
) -> dict:
    audio_duration = probe_duration(input_audio)
    generate_vertical_ass_captions(script_text, audio_duration, captions_path)
    shots = plan_short_shots(script_text, audio_duration)
    output_video.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_ffmpeg_vertical_cmd(
        input_video=input_video,
        input_audio=input_audio,
        captions_ass=captions_path,
        output_video=output_video,
        target_lufs=target_lufs,
    )
    subprocess.run(cmd, check=True)
    return {
        "video": str(output_video),
        "captions": str(captions_path),
        "audio_duration": round(audio_duration, 2),
        "shot_count": len(shots),
    }
