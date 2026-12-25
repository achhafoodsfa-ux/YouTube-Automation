"""Independent short-form (9:16) production orchestrator.

Never bypasses factual verification or QC gates.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable
SELECTION_FILE = ROOT / "research" / "final_story_selection" / "final_story_selection.json"


def _run(script: str) -> bool:
    print(f"\n[SHORT PIPELINE] Running {script}...")
    result = subprocess.run([PYTHON, str(ROOT / script)], cwd=ROOT)
    return result.returncode == 0


def main() -> int:
    if not SELECTION_FILE.exists():
        print("ERROR: No verified story selection found.")
        return 2
    selection = json.loads(SELECTION_FILE.read_text(encoding="utf-8"))
    allow_demo = os.environ.get("ALLOW_DEMO_SHORT", "false").lower() == "true"
    mode = str(selection.get("selection_mode", "")).upper()
    if selection.get("production_ready") is not True:
        print("SHORT PIPELINE BLOCKED: Story is not production_ready.")
        return 2
    if mode == "DEMO_PREVIEW" and not allow_demo:
        print("SHORT PIPELINE BLOCKED: DEMO_PREVIEW cannot enter normal production.")
        return 2

    if not _run("short_script_generator.py"):
        return 1
    if not _run("short_metadata_generator.py"):
        return 1

    print(
        "SHORT PIPELINE STAGE COMPLETE: script + multi-platform metadata ready. "
        "Provide voiceover + 9:16 source clip to run short_video_assembler.py and short_quality_gate.py."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
