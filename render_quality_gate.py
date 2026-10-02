from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "output" / "final_youtube_video.mp4"
VOICE = ROOT / "voice" / "voiceover.mp3"
CAPTIONS = ROOT / "output" / "captions.ass"
REPORT = ROOT / "output" / "render_quality_report.json"
CONFIG = ROOT / "agent" / "system_config.json"


def duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def streams(path: Path) -> list[str]:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type",
            "-of", "csv=p=0",
            str(path),
        ],
        text=True,
    )
    return [x.strip() for x in out.splitlines() if x.strip()]


def configured_duration_range() -> tuple[float, float]:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    bounds = config["content_production"]["video_length_minutes"]
    minimum = float(bounds["minimum"]) * 60
    maximum = float(bounds["maximum"]) * 60
    if minimum <= 0 or maximum < minimum:
        raise ValueError("Invalid video_length_minutes configuration.")
    return minimum, maximum


def duration_range_issues(video_duration: float, minimum: float, maximum: float) -> list[str]:
    issues = []
    if video_duration < minimum:
        issues.append(f"video_too_short={video_duration:.2f}s_minimum={minimum:.2f}s")
    if video_duration > maximum:
        issues.append(f"video_too_long={video_duration:.2f}s_maximum={maximum:.2f}s")
    return issues


def main() -> int:
    if not VIDEO.exists():
        print("ERROR: Final video missing.")
        return 1

    issues: list[str] = []
    video_duration = duration(VIDEO)
    voice_duration = duration(VOICE) if VOICE.exists() else 0.0
    stream_types = streams(VIDEO)
    minimum_duration, maximum_duration = configured_duration_range()

    if "video" not in stream_types:
        issues.append("missing_video_stream")
    if "audio" not in stream_types:
        issues.append("missing_audio_stream")
    issues.extend(duration_range_issues(video_duration, minimum_duration, maximum_duration))
    if voice_duration and abs(video_duration - voice_duration) > 1.5:
        issues.append(
            f"duration_mismatch_video={video_duration:.2f}s_voice={voice_duration:.2f}s"
        )
    if not CAPTIONS.exists() or CAPTIONS.stat().st_size < 500:
        issues.append("captions_missing_or_too_small")

    # Detect obvious black/near-black frames. FFmpeg exits non-zero when no frames
    # are detected, so this is intentionally a best-effort diagnostic.
    black_log = ROOT / "output" / "blackdetect.txt"
    with black_log.open("w", encoding="utf-8") as f:
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "info",
                "-i", str(VIDEO),
                "-vf", "blackdetect=d=0.35:pix_th=0.10",
                "-an", "-f", "null", "-"
            ],
            stdout=f, stderr=subprocess.STDOUT, check=False,
        )

    black_text = black_log.read_text(encoding="utf-8", errors="ignore")
    black_events = black_text.count("black_start:")
    if black_events > 2:
        issues.append(f"excessive_black_segments={black_events}")

    result = {
        "version": "1.0",
        "pass": not issues,
        "video_duration": video_duration,
        "voice_duration": voice_duration,
        "stream_types": stream_types,
        "issues": issues,
    }
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")

    if issues:
        print("RENDER QC FAIL:", ", ".join(issues))
        return 2

    print(f"RENDER QC PASS: {video_duration:.2f}s video with audio, captions and valid streams")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
