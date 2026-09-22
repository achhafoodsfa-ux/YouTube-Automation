import os
import json
import time
from datetime import datetime, timezone
from googleapiclient.discovery import build
from google import genai
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

INPUT_DB = os.path.join(PROJECT_ROOT, "agent", "web_evidence_database_v5.json")
OUTPUT_SELECTION = os.path.join(PROJECT_ROOT, "research", "final_story_selection", "final_story_selection.json")
HISTORY_FILE = os.path.join(PROJECT_ROOT, "published_history.txt")

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

def get_view_velocity(youtube, query):
    try:
        search_response = youtube.search().list(
            q=query, part="id", type="video", regionCode="US",
            relevanceLanguage="en", order="viewCount",
            publishedAfter="2023-01-01T00:00:00Z", maxResults=3
        ).execute()

        video_ids = [item["id"]["videoId"] for item in search_response.get("items", [])]
        if not video_ids:
            return 0

        stats_response = youtube.videos().list(id=",".join(video_ids), part="statistics,snippet").execute()

        total_velocity = 0
        valid_videos = 0

        for item in stats_response.get("items", []):
            views = int(item["statistics"].get("viewCount", 0))
            published_at = datetime.strptime(item["snippet"]["publishedAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            hours_alive = max(1, (datetime.now(timezone.utc) - published_at).total_seconds() / 3600)
            
            velocity = views / hours_alive
            total_velocity += velocity
            valid_videos += 1

        return total_velocity / valid_videos if valid_videos > 0 else 0
    except Exception as e:
        print(f"  [!] YouTube API Error on query '{query}': {e}")
        return 0

def rank_and_select_story():
    print("=" * 80)
    print("YOUTUBE DATA RANKER & GEMINI 1.5 FLASH SELECTOR (USA MARKET)")
    print("=" * 80)

    if not YOUTUBE_API_KEY or not GEMINI_API_KEY:
        print("[CRITICAL] Missing YOUTUBE_API_KEY or GEMINI_API_KEY in .env")
        return

    published_topics = ""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            published_topics = f.read()

    with open(INPUT_DB, "r", encoding="utf-8") as f:
        stories = json.load(f).get("verified_stories", [])

    youtube = build("youtube", "v3", developerKey=YOUTUBE_API_KEY)
    print("Calculating View Velocity (Views/Hour) for USA Market...")
    
    scored_stories = []
    for i, s in enumerate(stories[:5]):
        print(f"Testing Topic: {s['title'][:50]}...")
        search_query = f"{s['source_niche']} {s['title'][:30]}"
        velocity = get_view_velocity(youtube, search_query)
        scored_stories.append({
            "id": i, "title": s['title'], "summary": s['summary'], "view_velocity_score": round(velocity, 2)
        })
        time.sleep(1)

    scored_stories = sorted(scored_stories, key=lambda x: x["view_velocity_score"], reverse=True)

    print("\n--- FINAL DATA RANKING ---")
    for s in scored_stories:
        print(f"Score: {s['view_velocity_score']} VPH | Title: {s['title'][:50]}")

    print("\nCross-referencing scores with Memory via Gemini 1.5 Flash...")
    
    prompt = f"""
    You are an elite YouTube Strategist. I have pulled the mathematical "View Velocity" (Views per Hour) for today's tech news in the USA market.
    Rule 1: NEVER select a topic similar to these previously published ones:
    {published_topics if published_topics.strip() else "None yet."}
    Rule 2: Select the story with the highest 'view_velocity_score' unless it violates Rule 1.
    Ranked Stories Data:
    {json.dumps(scored_stories, indent=2)}
    Return ONLY a raw JSON object (no markdown formatting):
    {{
        "selected_id": 0,
        "reason": "[Explain why based on the view velocity and USA market trend]"
    }}
    """

    try:
        # NEW GENAI SDK SYNTAX
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt,
        )
        
        result_text = response.text.replace("```json", "").replace("```", "").strip()
        result_json = json.loads(result_text)
        
        selected_id = int(result_json.get("selected_id", scored_stories[0]['id']))
        if selected_id >= len(stories):
            selected_id = 0
            
        selected_story = stories[selected_id]
        
        print(f"\n=> WINNING TOPIC: {selected_story['title']}")
        print(f"=> REASON: {result_json.get('reason')}")

        os.makedirs(os.path.dirname(OUTPUT_SELECTION), exist_ok=True)
        with open(OUTPUT_SELECTION, "w", encoding="utf-8") as f:
            json.dump({"selected_story": selected_story}, f, indent=4)

        with open(HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(f"- {selected_story['title']}\n")

    except Exception as e:
        print(f"[!] Engine Error: {e}. Defaulting to mathematically highest ranked story.")
        selected_story = stories[scored_stories[0]['id']]
        os.makedirs(os.path.dirname(OUTPUT_SELECTION), exist_ok=True)
        with open(OUTPUT_SELECTION, "w", encoding="utf-8") as f:
            json.dump({"selected_story": selected_story}, f, indent=4)

if __name__ == "__main__":
    rank_and_select_story()