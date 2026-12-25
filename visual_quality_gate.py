from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections import Counter
from io import BytesIO
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "agent" / "system_config.json"
VISUALS = ROOT / "visuals" / "production"
PLAN = ROOT / "visuals" / "enriched_shot_plan.json"
REPORT = VISUALS / "visual_quality_report.json"


def _load_visual_qc_defaults() -> tuple[int, float]:
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        policy = data.get("visual_policy", {})
        threshold = int(policy.get("near_duplicate_dhash_threshold", 10))
        max_rate = float(policy.get("near_duplicate_max_rate", 0.05))
        return threshold, max_rate
    except Exception:
        return 10, 0.05


_DEFAULT_THRESHOLD, _DEFAULT_MAX_RATE = _load_visual_qc_defaults()
# Read default from agent/system_config.json; env var still overrides for tuning.
THRESHOLD = int(os.environ.get("VISUAL_NEAR_DUP_THRESHOLD", str(_DEFAULT_THRESHOLD)))


def frame_hash(path: Path) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        frame = Path(td) / "frame.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "1.5", "-i", str(path), "-frames:v", "1",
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


def duplicate_rate_acceptable(clip_count: int, duplicate_count: int, max_rate: float = _DEFAULT_MAX_RATE) -> bool:
    """Allow a small number of naturally similar stock clips; block only pervasive repetition."""
    possible_pairs = clip_count * (clip_count - 1) // 2
    if possible_pairs <= 0:
        return duplicate_count == 0
    return duplicate_count / possible_pairs <= max_rate


def compare_shot_coverage(expected_shots: list[int], actual_shots: list[int]) -> dict:
    expected_counts = Counter(expected_shots)
    expected = set(expected_counts)
    actual = set(actual_shots)
    return {
        "expected_shot_count": len(expected),
        "actual_shot_count": len(actual),
        "missing_shots": sorted(expected - actual),
        "extra_shots": sorted(actual - expected),
        "duplicate_plan_shots": sorted(number for number, count in expected_counts.items() if count > 1),
    }


def main() -> int:
    if not PLAN.exists():
        print(f"ERROR: Enriched shot plan not found: {PLAN}")
        return 1
    try:
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        planned_shots = plan.get("shots", [])
        expected_numbers = [int(shot["shot_number"]) for shot in planned_shots]
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: Could not read planned shot numbers: {exc}")
        return 1
    if not expected_numbers:
        print("ERROR: Shot plan contains no expected shots.")
        return 1

    clips = sorted(VISUALS.glob("shot_*.mp4"))
    clips = [p for p in clips if p.parent == VISUALS and p.name.startswith("shot_")]
    if not clips:
        print("ERROR: No production visuals found.")
        return 1

    actual_numbers = []
    malformed_clips = []
    for clip in clips:
        try:
            actual_numbers.append(int(clip.stem.removeprefix("shot_")))
        except ValueError:
            malformed_clips.append(clip.name)
    coverage = compare_shot_coverage(expected_numbers, actual_numbers)

    fingerprints: list[tuple[Path, bytes]] = []
    duplicates = []
    bad = [{"shot": name, "reason": "invalid_shot_filename"} for name in malformed_clips]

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
        "expected_shot_count": coverage["expected_shot_count"],
        "actual_shot_count": coverage["actual_shot_count"],
        "missing_shots": coverage["missing_shots"],
        "extra_shots": coverage["extra_shots"],
        "duplicate_plan_shots": coverage["duplicate_plan_shots"],
        "coverage_complete": not coverage["missing_shots"] and not coverage["extra_shots"] and not coverage["duplicate_plan_shots"],
        "near_duplicate_count": len(duplicates),
        "near_duplicate_rate": round(len(duplicates) / max(1, len(fingerprints) * (len(fingerprints) - 1) // 2), 4),
        "near_duplicate_rate_acceptable": duplicate_rate_acceptable(len(fingerprints), len(duplicates)),
        "bad_clip_count": len(bad),
        "near_duplicates": duplicates,
        "bad_clips": bad,
        "pass": (
            duplicate_rate_acceptable(len(fingerprints), len(duplicates))
            and not bad
            and len(clips) > 0
            and not coverage["missing_shots"]
            and not coverage["extra_shots"]
            and not coverage["duplicate_plan_shots"]
        ),
    }
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")

    if result["pass"]:
        print(f"VISUAL QC PASS: {len(clips)} unique production clips")
        return 0

    print("VISUAL QC FAIL")
    if coverage["missing_shots"]:
        preview = ", ".join(str(number) for number in coverage["missing_shots"][:20])
        print(f"  Missing planned shots ({len(coverage['missing_shots'])}): {preview}")
    if coverage["extra_shots"]:
        preview = ", ".join(str(number) for number in coverage["extra_shots"][:20])
        print(f"  Unplanned clips ({len(coverage['extra_shots'])}): {preview}")
    if coverage["duplicate_plan_shots"]:
        preview = ", ".join(str(number) for number in coverage["duplicate_plan_shots"][:20])
        print(f"  Duplicate planned shot numbers: {preview}")
    if duplicates:
        rate = len(duplicates) / max(1, len(fingerprints) * (len(fingerprints) - 1) // 2)
        print(f"  Near duplicates: {len(duplicates)} ({rate:.1%} of clip pairs)")
    if bad:
        print(f"  Bad clips: {len(bad)}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
