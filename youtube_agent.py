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

PARTS = {
    "research": {
        "channel_manager",
        "topic_signal_collector",
        "topic_memory_engine",
        "youtube_competition_engine",
    },
    "verification": {
        "source_verification_engine_v2",
        "verified_story_research_engine",
        "web_fact_verification_engine",
        "final_story_selection_engine",
        "topic_memory_reserver",
    },
    "production": set(),
    "publish": set(),
}

STATE_FILE = LOG_DIR / "agent_stage_state.json"


def load_json_file(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_stage_state() -> dict:
    # First use the persistent checkpoint.
    if STATE_FILE.exists():
        state = load_json_file(STATE_FILE, {"stages": {}})
        if not isinstance(state, dict):
            state = {"stages": {}}
        state.setdefault("stages", {})
        return state

    # Backward-compatible bootstrap from the last run before checkpoints
    # were introduced. This prevents expensive research stages from running
    # again after an interrupted/failed run.
    legacy = load_json_file(RUN_LOG, {})
    state = {"stages": {}}
    for record in legacy.get("stages", []) if isinstance(legacy, dict) else []:
        name = record.get("stage")
        status = record.get("status")
        if name and status == "OK":
            state["stages"][name] = {
                "stage": name,
                "status": "OK",
                "exit_code": record.get("exit_code", 0),
                "expected_output": record.get("expected_output"),
                "bootstrapped_from_last_run": True,
            }
        elif name:
            state["stages"][name] = {
                "stage": name,
                "status": status or "UNKNOWN",
                "exit_code": record.get("exit_code"),
            }

    save_stage_state(state)
    return state


def save_stage_state(state: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    STATE_FILE.write_text(json.dumps(state, indent=4, ensure_ascii=False), encoding="utf-8")


def part_for_stage(stage_name: str) -> str:
    for part, stages in PARTS.items():
        if stage_name in stages:
            return part
    return "unknown"


def web_verification_has_more_work() -> bool:
    queue_path = PROJECT_ROOT / "research" / "verified_story_research" / "verified_story_research_queue.json"
    cursor_path = PROJECT_ROOT / "research" / "web_fact_verification" / "verification_cursor.json"
    selection_path = PROJECT_ROOT / "research" / "final_story_selection" / "final_story_selection.json"

    selection = load_json_file(selection_path, {})
    if selection.get("production_ready") is True:
        return False

    queue = load_json_file(queue_path, {}).get("research_queue", [])
    if not isinstance(queue, list) or not queue:
        return False

    cursor = load_json_file(cursor_path, {"next_rank": 1})
    try:
        next_rank = int(cursor.get("next_rank", 1))
    except (TypeError, ValueError):
        next_rank = 1

    return next_rank <= len(queue)


def should_skip(stage_name: str, state: dict, forced_from: str | None) -> bool:
    if forced_from:
        ordered_names = [name for name, _, _ in STAGES]
        if stage_name in ordered_names:
            return ordered_names.index(stage_name) < ordered_names.index(forced_from)

    if stage_name == "web_fact_verification_engine":
        # This stage is intentionally resumable in batches. Do not mark it
        # permanently complete until a story passes or the queue is exhausted.
        return not web_verification_has_more_work()

    record = state.get("stages", {}).get(stage_name, {})
    return record.get("status") == "OK"


def run_stage(name: str, script: Path, expected_output: Path, state: dict, forced_from: str | None = None) -> dict:
    if should_skip(name, state, forced_from):
        print()
        print("=" * 72)
        print(f"STAGE: {name}")
        print("=" * 72)
        print("STATUS: SKIPPED — already completed.")
        print(f"Part: {part_for_stage(name)}")
        return {
            "stage": name,
            "status": "SKIPPED",
            "exit_code": 0,
            "expected_output": str(expected_output),
            "reason": "Previously completed checkpoint."
        }

    print()
    print("=" * 72)
    print(f"STAGE: {name}")
    print("=" * 72)
    print(f"Part: {part_for_stage(name)}")
    print(f"Script: {script}")

    if not script.exists():
        record = {"stage": name, "status": "MISSING", "exit_code": None}
        state["stages"][name] = record
        save_stage_state(state)
        return record

    started_at = datetime.now(timezone.utc)
    result = subprocess.run(
        [PYTHON_EXECUTABLE, str(script)],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=False,
    )

    if result.returncode != 0:
        record = {
            "stage": name,
            "status": "FAILED",
            "exit_code": result.returncode,
            "started_at": started_at.isoformat(),
        }
        state["stages"][name] = record
        save_stage_state(state)
        return record

    if not expected_output.exists():
        record = {
            "stage": name,
            "status": "FAILED_NO_OUTPUT",
            "exit_code": result.returncode,
            "expected_output": str(expected_output),
            "started_at": started_at.isoformat(),
        }
        state["stages"][name] = record
        save_stage_state(state)
        return record

    record = {
        "stage": name,
        "status": "OK",
        "exit_code": result.returncode,
        "expected_output": str(expected_output),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    state["stages"][name] = record
    save_stage_state(state)
    return record


def save_run_log(records: list[dict], final_status: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "final_status": final_status,
        "stages": records,
    }
    RUN_LOG.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")


def parse_args():
    import argparse

    parser = argparse.ArgumentParser(description="Resumable YouTube Automation Agent")
    parser.add_argument(
        "--part",
        choices=["research", "verification", "production", "publish", "all"],
        default="all",
        help="Run only one pipeline part; completed stages are skipped."
    )
    parser.add_argument(
        "--rerun-from",
        choices=[name for name, _, _ in STAGES],
        default=None,
        help="Explicitly rerun from this stage onward. Use only when a stage implementation/input needs refreshing."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear all local stage checkpoints before running."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    print("=" * 72)
    print("YOUTUBE AUTOMATION AGENT — RESUMABLE GATED PIPELINE V2")
    print("=" * 72)
    print("Channel: AI & Future Technology")
    print("Market: United States")
    print("Mode: Evidence-first / verification-gated")
    print(f"Python: {PYTHON_EXECUTABLE}")
    print(f"Requested part: {args.part}")

    if args.reset:
        state = {"stages": {}}
        save_stage_state(state)
        print("Checkpoint reset: all stages are eligible to run.")
    else:
        state = load_stage_state()

    if args.part == "all":
        allowed = None
    else:
        allowed = PARTS[args.part]

    records = []
    for name, script, expected_output in STAGES:
        if allowed is not None and name not in allowed:
            continue

        record = run_stage(
            name,
            script,
            expected_output,
            state,
            forced_from=args.rerun_from,
        )
        records.append(record)

        if record["status"] == "MISSING":
            print(f"BLOCKED: stage file missing: {script}")
            save_run_log(records, "BLOCKED")
            return 1

        if name == "final_story_selection_engine" and record["exit_code"] == 2 and record["status"] != "SKIPPED":
            print()
            print("SAFE STOP: No story passed the production verification gate.")
            print("Nothing downstream was generated.")
            save_run_log(records, "VERIFICATION_BLOCKED")
            return 2

        if record["status"] not in {"OK", "SKIPPED"}:
            print()
            print(f"STOP: required stage failed: {name}")
            save_run_log(records, "FAILED")
            return int(record["exit_code"] or 1)

    save_run_log(records, "COMPLETE")
    print()
    print("=" * 72)
    print("REQUESTED PIPELINE PART COMPLETE")
    print("=" * 72)
    print(f"Checkpoint file: {STATE_FILE}")
    print(f"Run log: {RUN_LOG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
