from __future__ import annotations

import json
import os
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
VISUALS = ROOT / "visuals" / "production"
REPORT = VISUALS / "visual_quality_report.json"
THRESHOLD = int(os.environ.get("VISUAL_NEAR_DUP_THRESHOLD", "20"))


def frame_hash(path: Path) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        frame = Path(td) / "frame.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "0.7", "-i", str(path), "-frames:v", "1",
                "-vf", "scale=257:256",
                str(frame),
            ],
            check=True,
        )
        image = Image.open(frame).convert("L").resize((17, 16), Image.Resampling.BILINEAR)
        px = list(image.getdata())
        bits = bytearray()
        for y in range(16):
            row = px[y * 17:(y + 1) * 17]
            for x in range(16):
                bits.append(1 if row[x + 1] > row[x] else 0)
        return bytes(bits)


def hamming(a: bytes, b: bytes) -> int:
    return sum(x != y for x, y in zip(a, b))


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


def main() -> int:
    clips = sorted(VISUALS.glob("shot_*.mp4"))
    clips = [p for p in clips if p.parent == VISUALS and p.name.startswith("shot_")]
    if not clips:
        print("ERROR: No production visuals found.")
        return 1

    fingerprints: list[tuple[Path, bytes]] = []
    duplicates = []
    bad = []

    for clip in clips:
        try:
            dur = duration(clip)
            if dur < 2.0 or clip.stat().st_size < 16_384:
                bad.append({"shot": clip.name, "reason": "too_short_or_tiny"})
                continue
            fp = frame_hash(clip)
            for old_clip, old_fp in fingerprints:
                dist = hamming(fp, old_fp)
                if dist < THRESHOLD:
                    duplicates.append(
                        {
                            "shot": clip.name,
                            "similar_to": old_clip.name,
                            "dhash_distance": dist,
                        }
                    )
            fingerprints.append((clip, fp))
        except Exception as exc:
            bad.append({"shot": clip.name, "reason": f"inspection_error: {exc}"})

    result = {
        "version": "1.0",
        "clip_count": len(clips),
        "near_duplicate_count": len(duplicates),
        "bad_clip_count": len(bad),
        "near_duplicates": duplicates,
        "bad_clips": bad,
        "pass": not duplicates and not bad and len(clips) > 0,
    }
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")

    if result["pass"]:
        print(f"VISUAL QC PASS: {len(clips)} unique production clips")
        return 0

    print("VISUAL QC FAIL")
    if duplicates:
        print(f"  Near duplicates: {len(duplicates)}")
    if bad:
        print(f"  Bad clips: {len(bad)}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
