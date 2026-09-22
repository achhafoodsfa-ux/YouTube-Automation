import os
import json
import re
from mutagen.mp3 import MP3

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

SCRIPT_FILE = os.path.join(PROJECT_ROOT, "scripts", "clean_script.txt")
VOICE_FILE = os.path.join(PROJECT_ROOT, "voice", "voiceover.mp3")

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "visuals")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "shot_plan.json")

TARGET_SHOT_DURATION = 4.0  # seconds
MIN_SHOT_DURATION = 2.5
MAX_SHOT_DURATION = 6.0

def generate_shot_plan():
    print("=" * 65)
    print("SHOT PLANNER V2 (AUDIO-SYNCED 3-5s PACING)")
    print("=" * 65)

    if not os.path.exists(SCRIPT_FILE) or not os.path.exists(VOICE_FILE):
        print(f"ERROR: Missing inputs.\nScript: {os.path.exists(SCRIPT_FILE)}\nVoice: {os.path.exists(VOICE_FILE)}")
        return

    # 1. Get total audio duration
    audio = MP3(VOICE_FILE)
    total_audio_seconds = audio.info.length

    # 2. Read clean text
    with open(SCRIPT_FILE, "r", encoding="utf-8") as f:
        text = f.read().replace('\n', ' ')

    # 3. Calculate global pacing
    words = text.split()
    total_words = len(words)
    
    if total_words == 0:
        print("ERROR: Script is empty.")
        return

    words_per_second = total_words / total_audio_seconds
    
    print(f"Total Audio Duration: {total_audio_seconds:.2f} seconds")
    print(f"Total Words: {total_words}")
    print(f"Average Pacing: {words_per_second:.2f} words/sec")

    # 4. Chunk text into 3-5 second shots respecting punctuation
    shots = []
    current_shot_words = []
    current_shot_word_count = 0
    shot_number = 1
    
    for word in words:
        current_shot_words.append(word)
        current_shot_word_count += 1
        
        current_duration = current_shot_word_count / words_per_second
        
        # Check if we hit a natural break point (comma, period, question mark)
        is_natural_break = bool(re.search(r'[.?!,;:]$', word))
        
        # Force break if we exceed MAX duration, or break nicely if over MIN duration and at punctuation
        force_break = current_duration >= MAX_SHOT_DURATION
        nice_break = (current_duration >= MIN_SHOT_DURATION) and is_natural_break
        
        if force_break or nice_break:
            shot_text = " ".join(current_shot_words)
            shots.append({
                "shot_number": shot_number,
                "narration": shot_text,
                "estimated_duration": round(current_duration, 2)
            })
            shot_number += 1
            current_shot_words = []
            current_shot_word_count = 0

    # Catch any remaining words
    if current_shot_words:
        shot_text = " ".join(current_shot_words)
        duration = len(current_shot_words) / words_per_second
        shots.append({
            "shot_number": shot_number,
            "narration": shot_text,
            "estimated_duration": round(duration, 2)
        })

    # 5. Output JSON
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    manifest = {
        "global_pacing": {
            "total_duration_sec": round(total_audio_seconds, 2),
            "total_words": total_words,
            "words_per_second": round(words_per_second, 2)
        },
        "total_shots": len(shots),
        "shots": shots
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=4)

    print(f"\nSUCCESS! Generated {len(shots)} fast-paced shots.")
    print(f"Saved shot plan to: {OUTPUT_FILE}")
    print("=" * 65)

if __name__ == "__main__":
    generate_shot_plan()