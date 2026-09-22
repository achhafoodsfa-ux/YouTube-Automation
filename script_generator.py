import os
import json
import requests

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
# Since this script is in the root folder, the root is its own directory
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

SELECTION_FILE = os.path.join(
    PROJECT_ROOT,
    "research",
    "final_story_selection",
    "final_story_selection.json"
)

# We still output the text file to the scripts folder for the next stage
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "scripts")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "generated_script.txt")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.2"
# Increased timeout for CPU-based local generation
TIMEOUT_SECONDS = 300 

# ============================================================
# PROMPT ENGINEERING
# ============================================================
def build_prompt(story_title):
    return f"""You are a professional YouTube documentary scriptwriter for an "AI & Future Technology" channel.
Write an engaging, 800-word script about the following verified headline:

"{story_title}"

Follow these strict rules:
1. START IMMEDIATELY with a powerful, curiosity-driven hook. (Do not say "Welcome back to the channel").
2. Use simple, conversational English. Keep sentences short.
3. Structure: Hook -> The Problem -> The Core Concept -> Real World Impact -> Conclusion.
4. Focus on WHY humanoid robotics companies are valued at billions before they generate profit.
5. Do not write visual instructions, camera angles, or music cues. ONLY write the spoken narration.
6. Do not use asterisks, bolding, or markdown. Just plain text paragraphs.

Write the narration now:"""

# ============================================================
# MAIN ENGINE
# ============================================================
def generate_script():
    print("=" * 65)
    print("SCRIPT GENERATOR V2 (OPTIMIZED FOR LOCAL CPU)")
    print("=" * 65)

    if not os.path.exists(SELECTION_FILE):
        print(f"ERROR: Selection file not found at {SELECTION_FILE}")
        return

    # 1. Load the winning story
    with open(SELECTION_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    winner = data.get("selected_story")
    if not winner:
        print("ERROR: No selected story found in the JSON file.")
        return

    story_title = winner.get("title", "Unknown Robotics Topic")
    print(f"Target Story: {story_title}")
    print(f"Connecting to Ollama model: {MODEL_NAME}...\n(This may take 1-3 minutes on a CPU. Please wait...)")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    prompt = build_prompt(story_title)

    # 2. Call Ollama API
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "top_p": 0.9
        }
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        
        result_json = response.json()
        script_text = result_json.get("response", "").strip()
        
        if not script_text:
            print("ERROR: Ollama returned an empty response.")
            return

        # 3. Save the output
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(script_text)

        print(f"\nSUCCESS! Script generated successfully.")
        print(f"Word count: ~{len(script_text.split())} words")
        print(f"Saved to: {OUTPUT_FILE}")
        print("=" * 65)

    except requests.exceptions.Timeout:
        print("\n[!] TIMEOUT ERROR: Ollama took too long to respond.")
        print("    Your CPU might need more time. Try closing background apps or increasing TIMEOUT_SECONDS.")
    except requests.exceptions.ConnectionError:
        print("\n[!] CONNECTION ERROR: Is Ollama running? Open a terminal and run: ollama serve")
    except Exception as e:
        print(f"\n[!] UNEXPECTED ERROR: {e}")

if __name__ == "__main__":
    generate_script()