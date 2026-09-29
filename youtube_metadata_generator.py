import os
import json
import requests

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

SCRIPT_FILE = os.path.join(PROJECT_ROOT, "scripts", "clean_script.txt")
SELECTION_FILE = os.path.join(PROJECT_ROOT, "research", "final_story_selection", "final_story_selection.json")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "output", "youtube_publish_package.txt")
VISUAL_MANIFEST = os.path.join(PROJECT_ROOT, "visuals", "production", "source_manifest.json")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.2"
TIMEOUT_SECONDS = 180

def build_prompt(title, script_text):
    return f"""You are an elite YouTube growth strategist for an "AI & Future Technology" channel.
Based on the following verified story and script, generate the exact metadata needed to publish the video.

Original Story: {title}
Script Snippet: {script_text[:1000]}...

You MUST output exactly in this format, with no conversational text:

TITLE:
[Provide 1 highly engaging, click-worthy YouTube title. Max 60 characters. No clickbait, but high curiosity.]

DESCRIPTION:
[Provide a 3-paragraph SEO description summarizing the video. Include a call to action to subscribe.]

TAGS:
[Provide 15 comma-separated SEO tags relevant to the topic.]

THUMBNAIL IDEA:
[Provide a specific, high-contrast visual idea for the thumbnail. What should be on the left? What should be on the right? What should the text say?]
"""

def generate_metadata() -> int:
    print("=" * 65)
    print("YOUTUBE METADATA GENERATOR")
    print("=" * 65)

    if not os.path.exists(SCRIPT_FILE) or not os.path.exists(SELECTION_FILE):
        print("ERROR: Missing script or selection file.")
        return 1

    with open(SCRIPT_FILE, "r", encoding="utf-8") as f:
        script_text = f.read()

    with open(SELECTION_FILE, "r", encoding="utf-8") as f:
        selection = json.load(f)
        story_title = selection.get("selected_story", {}).get("title", "AI Technology")

    print("Analyzing script and generating SEO metadata...")
    
    payload = {
        "model": MODEL_NAME,
        "prompt": build_prompt(story_title, script_text),
        "stream": False,
        "options": {"temperature": 0.6}
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        
        metadata = response.json().get("response", "").strip()
        
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(metadata)
            f.write("\n\nVISUAL SOURCE CREDITS:\n")
            if os.path.exists(VISUAL_MANIFEST):
                with open(VISUAL_MANIFEST, "r", encoding="utf-8") as mf:
                    manifest = json.load(mf)
                photographers = sorted(
                    {
                        str(row.get("photographer", "")).strip()
                        for row in manifest.get("shots", [])
                        if str(row.get("photographer", "")).strip()
                    }
                )
                f.write("Visual footage sourced through the Pexels API.\n")
                f.write("Pexels: https://www.pexels.com/\n")
                if photographers:
                    f.write("Contributors used in this edit: " + ", ".join(photographers) + "\n")
                f.write("Source-level URLs are preserved in visuals/production/source_manifest.json.\n")
            else:
                f.write("No Pexels manifest found. Do not publish until visual credits are verified.\n")

        print("\nSUCCESS! Publishing package generated.")
        print(f"Saved to: {OUTPUT_FILE}")
        print("=" * 65)

    except Exception as e:
        print(f"\n[!] ERROR generating metadata: {e}")

if __name__ == "__main__":
    generate_metadata()