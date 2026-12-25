"""Daily studio run lockfile, structured logging, and optional alert helper."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import requests

ROOT = Path(__file__).resolve().parent
DEFAULT_LOCK = ROOT / "logs" / "studio.lock"
DEFAULT_RUN_LOG = ROOT / "logs" / "daily_studio_runs.jsonl"


class RunLockError(RuntimeError):
    """Raised when another daily studio run already holds the lock."""


@contextmanager
def studio_lock(lock_path: Path = DEFAULT_LOCK) -> Iterator[Path]:
    lock_path = Path(lock_path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        raise RunLockError(f"Studio run lock already exists: {lock_path}")
    lock_path.write_text(
        json.dumps({"pid": os.getpid(), "acquired_at": datetime.now(timezone.utc).isoformat()}),
        encoding="utf-8",
    )
    try:
        yield lock_path
    finally:
        if lock_path.exists():
            lock_path.unlink()


def log_studio_run(
    *,
    run_id: str,
    status: str,
    stage: str,
    details: dict[str, Any] | None = None,
    log_path: Path = DEFAULT_RUN_LOG,
) -> dict[str, Any]:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "status": status,
        "stage": stage,
        "details": details or {},
    }
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def format_alert_message(run_id: str, status: str, stage: str, reason: str) -> str:
    return f"[AI Media Studio] run={run_id} status={status} stage={stage}: {reason}"


def send_webhook_alert(message: str, webhook_url: str = "") -> bool:
    url = (webhook_url or os.environ.get("STUDIO_ALERT_WEBHOOK_URL", "")).strip()
    if not url:
        return False
    try:
        resp = requests.post(url, json={"content": message, "text": message}, timeout=10)
        resp.raise_for_status()
        return True
    except Exception:
        return False
