from __future__ import annotations

import json
import os
from datetime import datetime, timezone

SELECTION_FILE = "research/final_story_selection/final_story_selection.json"
MEMORY_DIR = "research/topic_memory"
MEMORY_FILE = os.path.join(MEMORY_DIR, "topic_memory.json")

def main():
    print("=" * 72)
    print("TOPIC MEMORY RESERVER v1.0")
    print("=" * 72)

    if not os.path.exists(SELECTION_FILE):
        print("ERROR: Final selection file missing.")
        return 1

    with open(SELECTION_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    selected = data.get("selected_story") or {}
    title = str(selected.get("title") or "").strip()
    if not title:
        print("No selected story. Nothing reserved.")
        return 0

    os.makedirs(MEMORY_DIR, exist_ok=True)
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                memory = json.load(f)
        except Exception:
            memory = {"records": []}
    else:
        memory = {"records": []}

    records = memory.setdefault("records", [])
    normalized = title.casefold()
    existing = next((r for r in records if str(r.get("title", "")).casefold() == normalized), None)

    record = {
        "title": title,
        "research_id": selected.get("research_id"),
        "status": "SELECTED",
        "reserved_at": datetime.now(timezone.utc).isoformat(),
        "reason": "Reserved immediately after passing the verification gate so an identical core story is not selected again."
    }

    if existing:
        existing.update(record)
    else:
        records.append(record)

    memory["updated_at"] = datetime.now(timezone.utc).isoformat()
    memory["policy"] = "A selected core story remains reserved until explicitly released or marked published."

    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=4, ensure_ascii=False)

    print("Reserved:", title)
    print("Memory:", MEMORY_FILE)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
