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

# Always prefer the project's local virtual environment so stage dependencies
# such as yt-dlp are resolved from the same environment as the agent itself.
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
PYTHON_EXECUTABLE = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable

SUCCESSFUL_STAGES = {
    "channel_manager",
    "topic_signal_collector",
    "topic_memory_engine",
    "youtube_competition_engine",
    "source_verification_engine_v2",
    "verified_story_research_engine",
    "web_fact_verification_engine",
    "final_story_selection_engine",
}

STAGES = [
    ("channel_manager", PROJECT_ROOT / "agent" / "channel_manager.py", PROJECT_ROOT / "research" / "channel" / "channel_identity.json"),
    ("topic_signal_collector", PROJECT_ROOT / "agent" / "topic_signal_collector.py", PROJECT_ROOT / "research" / "topic_signals" / "topic_signal_candidates.json"),
    ("topic_memory_engine", PROJECT_ROOT / "agent" / "topic_memory_engine.py", PROJECT_ROOT / "research" / "topic_memory" / "topic_memory_filtered_candidates.json"),
    ("youtube_competition_engine", PROJECT_ROOT / "agent" / "youtube_competition_engine.py", PROJECT_ROOT / "research" / "youtube_competition" / "youtube_competition_results_v2.json"),
    ("source_verification_engine_v2", PROJECT_ROOT / "agent" / "source_verification_engine_v2.py", PROJECT_ROOT / "research" / "source_verification_v2" / "source_verification_queue.json"),
    ("verified_story_research_engine", PROJECT_ROOT / "agent" / "verified_story_research_engine.py", PROJECT_ROOT / "research" / "verified_story_research" / "verified_story_research_queue.json"),
    ("web_fact_verification_engine", PROJECT_ROOT / "agent" / "web_fact_verification_engine.py", PROJECT_ROOT / "research" / "web_fact_verification" / "web_fact_verification_database.json"),
    ("final_story_selection_engine", PROJECT_ROOT / "agent" / "final_story_selection_engine.py", PROJECT_ROOT / "research" / "final_story_selection" / "final_story_selection.json"),
    ("topic_memory_reserver", PROJECT_ROOT / "agent" / "topic_memory_reserver.py", PROJECT_ROOT / "research" / "topic_memory" / "topic_memory.json"),
]

def run_stage(name: str, script: Path, expected_output: Path) -> dict:
    print()
    print("=" * 72)
    print(f"STAGE: {name}")
    print("=" * 72)
    print(f"Script: {script}")

    if not script.exists():
        return {"stage": name, "status": "MISSING", "exit_code": None}

    started_at = datetime.now(timezone.utc)
    previous_mtime = expected_output.stat().st_mtime if expected_output.exists() else None

    result = subprocess.run(
        [PYTHON_EXECUTABLE, str(script)],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=False,
    )

    if result.returncode != 0:
        return {"stage": name, "status": "FAILED", "exit_code": result.returncode}

    if not expected_output.exists():
        return {
            "stage": name,
            "status": "FAILED_NO_OUTPUT",
            "exit_code": result.returncode,
            "expected_output": str(expected_output),
        }

    current_mtime = expected_output.stat().st_mtime
    if previous_mtime is not None and current_mtime <= previous_mtime:
        return {
            "stage": name,
            "status": "FAILED_STALE_OUTPUT",
            "exit_code": result.returncode,
            "expected_output": str(expected_output),
        }

    return {
        "stage": name,
        "status": "OK",
        "exit_code": result.returncode,
        "expected_output": str(expected_output),
        "started_at": started_at.isoformat(),
    }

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
    print(f"Python: {PYTHON_EXECUTABLE}")

    records = []

    for name, script, expected_output in STAGES:
        record = run_stage(name, script, expected_output)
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

        if record["status"] != "OK":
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