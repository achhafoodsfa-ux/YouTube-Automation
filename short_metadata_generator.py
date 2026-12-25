"""Multi-platform metadata packager for verified short-form 9:16 videos."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SELECTION_FILE = ROOT / "research" / "final_story_selection" / "final_story_selection.json"
SCRIPT_FILE = ROOT / "output" / "shorts" / "short_script.txt"
OUT_PACKAGE = ROOT / "output" / "shorts" / "publish_package.json"


def _truncate(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 3)].rstrip() + "..."


def is_publishable_selection(selection: dict) -> bool:
    return (
        isinstance(selection, dict)
        and selection.get("production_ready") is True
        and str(selection.get("selection_mode", "")).upper() == "VERIFIED"
    )


def build_multiplatform_package(selection: dict, script_text: str, *, master_video: str = "output/shorts/short_master_9x16.mp4") -> dict:
    story = selection.get("selected_story") or {}
    title = str(story.get("title") or "New AI Development").strip()
    summary = _truncate(script_text, 240)
    hashtags = ["#AI", "#AINews", "#ArtificialIntelligence", "#AITools", "#TechUpdate"]
    tag_line = " ".join(hashtags)
    publish_ready = is_publishable_selection(selection)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "version": "1.0",
        "publish_ready": publish_ready,
        "selection_mode": selection.get("selection_mode", "UNKNOWN"),
        "research_id": story.get("research_id"),
        "master_video": master_video,
        "platforms": {
            "youtube_shorts": {
                "title": _truncate(f"{title} #Shorts", 95),
                "description": f"{summary}\n\nWhat is new, what it does, and how you can use it.\n\n{tag_line} #Shorts",
                "tags": ["AI", "AI news", "AI tools", "new AI developments", "AI explainer"],
                "privacy_default": "private",
            },
            "instagram_reels": {
                "caption": f"{_truncate(title, 110)}\n\n{summary}\n\n{tag_line}",
                "share_to_feed": True,
            },
            "tiktok": {
                "title": _truncate(title, 140),
                "description": f"{summary} {tag_line}",
                "privacy_default": "SELF_ONLY",
            },
            "facebook_reels": {
                "description": f"{_truncate(title, 120)}\n\n{summary}\n\n{tag_line}",
            },
        },
    }


def main() -> int:
    if not SELECTION_FILE.exists() or not SCRIPT_FILE.exists():
        print("ERROR: Missing selection or short script for metadata packaging.")
        return 1
    selection = json.loads(SELECTION_FILE.read_text(encoding="utf-8"))
    script_text = SCRIPT_FILE.read_text(encoding="utf-8")
    package = build_multiplatform_package(selection, script_text)
    OUT_PACKAGE.parent.mkdir(parents=True, exist_ok=True)
    OUT_PACKAGE.write_text(json.dumps(package, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SHORT METADATA OK (publish_ready={package['publish_ready']}): {OUT_PACKAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
