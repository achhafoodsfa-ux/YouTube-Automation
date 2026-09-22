import os
import re

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

INPUT_FILE = os.path.join(PROJECT_ROOT, "scripts", "generated_script.txt")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "scripts", "clean_script.txt")

def clean_script():
    print("=" * 65)
    print("SCRIPT CLEANER V2")
    print("=" * 65)

    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: Could not find generated script at {INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        raw_text = f.read()

    # 1. Remove markdown bold/italics (**, __, *)
    clean_text = re.sub(r'[*_]{1,2}', '', raw_text)
    
    # 2. Remove markdown headers (#)
    clean_text = re.sub(r'#+\s*', '', clean_text)
    
    # 3. Remove stage directions in brackets or parentheses e.g. [Camera pans], (Pause)
    clean_text = re.sub(r'\[.*?\]', '', clean_text)
    clean_text = re.sub(r'\(.*?\)', '', clean_text)
    
    # 4. Remove speaker labels e.g. "Narrator:", "Voiceover:"
    clean_text = re.sub(r'^(Narrator|Voiceover|Host|Speaker)[^\w]*:\s*', '', clean_text, flags=re.IGNORECASE | re.MULTILINE)
    
    # 5. Clean up multiple empty lines and trailing spaces
    lines = clean_text.split('\n')
    cleaned_lines = [line.strip() for line in lines if line.strip() != '']
    
    final_text = '\n\n'.join(cleaned_lines)

    # Save the cleaned text
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(final_text)

    print(f"Original word count: {len(raw_text.split())}")
    print(f"Cleaned word count:  {len(final_text.split())}")
    print(f"\nSUCCESS! Clean script saved to:\n{OUTPUT_FILE}")
    print("=" * 65)

if __name__ == "__main__":
    clean_script()