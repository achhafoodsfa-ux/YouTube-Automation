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

def selection_is_publishable(selection):
    selected = selection.get("selected_story") or {}
    return (
        selection.get("publish_allowed") is True
        and selection.get("selection_mode") != "DEMO_PREVIEW"
        and selected.get("publish_allowed") is not False
        and selected.get("selection_mode") != "DEMO_PREVIEW"
    )


def package_status(selection):
    if selection_is_publishable(selection):
        return "PACKAGE STATUS: PUBLISH-READY — passed the configured publication gate."
    return (
        "PACKAGE STATUS: DEMO PREVIEW ONLY — NOT APPROVED FOR PUBLICATION OR UPLOAD.\n"
        "The selected story has not passed the configured publication verification gate."
    )


def visual_credit_text(manifest):
    rows = manifest.get("shots", []) if isinstance(manifest, dict) else []
    if not isinstance(rows, list):
        rows = []
    sources = {str(row.get("source", "")).strip() for row in rows if isinstance(row, dict)}
    lines = []
    if "Pexels" in sources:
        lines.extend([
            "Stock footage sourced through the Pexels API.",
            "Pexels: https://www.pexels.com/",
        ])
        photographers = sorted({
            str(row.get("photographer", "")).strip()
            for row in rows
            if isinstance(row, dict)
            and str(row.get("source", "")).strip() == "Pexels"
            and str(row.get("photographer", "")).strip()
        })
        if photographers:
            lines.append("Pexels contributors used in this edit: " + ", ".join(photographers))
    if "Google Veo 3.1 Fast" in sources:
        lines.append("Some shots were generated with Google Veo 3.1 Fast; review applicable service terms before publication.")
    if "Original local motion graphic" in sources:
        lines.append("Some shots are original locally generated motion graphics.")
    if not lines:
        lines.append("No visual source records found. Do not publish until visual credits are verified.")
    lines.append("Per-shot source details are preserved in visuals/production/source_manifest.json.")
    return "\n".join(lines)


def build_prompt(title, script_text, publishable=True):
    mode_instruction = (
        "The story passed the publication gate. Use only factual claims supported by the script."
        if publishable
        else "This is a non-publishable demo preview. Make no factual claims beyond the narration, "
             "and do not imply the video is verified or approved for publication."
    )
    return f"""You are an elite YouTube growth strategist for an "AI & Future Technology" channel.
Based on the following story and script, generate accurate video metadata.
{mode_instruction}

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
        selected = selection.get("selected_story") or {}
        story_title = selected.get("title", "AI Technology")
    publishable = selection_is_publishable(selection)

    print("Analyzing script and generating SEO metadata...")
    
    payload = {
        "model": MODEL_NAME,
        "prompt": build_prompt(story_title, script_text, publishable),
        "stream": False,
        "options": {"temperature": 0.6}
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        
        metadata = response.json().get("response", "").strip()
        if not metadata:
            print("ERROR: Ollama returned empty metadata.")
            return 1
        
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(package_status(selection))
            f.write("\n\n")
            f.write(metadata)
            f.write("\n\nVISUAL SOURCE CREDITS:\n")
            if os.path.exists(VISUAL_MANIFEST):
                with open(VISUAL_MANIFEST, "r", encoding="utf-8") as mf:
                    manifest = json.load(mf)
                f.write(visual_credit_text(manifest) + "\n")
            else:
                f.write("No visual source manifest found. Do not publish until visual credits are verified.\n")

        print("\nSUCCESS! " + ("Publishing package generated." if publishable else "Demo preview package generated; publication remains blocked."))
        print(f"Saved to: {OUTPUT_FILE}")
        print("=" * 65)
        return 0

    except Exception as e:
        print(f"\n[!] ERROR generating metadata: {e}")
        return 1

if __name__ == "__main__":
    generate_metadata()
