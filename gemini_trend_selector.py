import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

INPUT_DB = os.path.join(PROJECT_ROOT, "agent", "web_evidence_database_v5.json")
OUTPUT_SELECTION = os.path.join(PROJECT_ROOT, "research", "final_story_selection", "final_story_selection.json")
HISTORY_FILE = os.path.join(PROJECT_ROOT, "published_history.txt")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

def select_viral_story():
    print("=" * 80)
    print("GEMINI PRO TREND ANALYZER & MEMORY MANAGER")
    print("=" * 80)

    if not GEMINI_API_KEY:
        print("[!] ERROR: GEMINI_API_KEY is missing in .env")
        return

    # 1. Load History (Memory)
    published_topics = ""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            published_topics = f.read()

    # 2. Load Fresh News Data
    if not os.path.exists(INPUT_DB):
        print(f"[!] ERROR: Fresh news database not found at {INPUT_DB}")
        return

    with open(INPUT_DB, "r", encoding="utf-8") as f:
        data = json.load(f)
        stories = data.get("verified_stories", [])

    if not stories:
        print("[!] No stories found in database.")
        return

    # Prepare data for Gemini
    story_list = ""
    for i, s in enumerate(stories[:20]): # Top 20 fresh stories
        story_list += f"\nID: {i} | Title: {s['title']} | Summary: {s['summary'][:200]}..."

    # 3. Prompt Gemini Pro
    genai.configure(api_key=GEMINI_API_KEY)
    
    # FIXED: Replaced 'gemini-1.5-pro' with 'gemini-pro' for maximum API stability
    model = genai.GenerativeModel('gemini-pro') 

    prompt = f"""
    You are an elite YouTube Strategist for an "AI & Future Tech" channel.
    Your job is to select the SINGLE MOST VIRAL topic from today's news.

    Rules:
    1. DO NOT select anything related to these previously published topics:
    {published_topics if published_topics.strip() else "None yet."}
    
    2. Analyze the following fresh news stories and pick the ONE that has the highest YouTube demand, highest click-through-rate potential, and is most engaging for a tech audience.

    Fresh Stories:
    {story_list}

    Return ONLY a raw JSON object with no markdown formatting, no backticks, and no conversational text. Use this exact structure:
    {{
        "selected_id": 0,
        "reason": "Why this will go viral on YouTube right now"
    }}
    """

    print("Analyzing YouTube demand and cross-referencing memory with Gemini Pro...")
    
    try:
        response = model.generate_content(prompt)
        
        # Aggressive JSON cleaning to prevent parsing errors
        result_text = response.text.replace("```json", "").replace("```", "").strip()
        result_json = json.loads(result_text)
        
        selected_id = int(result_json.get("selected_id", 0))
        
        # Fallback if ID is out of range
        if selected_id >= len(stories) or selected_id < 0:
            selected_id = 0
            
        selected_story = stories[selected_id]
        
        print(f"\n=> GEMINI SELECTED: {selected_story['title']}")
        print(f"=> VIRAL REASON: {result_json.get('reason')}")

        os.makedirs(os.path.dirname(OUTPUT_SELECTION), exist_ok=True)
        with open(OUTPUT_SELECTION, "w", encoding="utf-8") as f:
            json.dump({"selected_story": selected_story}, f, indent=4)

        # Log it to history so it never gets picked again
        with open(HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(f"- {selected_story['title']}\n")

    except json.JSONDecodeError as e:
        print(f"[!] JSON Parsing Error. Gemini output was not clean JSON: {response.text}")
    except Exception as e:
        print(f"[!] Gemini AI Error: {e}")

if __name__ == "__main__":
    select_viral_story()