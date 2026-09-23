"""
Central configuration loader for the YouTube Automation Agent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_ROOT / "agent" / "system_config.json"

class ConfigError(RuntimeError):
    """Raised when the central agent configuration is invalid."""

def load_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        raise ConfigError(f"Configuration file not found: {CONFIG_FILE}")
    try:
        with CONFIG_FILE.open("r", encoding="utf-8") as file:
            config = json.load(file)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {CONFIG_FILE}: {exc}") from exc
    validate_config(config)
    return config

def validate_config(config: dict[str, Any]) -> None:
    required_sections = [
        "project", "channel", "channel_guardrails", "verification",
        "story_selection", "content_production", "visual_policy",
        "ai", "runtime", "paths"
    ]
    missing = [section for section in required_sections if section not in config]
    if missing:
        raise ConfigError("Missing required configuration sections: " + ", ".join(missing))
    if not config["verification"].get("approved_statuses"):
        raise ConfigError("verification.approved_statuses cannot be empty.")
    if config["story_selection"].get("never_select_from_unverified_evidence") is not True:
        raise ConfigError("Unverified stories must never be selected.")
    if config["runtime"].get("stop_on_quality_gate_failure") is not True:
        raise ConfigError("Quality-gate failures must stop production.")
    shot = config["content_production"]["shot_duration_seconds"]
    if shot["preferred_minimum"] > shot["preferred_maximum"]:
        raise ConfigError("Invalid preferred shot duration range.")
    if shot["hard_minimum"] > shot["hard_maximum"]:
        raise ConfigError("Invalid hard shot duration range.")

def project_path(relative_path: str | Path) -> Path:
    path = Path(relative_path)
    return path if path.is_absolute() else PROJECT_ROOT / path

CONFIG = load_config()

if __name__ == "__main__":
    print("CONFIG OK")
    print(f"Project: {CONFIG['project']['name']}")
    print(f"Channel: {CONFIG['channel']['primary_niche']}")
    print(f"Market: {CONFIG['channel']['primary_market']}")
    print(f"Gemini models: {', '.join(CONFIG['ai']['preferred_models'])}")