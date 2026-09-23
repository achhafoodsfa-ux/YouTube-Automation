from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher

INPUT_FILE = "research/topic_signals/topic_signal_candidates.json"
OUTPUT_DIR = "research/topic_memory"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "topic_memory_filtered_candidates.json")
MEMORY_FILE = os.path.join(OUTPUT_DIR, "topic_memory.json")
HISTORY_FILE = "published_history.txt"
SELECTION_FILE = "research/final_story_selection/final_story_selection.json"

STOPWORDS = {
    "the","and","for","with","from","that","this","are","was","were","has","have",
    "into","about","after","new","how","why","what","you","your","its","will",
    "can","more","than","over","their","they","could","would","latest","company",
    "companies","business","startup","startups"
}

EVENT_GROUPS = {
    "funding": {"funding","funded","raised","raises","investment","investor","series"},
    "launch": {"launch","launches","launched","release","released","introduces","unveils","announces","announced"},
    "acquisition": {"acquisition","acquired","acquire","buys","bought"},
    "partnership": {"partnership","partner","partners","deal","agreement"},
    "valuation": {"valuation","valued"},
    "revenue": {"revenue","profit","earnings","sales"},
    "regulation": {"regulation","regulatory","policy","law","fcc","government"},
    "hiring": {"hire","hiring","appointed","appoints","joins"},
}

def clean_title(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value or "").strip()).lower()
    return value

def tokens(title: str) -> set[str]:
    raw = re.findall(r"[a-z0-9]+", clean_title(title))
    return {x for x in raw if len(x) >= 3 and x not in STOPWORDS}

def event_groups(title: str) -> set[str]:
    t = tokens(title)
    return {group for group, words in EVENT_GROUPS.items() if t & words}

def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, clean_title(a), clean_title(b)).ratio()

def topic_distance(a: str, b: str) -> tuple[float, set[str], set[str]]:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0, ta, tb
    return len(ta & tb) / max(1, len(ta | tb)), ta, tb

def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def load_history_titles():
    titles = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    titles.append(line)
    return titles

def load_reserved_titles():
    titles = []
    data = load_json(MEMORY_FILE, {"records": []})
    for item in data.get("records", []):
        if item.get("status") in {"SELECTED", "PRODUCING", "PUBLISHED"}:
            title = item.get("title", "")
            if title:
                titles.append(title)
    selection = load_json(SELECTION_FILE, {})
    selected = (selection.get("selected_story") or {}).get("title", "")
    if selected:
        titles.append(selected)
    return titles

def duplicate_reason(candidate: str, prior: str):
    if clean_title(candidate) == clean_title(prior):
        return "EXACT_DUPLICATE"
    seq = similarity(candidate, prior)
    jaccard, ta, tb = topic_distance(candidate, prior)
    shared_events = event_groups(candidate) & event_groups(prior)
    if seq >= 0.82 or jaccard >= 0.72:
        return "NEAR_DUPLICATE"
    if shared_events and jaccard >= 0.50 and len(ta & tb) >= 3:
        return "SAME_CORE_EVENT"
    return None

def main():
    print("=" * 72)
    print("TOPIC MEMORY ENGINE v1.0")
    print("=" * 72)
    if not os.path.exists(INPUT_FILE):
        print("ERROR: topic signal file missing:", INPUT_FILE)
        return 1
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    data = load_json(INPUT_FILE, {"topics": []})
    candidates = data.get("topics", [])
    prior_titles = []
    seen = set()
    for title in load_history_titles() + load_reserved_titles():
        key = clean_title(title)
        if key and key not in seen:
            seen.add(key)
            prior_titles.append(title)
    filtered, rejected = [], []
    for item in candidates:
        title = item.get("topic_title", "")
        matched = None
        for prior in prior_titles:
            reason = duplicate_reason(title, prior)
            if reason:
                matched = {"reason": reason, "matched_title": prior}
                break
        if matched:
            rejected.append({
                "topic_title": title,
                "reason": matched["reason"],
                "matched_title": matched["matched_title"]
            })
        else:
            filtered.append(item)
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_candidates": len(candidates),
        "historical_topics_checked": len(prior_titles),
        "accepted_topics": len(filtered),
        "rejected_duplicates": len(rejected),
        "topics": filtered,
        "rejected": rejected
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=4, ensure_ascii=False)
    if not os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "records": [],
                "policy": "A published or reserved core story is not reused unless a genuinely new event is identified."
            }, f, indent=4)
    print("Candidate topics:", len(candidates))
    print("Historical/reserved topics:", len(prior_titles))
    print("Accepted:", len(filtered))
    print("Rejected duplicates:", len(rejected))
    print("Output:", OUTPUT_FILE)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
