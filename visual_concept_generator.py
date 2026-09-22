import os
import json
import requests
import re
import time

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
INPUT_FILE = os.path.join(PROJECT_ROOT, "visuals", "shot_plan.json")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "visuals", "enriched_shot_plan.json")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.2"
BATCH_SIZE = 10
TIMEOUT_SECONDS = 180

# ============================================================
# MAIN ENGINE
# ============================================================
def generate_visual_concepts():
    print("=" * 65)
    print("VISUAL CONCEPT GENERATOR V2 (BATCHED FOR LOCAL CPU)")
    print("=" * 65)

    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: Shot plan not found at {INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    shots = manifest.get("shots", [])
    if not shots:
        print("ERROR: No shots found in manifest.")
        return

    print(f"Loaded {len(shots)} shots. Processing in batches of {BATCH_SIZE}...")
    
    enriched_shots = []

    # Process in chunks
    for i in range(0, len(shots), BATCH_SIZE):
        batch = shots[i:i + BATCH_SIZE]
        print(f"\nProcessing Batch {i//BATCH_SIZE + 1} (Shots {batch[0]['shot_number']} to {batch[-1]['shot_number']})...")
        
        # Build strict prompt
        prompt_text = "You are a YouTube video editor. For each narration snippet below, provide a short visual description and a 2-3 word stock footage search query.\n"
        prompt_text += "You MUST format your response EXACTLY like this for every shot, with no extra text:\n"
        prompt_text += "SHOT X | Visual: [description] | Query: [search query]\n\n"
        
        for shot in batch:
            prompt_text += f"Narrator (Shot {shot['shot_number']}): \"{shot['narration']}\"\n"
            
        payload = {
            "model": MODEL_NAME,
            "prompt": prompt_text,
            "stream": False,
            "options": {"temperature": 0.4, "top_p": 0.9} # Low temp for strict formatting
        }

        try:
            response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            
            ai_text = response.json().get("response", "")
            
            # Parse the text back into our shots
            for shot in batch:
                shot_num = shot['shot_number']
                # Look for matching line in AI output
                match = re.search(rf"SHOT {shot_num}\s*\|\s*Visual:\s*(.*?)\s*\|\s*Query:\s*(.*)", ai_text, re.IGNORECASE)
                
                if match:
                    shot["visual_idea"] = match.group(1).strip()
                    shot["search_query"] = match.group(2).strip()
                else:
                    # Fallback if AI messes up the format
                    shot["visual_idea"] = "Relevant futuristic tech b-roll"
                    shot["search_query"] = "AI technology"
                    
                enriched_shots.append(shot)
                
            time.sleep(2) # Give CPU a brief rest between batches
            
        except Exception as e:
            print(f"[!] Error processing batch: {e}")
            print("Applying fallback visuals for this batch...")
            for shot in batch:
                shot["visual_idea"] = "Relevant futuristic tech b-roll"
                shot["search_query"] = "AI technology"
                enriched_shots.append(shot)

    # Save enriched manifest
    manifest["shots"] = enriched_shots
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=4)

    print("\n" + "=" * 65)
    print(f"SUCCESS! Visual concepts generated for all {len(enriched_shots)} shots.")
    print(f"Saved to: {OUTPUT_FILE}")
    print("=" * 65)

if __name__ == "__main__":
    generate_visual_concepts()