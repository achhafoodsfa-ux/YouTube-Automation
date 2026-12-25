"""Shared contract, safety gates, and idempotent ledger for all publishers."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = ROOT / "logs" / "publish_ledger.json"


class PublishGateError(RuntimeError):
    """Raised when a package fails safety, verification, or QC gates."""


@dataclass
class PublishRequest:
    platform: str
    research_id: str
    video_path: str
    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    privacy: str = "private"
    public_media_url: str = ""
    dry_run: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PublishResult:
    platform: str
    research_id: str
    status: str  # DRY_RUN | UPLOADED_DRAFT | PUBLISHED | SKIPPED_DUPLICATE | FAILED
    dry_run: bool
    remote_id: str = ""
    privacy: str = "private"
    message: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def assert_publishable(package: dict[str, Any], qc_report: dict[str, Any] | None = None) -> None:
    if not isinstance(package, dict) or package.get("publish_ready") is not True:
        raise PublishGateError("Package is not marked publish_ready=True (verification gate required).")
    if str(package.get("selection_mode", "")).upper() != "VERIFIED":
        raise PublishGateError("Only VERIFIED stories may enter publishing.")
    if qc_report is not None and qc_report.get("pass") is not True:
        raise PublishGateError("QC report did not pass; publishing blocked.")


class PublishLedger:
    """Prevents accidental duplicate uploads across daily runs."""

    def __init__(self, path: Path = DEFAULT_LEDGER) -> None:
        self.path = Path(path)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"records": []}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {"records": []}

    def has_uploaded(self, platform: str, research_id: str) -> bool:
        data = self._load()
        for rec in data.get("records", []):
            if (
                rec.get("platform") == platform
                and rec.get("research_id") == research_id
                and rec.get("status") in {"UPLOADED_DRAFT", "PUBLISHED"}
            ):
                return True
        return False

    def record(self, result: PublishResult) -> None:
        data = self._load()
        data.setdefault("records", []).append(result.to_dict())
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
