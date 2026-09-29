from __future__ import annotations

import json
import os
import re
import time

import requests

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
INPUT_FILE = os.path.join(PROJECT_ROOT, "visuals", "shot_plan.json")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "visuals", "enriched_shot_plan.json")

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
MODEL_NAME = os.environ.get("OLLAMA_MODEL", "llama3.2")
BATCH_SIZE = 8
TIMEOUT_SECONDS = int(os.environ.get("OLLAMA_TIMEOUT", "180"))


def clean_query(value: str) -> str:
    value = re.sub(r"[\"'|]+", " ", str(value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    return value[:90]


def generate_batch(batch: list[dict], previous_queries: list[str]) -> str:
    prompt = """
You are the visual director for a premium faceless documentary YouTube channel.

For every narration shot, design a REAL, visually interesting 2-6 second visual.
Default to LIVE-ACTION STOCK VIDEO. Think like a documentary editor, not a slide designer.

Rules:
- Prefer physical scenes: people, offices, laptops, factories, city streets, laboratories,
  warehouses, meetings, typing, phones, screens, servers, robots, money, newspapers, etc.
- Do NOT ask for generic "technology", "AI", "futuristic", "abstract", "animation", "background",
  "graphic", or "business" alone.
- Search queries must be 4-7 concrete words describing an actual filmable scene.
- Never repeat the same visual concept across nearby shots.
- Do not invent fake news headlines or fake company screenshots as the visual itself.
- For company-specific claims, use realistic documentary b-roll unless an official asset is available.
- Use MOTION_GRAPHIC only when a factual number/timeline/chart cannot be shown naturally with stock.
- Never use the same search query for two shots in this batch.
- Keep the camera direction useful: close-up, wide shot, over-the-shoulder, handheld, tracking,
  desk-level, newsroom, server room, etc.

Output EXACTLY one line per shot:
SHOT X | Type: STOCK_VIDEO or MOTION_GRAPHIC | Visual: ... | Query: ...

Existing queries to avoid:
""" + "\n".join(f"- {q}" for q in previous_queries[-30:])

    for shot in batch:
        prompt += f'\nNarration for SHOT {shot["shot_number"]}: "{shot["narration"]}"\n'

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.55, "top_p": 0.9},
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json().get("response", "")


def parse_line(ai_text: str, shot_number: int) -> tuple[str, str, str] | None:
    pattern = (
        rf"SHOT\s+{shot_number}\s*\|\s*"
        r"Type:\s*(STOCK_VIDEO|MOTION_GRAPHIC)\s*\|\s*"
        r"Visual:\s*(.*?)\s*\|\s*Query:\s*(.+)$"
    )
    match = re.search(pattern, ai_text, re.IGNORECASE | re.MULTILINE)
    if not match:
        return None
    return (
        match.group(1).upper(),
        re.sub(r"\s+", " ", match.group(2)).strip(),
        clean_query(match.group(3)),
    )


def fallback_concept(shot: dict) -> tuple[str, str, str]:
    narration = str(shot.get("narration", "")).lower()
    if any(k in narration for k in ("funding", "valuation", "million", "billion", "revenue", "growth")):
        return (
            "MOTION_GRAPHIC",
            "Clean documentary data visualization that makes the financial change easy to understand",
            "financial growth chart close up",
        )
    return (
        "STOCK_VIDEO",
        "Relevant live-action documentary b-roll showing the people, place, device, or activity being discussed",
        "documentary office technology close up",
    )


def generate_visual_concepts() -> int:
    print("=" * 72)
    print("VISUAL DIRECTOR V3 (REAL STOCK-FIRST, DIVERSE SEARCH QUERIES)")
    print("=" * 72)

    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: Shot plan not found: {INPUT_FILE}")
        return 1

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    shots = manifest.get("shots", [])
    if not shots:
        print("ERROR: No shots found.")
        return 1

    enriched: list[dict] = []
    previous_queries: list[str] = []

    for start in range(0, len(shots), BATCH_SIZE):
        batch = shots[start:start + BATCH_SIZE]
        print(f"Batch {start // BATCH_SIZE + 1}: shots {batch[0]['shot_number']}-{batch[-1]['shot_number']}")
        try:
            ai_text = generate_batch(batch, previous_queries)
        except Exception as exc:
            print(f"[!] Visual director failed: {exc}")
            ai_text = ""

        for shot in batch:
            parsed = parse_line(ai_text, int(shot["shot_number"]))
            if parsed:
                asset_type, visual_idea, query = parsed
            else:
                asset_type, visual_idea, query = fallback_concept(shot)

            if len(query.split()) < 4:
                asset_type, visual_idea, query = fallback_concept(shot)

            shot["asset_type"] = asset_type
            shot["visual_idea"] = visual_idea
            shot["search_query"] = query
            shot["ai_video_candidate"] = bool(
                any(
                    token in f"{visual_idea} {query}".lower()
                    for token in (
                        "robot", "server room", "laboratory", "newsroom",
                        "human machine", "developer", "warehouse", "factory"
                    )
                )
            )
            enriched.append(shot)
            previous_queries.append(query)

        time.sleep(1.0)

    manifest["shots"] = enriched
    manifest["visual_director_version"] = "3.0"
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"SUCCESS: visual concepts generated for {len(enriched)} shots")
    return 0


if __name__ == "__main__":
    raise SystemExit(generate_visual_concepts())
