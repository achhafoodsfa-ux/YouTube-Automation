import os
import json
from datetime import datetime
from pathlib import Path

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

QUEUE_FILE = os.path.join(
    PROJECT_ROOT,
    "research",
    "verified_story_research",
    "verified_story_research_queue.json"
)

EVIDENCE_FILE = os.path.join(
    PROJECT_ROOT,
    "research",
    "web_fact_verification",
    "web_evidence_database_v5.json"
)

OUTPUT_DIR = os.path.join(
    PROJECT_ROOT,
    "research",
    "final_story_selection"
)

OUTPUT_JSON = os.path.join(OUTPUT_DIR, "final_story_selection.json")
OUTPUT_TXT = os.path.join(OUTPUT_DIR, "final_story_selection_report.txt")

# Penalty thresholds for selection
MIN_REQUIRED_EVIDENCE = 2

# ============================================================
# MAIN ENGINE
# ============================================================
def run_final_selector():
    print("=" * 65)
    print("FINAL STORY SELECTION ENGINE V2 (DETERMINISTIC)")
    print("=" * 65)

    if not os.path.exists(QUEUE_FILE) or not os.path.exists(EVIDENCE_FILE):
        print(f"ERROR: Missing input files.\nQueue: {os.path.exists(QUEUE_FILE)}\nEvidence: {os.path.exists(EVIDENCE_FILE)}")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        queue_data = json.load(f).get("research_queue", [])
        
    with open(EVIDENCE_FILE, "r", encoding="utf-8") as f:
        evidence_data = json.load(f).get("evidence_database", [])

    # Map evidence by research_id for fast lookup
    evidence_map = {item["research_id"]: item for item in evidence_data}

    print(f"Loaded {len(queue_data)} stories from verification queue.")
    print(f"Loaded {len(evidence_map)} stories with web evidence.")

    scored_stories = []

    for idx, story in enumerate(queue_data):
        r_id = story.get("research_id")
        
        # Extract title safely
        raw_story = story.get("story", {})
        title = str(raw_story.get("normalized_title", raw_story.get("news_title", "Unknown Story")))
        
        # Get baseline verification score (invert the rank: Rank 1 = High Score)
        base_rank = story.get("verification_rank", 99)
        base_score = max(0, 100 - (base_rank * 2))
        
        # Get evidence density
        ev_item = evidence_map.get(r_id, {})
        evidence_count = ev_item.get("total_evidence_found", 0)
        
        # Calculate Final Selection Score
        # Weighting: 40% Base Rank, 60% Evidence Density (Capped at 15 sources)
        evidence_cap = min(evidence_count, 15)
        evidence_score = (evidence_cap / 15) * 100
        
        final_score = (base_score * 0.4) + (evidence_score * 0.6)
        
        # Penalties
        disqualified = False
        rejection_reason = None
        
        if evidence_count < MIN_REQUIRED_EVIDENCE:
            disqualified = True
            rejection_reason = f"Insufficient evidence ({evidence_count} sources found)"
            final_score = 0
            
        scored_stories.append({
            "research_id": r_id,
            "title": title,
            "verification_rank": base_rank,
            "evidence_count": evidence_count,
            "final_score": round(final_score, 2),
            "disqualified": disqualified,
            "rejection_reason": rejection_reason,
            "original_data": story,
            "top_evidence_urls": [e["url"] for e in ev_item.get("evidence", [])][:3]
        })

    # Sort by final score descending
    scored_stories.sort(key=lambda x: x["final_score"], reverse=True)
    
    # Pick the winner
    winner = None
    for s in scored_stories:
        if not s["disqualified"]:
            winner = s
            break
            
    # Generate Output
    output_data = {
        "generated_at": datetime.now().isoformat(),
        "total_evaluated": len(scored_stories),
        "selected_story": winner,
        "runner_ups": [s for s in scored_stories if not s["disqualified"] and s["research_id"] != (winner["research_id"] if winner else None)][:4],
        "disqualified_stories": [s for s in scored_stories if s["disqualified"]]
    }
    
    # Write JSON
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=4)
        
    # Write Report
    report = [
        "============================================================",
        "FINAL STORY SELECTION REPORT",
        f"Generated: {output_data['generated_at']}",
        "============================================================",
        ""
    ]
    
    if winner:
        report.extend([
            "WINNING STORY SELECTED FOR PRODUCTION:",
            f"Title: {winner['title']}",
            f"ID: {winner['research_id']}",
            f"Score: {winner['final_score']}/100",
            f"Evidence Backing: {winner['evidence_count']} independent sources",
            "Top Evidence URLs:"
        ])
        for url in winner["top_evidence_urls"]:
            report.append(f"  - {url}")
    else:
        report.append("CRITICAL: No stories met the minimum selection criteria!")
        
    report.extend(["", "------------------------------------------------------------", "RUNNER UPS:"])
    for r in output_data["runner_ups"]:
        report.append(f"- [{r['final_score']}] {r['title']} (Evidence: {r['evidence_count']})")
        
    report.extend(["", "------------------------------------------------------------", "DISQUALIFIED:"])
    for d in output_data["disqualified_stories"]:
        report.append(f"- {d['title']} -> Reason: {d['rejection_reason']}")

    with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
        f.write("\n".join(report))

    if winner:
        print(f"\nWINNER: {winner['title']}")
        print(f"SCORE:  {winner['final_score']}")
        print(f"SOURCES: {winner['evidence_count']}")
    
    print("\n" + "=" * 65)
    print(f"Selection saved to: {OUTPUT_JSON}")
    print("=" * 65)

if __name__ == "__main__":
    run_final_selector()