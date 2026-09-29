from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable

STEPS = [
    "script_generator.py",
    "clean_script.py",
    "text_to_voice.py",
    "shot_planner.py",
    "visual_concept_generator.py",
]


def run(script: str) -> bool:
    print("\n" + "=" * 72)
    print("PRODUCTION:", script)
    print("=" * 72)
    result = subprocess.run([PYTHON, str(ROOT / script)], cwd=ROOT)
    if result.returncode != 0:
        print(f"FAILED: {script} (exit {result.returncode})")
        return False
    return True


def main() -> int:
    selection = ROOT / "research" / "final_story_selection" / "final_story_selection.json"
    if not selection.exists():
        print("ERROR: No production-approved story selection exists.")
        return 2

    for script in STEPS:
        if not run(script):
            return 1

    if os.environ.get("PEXELS_API_KEY", "").strip():
        if not run("visual_downloader.py"):
            return 1
    else:
        print("PEXELS_API_KEY not available; using free procedural fallback visuals.")
        if not run("fallback_visual_generator.py"):
            return 1

    # Generate the lightweight branded presenter avatar before final assembly.
    # It is a true audio-driven mouth animation and is used for intro/outro only.
    if not run("avatar_generator.py"):
        print("[!] Avatar generation failed; continuing without presenter overlay.")

    # Original locally generated documentary music + timed SFX are now part
    # of every production, not optional extras.
    for script in ("music_generator.py", "sfx_generator.py", "video_assembler.py"):
        if not run(script):
            return 1

    if not run("youtube_metadata_generator.py"):
        return 1

    print("\n" + "=" * 72)
    print("PRODUCTION COMPLETE")
    print("=" * 72)
    print("Final video:", ROOT / "output" / "final_youtube_video.mp4")
    print("Publish package:", ROOT / "output" / "youtube_publish_package.txt")
    print("Music:", ROOT / "music" / "background.mp3")
    print("SFX:", ROOT / "sfx" / "sfx_track.mp3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
