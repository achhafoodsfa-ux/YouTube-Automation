import os
import json
import subprocess
import shutil

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

PLAN_FILE = os.path.join(PROJECT_ROOT, "visuals", "enriched_shot_plan.json")
VISUALS_DIR = os.path.join(PROJECT_ROOT, "visuals", "production")
VOICE_FILE = os.path.join(PROJECT_ROOT, "voice", "voiceover.mp3")
MUSIC_FILE = os.path.join(PROJECT_ROOT, "music", "background.mp3")

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
TEMP_DIR = os.path.join(OUTPUT_DIR, "temp_clips")
FINAL_VIDEO = os.path.join(OUTPUT_DIR, "final_youtube_video.mp4")

def assemble_video():
    print("=" * 65)
    print("VIDEO ASSEMBLER V3 (FFMPEG + BACKGROUND MUSIC MIXING)")
    print("=" * 65)

    if not os.path.exists(PLAN_FILE) or not os.path.exists(VOICE_FILE):
        print("ERROR: Missing plan or voice file.")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR, exist_ok=True)

    with open(PLAN_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    shots = manifest.get("shots", [])
    valid_clips = []

    print(f"Processing {len(shots)} unique shots to 1920x1080 @ 30fps...")

    for shot in shots:
        shot_num = shot["shot_number"]
        duration = shot.get("estimated_duration", 4.0)
        
        input_file = os.path.join(VISUALS_DIR, f"shot_{shot_num:03d}.mp4")
        temp_file = os.path.join(TEMP_DIR, f"std_shot_{shot_num:03d}.mp4")
        
        if not os.path.exists(input_file):
            if valid_clips:
                input_file = valid_clips[-1] # Fallback to last valid clip if missing
            else:
                continue

        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", input_file,
            "-t", str(duration),
            "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps=30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-an",
            temp_file
        ]
        
        try:
            subprocess.run(cmd, check=True)
            valid_clips.append(temp_file)
        except Exception as e:
            print(f"  [!] Failed shot {shot_num}: {e}")

    concat_list_path = os.path.join(TEMP_DIR, "concat_list.txt")
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for clip in valid_clips:
            f.write(f"file '{clip.replace(os.sep, '/')}'\n")

    print("\nStitching video clips and mixing voiceover with background music...")

    # Check if background music exists to decide audio filter graph
    has_music = os.path.exists(MUSIC_FILE)
    
    if has_music:
        print("-> Background music detected! Mixing audio tracks...")
        # Complex filter to combine voice (stream 1) and background music (stream 2 at low volume 0.08)
        concat_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", concat_list_path,
            "-i", VOICE_FILE,
            "-i", MUSIC_FILE,
            "-filter_complex", "[1:a]volume=1.0[a1];[2:a]volume=0.08[a2];[a1][a2]amix=inputs=2:duration=first[aout]",
            "-map", "0:v",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            FINAL_VIDEO
        ]
    else:
        print("-> No background music found in music/background.mp3. Rendering with voiceover only.")
        concat_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", concat_list_path,
            "-i", VOICE_FILE,
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            FINAL_VIDEO
        ]

    try:
        subprocess.run(concat_cmd, check=True)
        print("\n" + "=" * 65)
        print("SUCCESS! ADVANCED FINAL VIDEO RENDERED.")
        print(f"Location: {FINAL_VIDEO}")
        print("=" * 65)
    except Exception as e:
        print(f"\n[!] Final rendering failed: {e}")

if __name__ == "__main__":
    assemble_video()