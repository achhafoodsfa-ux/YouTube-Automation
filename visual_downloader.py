import os
import json
import time
import shutil
import requests
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

INPUT_FILE = os.path.join(PROJECT_ROOT, "visuals", "enriched_shot_plan.json")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "visuals", "production")
API_KEY = os.environ.get("PEXELS_API_KEY")
SEARCH_URL = "https://api.pexels.com/videos/search"

def download_visuals():
    print("=" * 80)
    print("VISUAL DOWNLOADER V4 (STRICT 0% REPETITION & AUTO-CLEANUP)")
    print("=" * 80)

    if not API_KEY or API_KEY == "YOUR_KEY_HERE":
        print("ERROR: Invalid PEXELS_API_KEY.")
        return

    # CRITICAL FIX: Wipe the production folder completely before starting
    if os.path.exists(OUTPUT_DIR):
        print("Cleaning up old video clips to prevent blending...")
        shutil.rmtree(OUTPUT_DIR)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    shots = manifest.get("shots", [])
    headers = {"Authorization": API_KEY}
    
    global_used_ids = set() # This memory ensures NO clip is used twice in the same video
    success_count = 0
    fail_count = 0
    
    # Smart fallbacks if the main query runs out of unique videos
    fallback_queries = ["abstract technology", "data stream", "futuristic tech", "digital network", "AI matrix"]

    for shot in shots:
        shot_num = shot["shot_number"]
        original_query = shot.get("search_query", "technology").replace('"', '')
        file_path = os.path.join(OUTPUT_DIR, f"shot_{shot_num:03d}.mp4")

        # Create a list of queries to try: [Original] + [Fallbacks]
        queries_to_try = [original_query] + fallback_queries
        video_downloaded = False

        for current_query in queries_to_try:
            if video_downloaded:
                break
                
            print(f"[Shot {shot_num:03d}] Searching: '{current_query}'...")
            
            try:
                resp = requests.get(SEARCH_URL, headers=headers, params={"query": current_query, "per_page": 15, "orientation": "landscape"}, timeout=10)
                if resp.status_code != 200:
                    continue
                
                videos = resp.json().get("videos", [])
                
                # Strict uniqueness check
                for v in videos:
                    vid_id = str(v["id"])
                    if vid_id not in global_used_ids:
                        # Found a unique video!
                        video_files = v.get("video_files", [])
                        target_file = next((vf for vf in video_files if vf.get("quality") == "hd" and vf.get("width") >= 1280), None)
                        
                        if not target_file and video_files:
                            target_file = video_files[0] # Fallback to any quality if HD is missing
                            
                        if target_file:
                            print(f"  -> Downloading Unique ID: {vid_id}...")
                            download_link = target_file.get("link")
                            
                            vid_resp = requests.get(download_link, stream=True, timeout=20)
                            with open(file_path, 'wb') as f:
                                for chunk in vid_resp.iter_content(chunk_size=8192):
                                    f.write(chunk)
                                    
                            global_used_ids.add(vid_id)
                            success_count += 1
                            video_downloaded = True
                            break # Break out of video loop
                            
                time.sleep(1) # Polite API delay
                
            except Exception as e:
                print(f"  [!] Error during search: {e}")

        if not video_downloaded:
            print(f"  [!] CRITICAL: Failed to find ANY unique video for Shot {shot_num}. Will fallback in assembler.")
            fail_count += 1

    print("\n" + "=" * 80)
    print(f"DOWNLOAD COMPLETE. {success_count}/{len(shots)} Unique Shots Acquired.")
    print("=" * 80)

if __name__ == "__main__":
    download_visuals()