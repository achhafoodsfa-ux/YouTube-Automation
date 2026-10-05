from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable
MAX_VISUAL_RETRIES = int(os.environ.get("MAX_VISUAL_RETRIES", "2"))

PRE_VISUAL_STEPS = [
    "script_generator.py",
    "clean_script.py",
    "text_to_voice.py",
    "shot_planner.py",
    "visual_concept_generator.py",
]


def run(script: str, *, extra_env: dict[str, str] | None = None, optional: bool = False) -> bool:
    print("\n" + "=" * 76)
    print("PRODUCTION:", script)
    print("=" * 76)

    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)

    result = subprocess.run([PYTHON, str(ROOT / script)], cwd=ROOT, env=env)
    if result.returncode != 0:
        print(f"FAILED: {script} (exit {result.returncode})")
        return optional
    return True


def production_steps() -> bool:
    if not run("avatar_generator.py", optional=True):
        print("[!] Avatar generation failed; continuing without presenter overlay.")

    for script in ("music_generator.py", "sfx_generator.py", "video_assembler.py"):
        if not run(script):
            return False

    return True


def main() -> int:
    selection = ROOT / "research" / "final_story_selection" / "final_story_selection.json"
    if not selection.exists():
        print("ERROR: No production-approved story selection exists.")
        return 2

    selection_data = {}
    try:
        selection_data = __import__("json").loads(selection.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: Could not read story selection: {exc}")
        return 2

    selection_mode = str(selection_data.get("selection_mode", "")).upper()
    production_ready = selection_data.get("production_ready") is True
    allow_demo = os.environ.get("ALLOW_DEMO_PRODUCTION", "false").lower() == "true"
    if not production_ready:
        print("ERROR: Story selection is not production-ready.")
        return 2
    if selection_mode == "DEMO_PREVIEW" and not allow_demo:
        print("ERROR: DEMO_PREVIEW selection cannot enter normal production.")
        print("Set ALLOW_DEMO_PRODUCTION=true only for an explicit non-publishable test run.")
        return 2
    if selection_mode not in {"VERIFIED", "DEMO_PREVIEW"}:
        print(f"ERROR: Unsupported selection mode: {selection_mode or 'MISSING'}")
        return 2

    for script in PRE_VISUAL_STEPS:
        if not run(script):
            return 1

    if not os.environ.get("PEXELS_API_KEY", "").strip():
        print("ERROR: PEXELS_API_KEY is required for production.")
        print("Generic procedural placeholders are disabled by design.")
        return 2

    # We regenerate only the visual layer on QC failure. Script, narration and
    # research remain unchanged, so a retry actually changes the weak part.
    for attempt in range(MAX_VISUAL_RETRIES + 1):
        print("\n" + "=" * 76)
        print(f"VISUAL PRODUCTION PASS {attempt + 1}/{MAX_VISUAL_RETRIES + 1}")
        print("=" * 76)

        env = {
            "VISUAL_RETRY": str(attempt),
            "ENABLE_VEO": os.environ.get("ENABLE_VEO", "false"),
        }

        if not run("visual_downloader.py", extra_env=env):
            return 1

        # Optional Google Veo 3.1 Fast inserts improve scenes that benefit from
        # bespoke cinematic footage. Pexels remains the primary real-footage source.
        if not run("ai_video_generator.py", extra_env=env, optional=True):
            print("[!] AI-video stage failed; retaining Pexels footage.")

        # Veo is quota-limited and optional. Complete any remaining gaps with
        # original local motion graphics before the completeness/QC gate.
        if not run("fallback_visual_generator.py"):
            print("ERROR: Missing visual shots could not be filled by the local fallback.")
            return 1

        if not run("visual_quality_gate.py"):
            print("[!] Visual diversity QC failed; requesting a fresh asset pass.")
            continue

        if not production_steps():
            return 1

        if not run("render_quality_gate.py"):
            print("[!] Render QC failed; rebuilding visual layer.")
            continue

        if not run("final_video_ai_review.py", optional=True):
            print("[!] AI visual review failed; rebuilding visual layer.")
            continue

        if not run("youtube_metadata_generator.py"):
            return 1

        print("\n" + "=" * 76)
        print("PRODUCTION COMPLETE — ALL ACTIVE QUALITY GATES PASSED")
        print("=" * 76)
        print("Final video:", ROOT / "output" / "final_youtube_video.mp4")
        print("Publish package:", ROOT / "output" / "youtube_publish_package.txt")
        print("Visual source manifest:", ROOT / "visuals" / "production" / "source_manifest.json")
        return 0

    print("ERROR: Visual production could not pass the quality gate after all retries.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
