"""Quality gate for 9:16 short-form masters."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output" / "shorts"
DEFAULT_VIDEO = OUT_DIR / "short_master_9x16.mp4"
DEFAULT_CAPTIONS = OUT_DIR / "short_captions.ass"
DEFAULT_REPORT = OUT_DIR / "short_quality_report.json"


def evaluate_short_metadata(
    *,
    width: int,
    height: int,
    duration: float,
    streams: list[str],
    captions_exists: bool,
    captions_size: int,
    min_duration: float = 25.0,
    max_duration: float = 60.0,
) -> list[str]:
    issues: list[str] = []
    if width != 1080 or height != 1920:
        issues.append(f"invalid_resolution={width}x{height}_expected=1080x1920")
    if "video" not in streams:
        issues.append("missing_video_stream")
    if "audio" not in streams:
        issues.append("missing_audio_stream")
    if duration < min_duration:
        issues.append(f"duration_too_short={duration:.2f}s_min={min_duration:.2f}s")
    if duration > max_duration:
        issues.append(f"duration_too_long={duration:.2f}s_max={max_duration:.2f}s")
    if not captions_exists or captions_size < 200:
        issues.append("captions_missing_or_too_small")
    return issues


def _probe_short(video: Path) -> tuple[int, int, float, list[str]]:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(video),
        ],
        text=True,
    )
    info = json.loads(raw)
    streams = [s.get("codec_type", "") for s in info.get("streams", [])]
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    width = int(vstream.get("width", 0))
    height = int(vstream.get("height", 0))
    duration = float(info.get("format", {}).get("duration", 0.0))
    return width, height, duration, streams


def main() -> int:
    if not DEFAULT_VIDEO.exists():
        print(f"ERROR: Short master missing: {DEFAULT_VIDEO}")
        return 1
    width, height, duration, streams = _probe_short(DEFAULT_VIDEO)
    issues = evaluate_short_metadata(
        width=width,
        height=height,
        duration=duration,
        streams=streams,
        captions_exists=DEFAULT_CAPTIONS.exists(),
        captions_size=DEFAULT_CAPTIONS.stat().st_size if DEFAULT_CAPTIONS.exists() else 0,
    )
    report = {
        "version": "1.0",
        "pass": not issues,
        "resolution": f"{width}x{height}",
        "duration": round(duration, 2),
        "streams": streams,
        "issues": issues,
    }
    DEFAULT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if issues:
        print("SHORT QC FAIL:", ", ".join(issues))
        return 2
    print(f"SHORT QC PASS: {width}x{height} {duration:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
