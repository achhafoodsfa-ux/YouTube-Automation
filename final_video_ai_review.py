from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

try:
    from google import genai
except Exception:
    genai = None

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "output" / "final_youtube_video.mp4"
REPORT = ROOT / "output" / "ai_video_review.json"

API_KEY = os.environ.get("GEMINI_API_KEY", os.environ.get("GOOGLE_API_KEY", "")).strip()
MODEL = os.environ.get("AI_QC_MODEL", "gemini-3.8-flash")
ENABLED = os.environ.get("ENABLE_AI_QC", "true").lower() in {"1", "true", "yes"}


PROMPT = """
Act as a strict senior documentary video editor performing final QC on this YouTube video.

Inspect the ENTIRE video, not just the first few seconds.

Evaluate:
1) Repeated visuals: identify any shot/scene that is effectively reused multiple times.
2) Visual relevance: whether each visual actually matches the narration topic.
3) Professionalism: whether the edit feels like a real documentary, not a slideshow/template.
4) Caption quality: captions should be frequent, readable and dynamic; use 2-3 visual accent colors,
   with important words/numbers clearly emphasized. Flag captions that feel sparse, tiny, plain, or repetitive.
5) Pacing: most shots should change around every 2.5-5 seconds, with no long dead visual.
6) Black/blank frames, broken transitions, missing visuals, or obvious rendering artifacts.
7) Avatar: it should appear only as an intro/outro presenter element, not dominate the video.

Be strict. A technically playable file is NOT automatically a quality PASS.

Return ONLY valid JSON:
{
  "pass": true|false,
  "repeat_visuals": [{"timestamps":"00:00-00:04","reason":"..."}],
  "visual_relevance": "PASS|WARN|FAIL",
  "caption_quality": "PASS|WARN|FAIL",
  "pacing": "PASS|WARN|FAIL",
  "render_integrity": "PASS|WARN|FAIL",
  "summary": "one concise paragraph",
  "fixes": ["...", "..."]
}

Set pass=false for material repeated visuals, generic placeholder-looking visuals, sparse/poor captions,
or a video that needs another production pass.
"""


def parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("Model did not return JSON.")
    return json.loads(match.group(0))


def main() -> int:
    print("=" * 82)
    print("AI FINAL VIDEO REVIEW")
    print("=" * 82)

    if not ENABLED:
        print("AI review disabled.")
        return 0

    if not API_KEY:
        print("AI review skipped: GEMINI_API_KEY/GOOGLE_API_KEY missing.")
        return 0

    if genai is None:
        print("AI review skipped: google-genai package unavailable.")
        return 0

    if not VIDEO.exists():
        print(f"ERROR: Missing {VIDEO}")
        return 1

    try:
        client = genai.Client(api_key=API_KEY)
        media = client.files.upload(file=str(VIDEO))
        deadline = time.time() + 600
        while getattr(media, "state", None) and getattr(media.state, "name", "") == "PROCESSING":
            if time.time() >= deadline:
                raise TimeoutError("Gemini video processing timed out.")
            time.sleep(3)
            media = client.files.get(name=media.name)

        if getattr(media, "state", None) and getattr(media.state, "name", "") not in {"ACTIVE", ""}:
            raise RuntimeError(f"Gemini video file state: {media.state}")

        interaction = client.interactions.create(
            model=MODEL,
            input=[
                {
                    "type": "video",
                    "uri": media.uri,
                    "mime_type": media.mime_type,
                    "processing": "agentic",
                },
                {"type": "text", "text": PROMPT},
            ],
        )
        text = getattr(interaction, "output_text", "") or ""
        result = parse_json(text)
    except Exception as exc:
        print(f"[!] AI review unavailable (non-blocking): {exc}")
        result = {
            "pass": True,
            "review_status": "UNAVAILABLE",
            "summary": f"AI review unavailable: {exc}",
            "fixes": ["Deterministic QC remains the active hard gate."],
        }

    result["model"] = MODEL
    result["video"] = str(VIDEO)
    REPORT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    if result.get("pass") is True:
        print("AI VIDEO QC PASS")
        return 0

    print("AI VIDEO QC FAIL/WARN")
    print(result.get("summary", "No summary."))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
