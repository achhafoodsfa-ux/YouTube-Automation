"""Independent short-form script generator (9:16, 35-55 seconds).

Always reads strictly from a verified final_story_selection.json dossier.
Structure: Hook -> What is new -> What it does -> Practical use case -> CTA.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "agent" / "system_config.json"
SELECTION_FILE = ROOT / "research" / "final_story_selection" / "final_story_selection.json"
OUT_DIR = ROOT / "output" / "shorts"
OUT_SCRIPT = OUT_DIR / "short_script.txt"
OUT_META = OUT_DIR / "short_script_meta.json"


def _load_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text or ""))


def validate_selection_for_short(selection: dict, *, allow_demo: bool = False) -> tuple[bool, str]:
    if not selection or not isinstance(selection, dict):
        return False, "Missing or invalid final_story_selection.json."
    if selection.get("production_ready") is not True:
        return False, "Story selection is not production_ready."
    mode = str(selection.get("selection_mode", "")).upper()
    if mode == "DEMO_PREVIEW" and not allow_demo:
        return False, "DEMO_PREVIEW selection is blocked for short-form production."
    if mode not in {"VERIFIED", "DEMO_PREVIEW"}:
        return False, f"Unsupported selection_mode: {mode or 'MISSING'}"
    story = selection.get("selected_story") or {}
    if not str(story.get("title", "")).strip():
        return False, "Selected story is missing a title."
    verified_facts = (story.get("evidence") or {}).get("verified_facts") or []
    if len(verified_facts) < 1:
        return False, "Selected story has zero verified facts."
    return True, "OK"


def build_short_prompt(title: str, verified_facts: list[str], *, min_words: int = 100, max_words: int = 165) -> str:
    facts_block = "\n".join(f"- {fact}" for fact in verified_facts[:8])
    return (
        "You are a concise AI news explainer for YouTube Shorts, Instagram Reels, TikTok, and Facebook Reels.\n"
        f"Write ONE original spoken narration between {min_words} and {max_words} words (35-55 seconds).\n"
        "Strict structure:\n"
        "1. Hook (first sentence: stop the scroll with the specific new AI development).\n"
        "2. What is new.\n"
        "3. What it does.\n"
        "4. What people can actually use it for today.\n"
        "5. Brief CTA to follow for daily practical AI updates.\n"
        "Rules: Plain text only, no markdown, no brackets, no speaker labels. "
        "Use ONLY facts supported by the verified evidence below. Never invent numbers or quotes.\n\n"
        f"STORY: {title}\n"
        f"VERIFIED FACTS:\n{facts_block}\n"
    )


def build_deterministic_short_script(title: str, verified_facts: list[str]) -> str:
    """Grounded fallback builder using only verified facts when LLM APIs are offline."""
    clean_title = re.sub(r"\s+", " ", title).strip().rstrip(".")
    facts = [re.sub(r"\s+", " ", str(f)).strip().rstrip(".") for f in verified_facts if str(f).strip()]
    if not facts:
        return ""

    parts = [
        f"Here is what just changed in AI: {clean_title}.",
        f"What is new is straightforward. {facts[0]}.",
    ]
    if len(facts) >= 2:
        parts.append(f"In practice, here is what it does: {facts[1]}.")
    if len(facts) >= 3:
        parts.append(f"Another confirmed detail matters for real-world use: {facts[2]}.")
    parts.append(
        "What can you actually use this for? Follow the confirmed capabilities, test it on a concrete daily workflow, "
        "and skip the hype until results hold up in your own work. "
        "Follow for clear, fact-checked updates on new AI developments you can actually use."
    )
    return " ".join(parts)


def generate_short_script_text(title: str, verified_facts: list[str], *, min_words: int = 100, max_words: int = 165) -> tuple[str, str]:
    """Try shared Gemini client first (if key present), else grounded deterministic fallback."""
    prompt = build_short_prompt(title, verified_facts, min_words=min_words, max_words=max_words)
    if os.environ.get("GEMINI_API_KEY", "").strip():
        try:
            from agent.gemini_client import generate

            raw = generate(prompt)
            cleaned = re.sub(r"[*_#`]+", "", raw)
            cleaned = re.sub(r"\[[^\]]*\]", "", cleaned)
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            wc = word_count(cleaned)
            if min_words <= wc <= max_words:
                return cleaned, "gemini"
        except Exception as exc:
            print(f"[!] Gemini short script fallback unavailable: {exc}")

    text = build_deterministic_short_script(title, verified_facts)
    return text, "grounded_fallback"


def main() -> int:
    config = _load_json(CONFIG_FILE, {})
    short_cfg = config.get("short_form", {})
    words_cfg = short_cfg.get("target_words", {})
    min_words = int(words_cfg.get("minimum", 100))
    max_words = int(words_cfg.get("maximum", 165))

    selection = _load_json(SELECTION_FILE, {})
    allow_demo = os.environ.get("ALLOW_DEMO_SHORT", "false").lower() == "true"
    ok, reason = validate_selection_for_short(selection, allow_demo=allow_demo)
    if not ok:
        print(f"SHORT SCRIPT BLOCKED: {reason}")
        return 2

    story = selection["selected_story"]
    title = str(story["title"]).strip()
    verified_facts = [str(f).strip() for f in (story.get("evidence") or {}).get("verified_facts", []) if str(f).strip()]

    script_text, source = generate_short_script_text(title, verified_facts, min_words=min_words, max_words=max_words)
    wc = word_count(script_text)
    if wc == 0:
        print("ERROR: Generated short script is empty.")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_SCRIPT.write_text(script_text, encoding="utf-8")
    OUT_META.write_text(
        json.dumps(
            {
                "title": title,
                "source": source,
                "word_count": wc,
                "selection_mode": selection.get("selection_mode"),
                "research_id": story.get("research_id"),
                "verified_fact_count": len(verified_facts),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"SHORT SCRIPT OK ({wc} words, source={source}): {OUT_SCRIPT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
