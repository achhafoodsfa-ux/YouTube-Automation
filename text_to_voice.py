import os
import asyncio
import edge_tts

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

INPUT_FILE = os.path.join(PROJECT_ROOT, "scripts", "clean_script.txt")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "voice")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "voiceover.mp3")

# Using AndrewNeural for a deep, engaging, premium documentary voice
VOICE_MODEL = "en-US-AndrewNeural" 
RATE = "+0%"
PITCH = "+0Hz"

async def generate_voice():
    print("=" * 65)
    print("VOICEOVER GENERATOR V3 (PREMIUM NEURAL VOICE)")
    print("=" * 65)

    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: Clean script not found at {INPUT_FILE}")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        text = f.read()

    if not text.strip():
        print("ERROR: Script is empty.")
        return
        
    print(f"Generating voiceover using high-end model: {VOICE_MODEL}...")

    try:
        communicate = edge_tts.Communicate(text, VOICE_MODEL, rate=RATE, pitch=PITCH)
        await communicate.save(OUTPUT_FILE)
        print(f"\nSUCCESS! Premium voice saved to: {OUTPUT_FILE}")
    except Exception as e:
        print(f"\n[!] ERROR generating voice: {e}")

if __name__ == "__main__":
    asyncio.run(generate_voice())