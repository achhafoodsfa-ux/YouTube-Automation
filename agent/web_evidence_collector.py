import os
import json
import random
import urllib.parse
import feedparser
import time

# ============================================================
# CONFIGURATION
# ============================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
OUTPUT_DB = os.path.join(SCRIPT_DIR, "web_evidence_database_v5.json")

# THE DYNAMIC SUB-NICHE MATRIX
# Agent will randomly pick 3 of these every time it runs to ensure 100% fresh variety
NICHES = [
    "AI in Automotive and Autonomous Cars",
    "Humanoid Robotics and Automation",
    "Future of Artificial Intelligence and AGI",
    "AI in Healthcare and Medical Breakthroughs",
    "AI Startups and Venture Capital Funding",
    "AI in Cybersecurity and Military Warfare",
    "AI Impact on Jobs and Global Economy",
    "AI in Space Exploration and Science",
    "Generative AI Tools and Updates",
    "AI Hardware, Microchips and Quantum Computing"
]

def fetch_news():
    print("=" * 80)
    print("WEB EVIDENCE COLLECTOR V6 (MULTI-NICHE DYNAMIC SEARCH)")
    print("=" * 80)

    # 1. Randomly select 3 sub-niches for this production run
    selected_niches = random.sample(NICHES, 3)
    print("Selected Sub-Niches for today's video:")
    for n in selected_niches:
        print(f" -> {n}")

    all_stories = []

    # 2. Fetch live data for each selected niche
    for niche in selected_niches:
        print(f"\nFetching live news for: '{niche}'...")
        # Format query for Google News RSS
        query = urllib.parse.quote(niche)
        rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
        
        try:
            feed = feedparser.parse(rss_url)
            
            # Grab top 10 most relevant stories from this specific niche
            for entry in feed.entries[:10]:
                all_stories.append({
                    "title": entry.title,
                    "summary": entry.description if hasattr(entry, 'description') else "",
                    "link": entry.link,
                    "published": entry.published if hasattr(entry, 'published') else "",
                    "source_niche": niche
                })
            time.sleep(1) # Polite delay to avoid IP blocks
        except Exception as e:
            print(f"  [!] Failed to fetch data for {niche}: {e}")

    if not all_stories:
        print("[CRITICAL FAILURE] Could not fetch any stories from Google News.")
        return

    # 3. Shuffle the combined stories so Gemini gets a mixed variety
    random.shuffle(all_stories)

    # 4. Save to Database for Gemini to Analyze
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    with open(OUTPUT_DB, "w", encoding="utf-8") as f:
        json.dump({"verified_stories": all_stories}, f, indent=4)

    print("\n" + "=" * 80)
    print(f"SUCCESS! Collected {len(all_stories)} fresh stories across {len(selected_niches)} niches.")
    print(f"Saved to: {OUTPUT_DB}")
    print("=" * 80)

if __name__ == "__main__":
    fetch_news()