from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "output" / "final_youtube_video.mp4"
PLAN = ROOT / "visuals" / "enriched_shot_plan.json"
REPORT = ROOT / "output" / "quality_report.json"


def probe() -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(VIDEO)
    ]
    return json.loads(subprocess.check_output(cmd, text=True))


def main() -> int:
    if not VIDEO.exists():
        print("QC FAIL: final video missing")
        return 1
    try:
        data = probe()
    except Exception as exc:
        print(f"QC FAIL: ffprobe error: {exc}")
        return 1

    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    width = int(video.get("width", 0)) if video else 0
    height = int(video.get("height", 0)) if video else 0
    fps = (video.get("r_frame_rate", "0/1") if video else "0/1")

    checks = {
        "file_exists": VIDEO.exists(),
        "duration_seconds_positive": duration > 1,
        "resolution_1920x1080": width == 1920 and height == 1080,
        "video_stream_present": video is not None,
        "audio_stream_present": audio is not None,
        "h264_video": bool(video and video.get("codec_name") == "h264"),
        "aac_audio": bool(audio and audio.get("codec_name") == "aac"),
    }

    # The plan is the authoritative expected shot count for this render.
    expected = None
    if PLAN.exists():
        try:
            expected = len(json.loads(PLAN.read_text(encoding="utf-8")).get("shots", []))
        except Exception:
            expected = None

    passed = all(checks.values())
    report = {
        "status": "PASS" if passed else "FAIL",
        "duration_seconds": round(duration, 3),
        "width": width,
        "height": height,
        "frame_rate": fps,
        "expected_shots": expected,
        "checks": checks,
    }
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
