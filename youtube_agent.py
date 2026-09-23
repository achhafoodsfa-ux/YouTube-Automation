"""Main entry point for the YouTube Automation Agent.

This version intentionally stops at the factual verification gate.
It never converts high YouTube demand into a publication decision by itself.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
LOG_DIR = PROJECT_ROOT / "logs"
RUN_LOG = LOG_DIR / "agent_run_latest.json"

SUCCESSFUL_STAGES = {
    "channel_manager",
    "topic_signal_collector",
    "youtube_competition_engine",
    "source_verification_engine_v2",
    "verified_story_research_engine",
    "web_fact_verification_engine",
    "final_story_selection_engine",
}

STAGES = [
    ("channel_manager", PROJECT_ROOT / "agent" / "channel_manager.py"),
    ("topic_signal_collector", PROJECT_ROOT / "agent" / "topic_signal_collector.py"),
    ("youtube_competition_engine", PROJECT_ROOT / "agent" / "youtube_competition_engine.py"),
    ("source_verification_engine_v2", PROJECT_ROOT / "agent" / "source_verification_engine_v2.py"),
    ("verified_story_research_engine", PROJECT_ROOT / "agent" / "verified_story_research_engine.py"),
    ("web_fact_verification_engine", PROJECT_ROOT / "agent" / "web_fact_verification_engine.py"),
    ("final_story_selection_engine", PROJECT_ROOT / "agent" / "final_story_selection_engine.py"),
]

def run_stage(name: str, script: Path) -> dict:
    print()
    print("=" * 72)
    print(f"STAGE: {name}")
    print("=" * 72)
    print(f"Script: {script}")

    if not script.exists():
        return {"stage": name, "status": "MISSING", "exit_code": None}

    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=False,
    )

    status = "OK" if result.returncode == 0 else "FAILED"
    return {"stage": name, "status": status, "exit_code": result.returncode}

def save_run_log(records: list[dict], final_status: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "final_status": final_status,
        "stages": records,
    }
    RUN_LOG.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")

def main() -> int:
    print("=" * 72)
    print("YOUTUBE AUTOMATION AGENT — GATED PIPELINE V1")
    print("=" * 72)
    print("Channel: AI & Future Technology")
    print("Market: United States")
    print("Mode: Evidence-first / verification-gated")

    records = []

    for name, script in STAGES:
        record = run_stage(name, script)
        records.append(record)

        if record["status"] == "MISSING":
            print(f"BLOCKED: stage file missing: {script}")
            save_run_log(records, "BLOCKED")
            return 1

        if name == "final_story_selection_engine" and record["exit_code"] == 2:
            print()
            print("SAFE STOP: No story passed the production verification gate.")
            print("Nothing downstream was generated.")
            save_run_log(records, "VERIFICATION_BLOCKED")
            return 2

        if record["status"] == "FAILED":
            print()
            print(f"STOP: required stage failed: {name}")
            save_run_log(records, "FAILED")
            return int(record["exit_code"] or 1)

    save_run_log(records, "RESEARCH_GATE_COMPLETE")
    print()
    print("=" * 72)
    print("RESEARCH PIPELINE COMPLETE")
    print("=" * 72)
    print("The video-production stages are intentionally not called until a story is verified.")
    print(f"Run log: {RUN_LOG}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())