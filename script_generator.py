import os
import json
import requests

try:
    from agent.gemini_client import generate as gemini_generate, GeminiError
except Exception:
    gemini_generate = None
    GeminiError = RuntimeError

# ============================================================
# CONFIGURATION & PATHS
# ============================================================
# Since this script is in the root folder, the root is its own directory
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))

SELECTION_FILE = os.path.join(
    PROJECT_ROOT,
    "research",
    "final_story_selection",
    "final_story_selection.json"
)

# We still output the text file to the scripts folder for the next stage
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "scripts")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "generated_script.txt")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = os.environ.get("OLLAMA_MODEL", "llama3.2")
TIMEOUT_SECONDS = int(os.environ.get("OLLAMA_TIMEOUT", "600"))
with open(os.path.join(PROJECT_ROOT, "agent", "system_config.json"), "r", encoding="utf-8") as config_file:
    PROJECT_CONFIG = json.load(config_file)
MIN_VERIFIED_FACTS = int(
    os.environ.get(
        "SCRIPT_MIN_VERIFIED_FACTS",
        str(PROJECT_CONFIG["content_production"].get("minimum_verified_facts_for_long_form", 5)),
    )
)
MIN_WORDS = int(os.environ.get("SCRIPT_MIN_WORDS", "1200"))
MAX_WORDS = int(os.environ.get("SCRIPT_MAX_WORDS", "1600"))
GENERATION_ATTEMPTS = max(1, int(os.environ.get("SCRIPT_GENERATION_ATTEMPTS", "3")))
GEMINI_FALLBACK_ENABLED = os.environ.get("ENABLE_GEMINI_SCRIPT_FALLBACK", "true").strip().lower() == "true"
GEMINI_SCRIPT_MODEL = os.environ.get("GEMINI_SCRIPT_MODEL", "").strip() or None
NUM_PREDICT = int(os.environ.get("SCRIPT_NUM_PREDICT", "3072"))
NUM_CTX = int(os.environ.get("SCRIPT_NUM_CTX", "8192"))

# ============================================================
# PROMPT ENGINEERING
# ============================================================
def build_prompt(story_title, story_context):
    return f"""You are a professional YouTube documentary scriptwriter for an AI & Future Technology channel.
Write an original, factual 8-12 minute English narration about the verified story below.

VERIFIED STORY:
{story_title}

VERIFIED EVIDENCE CONTEXT:
{story_context[:7000]}

Rules:
1. Start with a strong curiosity-driven hook. Do not say "Welcome back to the channel".
2. Use simple conversational English with short, natural sentences.
3. Structure: Hook -> What happened -> Why it matters -> Evidence and context -> Implications -> Conclusion.
4. Use only claims supported by the verified evidence context. Do not invent numbers, quotes, capabilities, dates, or motives.
5. Distinguish confirmed facts from analysis using careful language such as "the evidence shows" or "this could mean".
6. Do not write visual instructions, camera directions, or music cues. Narration only.
7. Produce {MIN_WORDS}-{MAX_WORDS} words. Aim for about 1,400 words; do not stop after a short summary.
8. Plain text only; no markdown.
9. If the verified evidence cannot support a full-length narration without padding or speculation, return exactly: INSUFFICIENT_EVIDENCE

Write the narration now:"""


def count_words(text):
    return len(str(text or "").split())


def remove_stale_output():
    if os.path.exists(OUTPUT_FILE):
        os.remove(OUTPUT_FILE)


def has_sufficient_verified_facts(selection):
    evidence = (selection.get("evidence") or {})
    facts = evidence.get("verified_facts") or []
    return len(facts) >= MIN_VERIFIED_FACTS


def build_expansion_prompt(story_title, story_context, draft):
    return f"""You are revising an evidence-grounded YouTube documentary narration.

The previous draft is too short. Expand it into a complete narration of {MIN_WORDS}-{MAX_WORDS} words (aim for 1,400 words) about:
{story_title}

Use only the VERIFIED EVIDENCE CONTEXT below for factual claims. Preserve uncertainty. Do not invent facts, dates, quotes, numbers, company capabilities, or motives. Add useful explanation and context only when supported by the evidence. Do not repeat paragraphs or pad with generic statements. If the evidence cannot responsibly support this length, return exactly: INSUFFICIENT_EVIDENCE

VERIFIED EVIDENCE CONTEXT:
{story_context[:7000]}

CURRENT DRAFT TO EXPAND:
{draft}

Return only the complete revised narration as plain text."""


def build_concise_prompt(story_title, story_context, draft):
    return f"""Revise the narration below to {MIN_WORDS}-{MAX_WORDS} words while preserving a complete 8-12 minute documentary structure. Keep every factual statement grounded in the verified evidence; do not add facts or remove essential qualifications. If the evidence cannot support this length, return exactly: INSUFFICIENT_EVIDENCE.

VERIFIED STORY: {story_title}
VERIFIED EVIDENCE CONTEXT:
{story_context[:7000]}

CURRENT DRAFT:
{draft}

Return only the complete revised narration as plain text."""


def call_gemini_full_script(story_title, story_context):
    if not GEMINI_FALLBACK_ENABLED or gemini_generate is None:
        return ""

    prompt = f"""Create the complete English narration for an 8-12 minute YouTube documentary.

STORY:
{story_title}

VERIFIED EVIDENCE CONTEXT:
{story_context[:12000]}

Requirements:
- Return ONLY the narration text.
- Length: 1200-1600 words; aim for about 1400.
- Strong curiosity-driven opening.
- Structure: hook, what happened, evidence, context, why it matters, implications, conclusion.
- Use ONLY facts supported by the supplied verified evidence.
- Never invent dates, numbers, quotes, capabilities, people, motives, or events.
- Clearly distinguish analysis/inference from confirmed facts.
- Do not include visual directions, editing notes, sound cues, headings, markdown, or stage directions.
- Avoid repetition and generic filler.

Write the final narration now."""
    try:
        text = gemini_generate(prompt, model=GEMINI_SCRIPT_MODEL)
        return str(text or "").strip()
    except Exception as exc:
        print(f"Gemini script fallback unavailable: {exc}")
        return ""


def validate_script_length(text):
    words = count_words(text)
    return MIN_WORDS <= words <= MAX_WORDS


def build_continuation_prompt(story_title, story_context, draft):
    return f"""Continue and complete the YouTube documentary narration below.

STORY: {story_title}

VERIFIED EVIDENCE CONTEXT:
{story_context[:7000]}

CURRENT NARRATION:
{draft}

Write ONLY the next 450-650 words. Do not repeat sentences or ideas already covered. Add evidence-grounded context, implications, and a strong conclusion. Do not invent facts, dates, numbers, quotes, capabilities, or motives. Keep all claims supported by the verified evidence. Do not add headings, markdown, visual directions, or stage directions. Continue naturally from the existing narration.
"""


def append_valid_continuation(call_fn, story_title, story_context, draft, max_rounds=2):
    text = draft.strip()
    for round_no in range(1, max_rounds + 1):
        if validate_script_length(text):
            return text
        prompt = build_continuation_prompt(story_title, story_context, text)
        try:
            addition = str(call_fn(prompt) or "").strip()
        except Exception as exc:
            print(f"Continuation attempt {round_no} failed: {exc}")
            break
        if not addition or addition.upper() == "INSUFFICIENT_EVIDENCE":
            break
        candidate = f"{text}\n\n{addition}".strip()
        words = count_words(candidate)
        print(f"Continuation attempt {round_no}/{max_rounds}: combined {words} words")
        text = candidate
        if validate_script_length(text):
            return text
    return text


def call_ollama(prompt):
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.5,
            "top_p": 0.9,
            "num_predict": NUM_PREDICT,
            "num_ctx": NUM_CTX,
        },
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    script_text = response.json().get("response", "").strip()
    if not script_text:
        raise ValueError("Ollama returned an empty response.")
    return script_text


def generate_valid_script(story_title, story_context):
    prompt = build_prompt(story_title, story_context)
    script_text = ""
    previous_normalized_draft = None
    repeated_draft = False

    for attempt in range(1, GENERATION_ATTEMPTS + 1):
        script_text = call_ollama(prompt).strip()
        if script_text.upper() == "INSUFFICIENT_EVIDENCE":
            print("ERROR: The verified evidence is insufficient for a full-length narration.")
            break

        normalized_draft = " ".join(script_text.casefold().split())
        if normalized_draft and normalized_draft == previous_normalized_draft:
            repeated_draft = True
            print("ERROR: The local model repeated the same draft; stopping retries instead of duplicating narration.")
            break
        previous_normalized_draft = normalized_draft

        words = count_words(script_text)
        print(f"Ollama script generation attempt {attempt}/{GENERATION_ATTEMPTS}: {words} words")
        if validate_script_length(script_text):
            return script_text

        if attempt < GENERATION_ATTEMPTS:
            prompt = (
                build_expansion_prompt(story_title, story_context, script_text)
                if words < MIN_WORDS
                else build_concise_prompt(story_title, story_context, script_text)
            )

    # CPU/local models can produce a short answer even after several retries.
    # Use continuation only when retries made progress; never duplicate a repeated draft.
    if script_text and script_text.upper() != "INSUFFICIENT_EVIDENCE" and not repeated_draft:
        extended = append_valid_continuation(call_ollama, story_title, story_context, script_text)
        if validate_script_length(extended):
            print(f"Ollama continuation extension succeeded: {count_words(extended)} words")
            return extended

    fallback = call_gemini_full_script(story_title, story_context)
    fallback_words = count_words(fallback)
    if not validate_script_length(fallback) and fallback and fallback.upper() != "INSUFFICIENT_EVIDENCE":
        fallback = append_valid_continuation(
            lambda prompt: gemini_generate(prompt, model=GEMINI_SCRIPT_MODEL),
            story_title,
            story_context,
            fallback,
        )
        fallback_words = count_words(fallback)
    if validate_script_length(fallback):
        print(f"Gemini script fallback succeeded: {fallback_words} words")
        return fallback

    print(
        f"ERROR: Could not produce a {MIN_WORDS}-{MAX_WORDS}-word script after "
        f"Ollama retries, continuation extension, and Gemini fallback; last draft had {fallback_words} words."
    )
    return None


# ============================================================
# MAIN ENGINE
# ============================================================
def build_demo_fallback_script(story_title, selection):
    verification = selection.get("verification", {}) or {}
    evidence = selection.get("evidence", {}) or {}
    verified_facts = [str(x).strip() for x in (evidence.get("verified_facts") or []) if str(x).strip()]
    date_facts = [str(x).strip() for x in (evidence.get("date_facts") or []) if str(x).strip()]
    sources = evidence.get("primary_sources") or evidence.get("independent_sources") or []

    lines = [
        "This is a production-pipeline demo generated by the YouTube Automation Agent.",
        f"The test story selected by the agent is: {story_title}.",
        "",
        "The system first collected the available evidence and then selected this story for DEMO PREVIEW testing.",
        "This preview is not approved for publication and should not be treated as a final fact-checked video.",
        "",
        "Here is what the current evidence record supports:"
    ]
    for fact in verified_facts:
        lines.append(fact)
    if date_facts:
        lines.append("")
        lines.append("Date information currently recorded:")
        lines.extend(date_facts)

    lines.extend([
        "",
        "The important point of this test is not the final editorial claim. It is to demonstrate the automated production chain:",
        "story selection, narration generation, neural voiceover, shot planning, visual concept generation, visual rendering, and final video assembly.",
        "",
        "The agent also keeps source records with the selected story so that a later production pass can replace this preview script with a fully verified documentary script.",
    ])
    if sources:
        lines.append("")
        lines.append("Evidence sources used in the demo:")
        for src in sources[:4]:
            title = str(src.get("title", "")).strip()
            url = str(src.get("url", "")).strip()
            if title:
                lines.append(f"{title} {url}".strip())

    return "\n".join(lines)


def generate_script() -> int:
    print("=" * 65)
    print("SCRIPT GENERATOR V2 (OPTIMIZED FOR LOCAL CPU)")
    print("=" * 65)

    if not os.path.exists(SELECTION_FILE):
        print(f"ERROR: Selection file not found at {SELECTION_FILE}")
        return 2

    # 1. Load the winning story
    with open(SELECTION_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    winner = data.get("selected_story")
    if not winner:
        print("ERROR: No selected story found in the JSON file.")
        return 2

    story_title = winner.get("title", "AI Technology Story")
    story_context = json.dumps({"evidence": winner.get("evidence", {}), "verification": winner.get("verification", {})}, indent=2, ensure_ascii=False)
    print(f"Target Story: {story_title}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    # The Actions cache may restore a script from an older story/run. Remove it
    # before generating so a rejected draft cannot leave stale narration behind.
    remove_stale_output()
    verified_fact_count = len((winner.get("evidence") or {}).get("verified_facts") or [])
    if not has_sufficient_verified_facts(winner):
        print(
            f"ERROR: Long-form narration requires at least {MIN_VERIFIED_FACTS} verified facts; "
            f"the selected story has {verified_fact_count}."
        )
        print("Production stopped before Ollama, voiceover, and visual generation.")
        return 2

    print(f"Connecting to Ollama model: {MODEL_NAME}...\n(This may take several minutes on a CPU. Please wait...)")
    # 2. Generate and validate narration length before any downstream production.
    try:
        script_text = generate_valid_script(story_title, story_context)
        if not script_text:
            print("Production stopped before voiceover and visual generation.")
            return 2

        # 3. Save only a validated full-length script.
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(script_text)

        print("\nSUCCESS! Full-length script generated successfully.")
        print(f"Word count: {count_words(script_text)} words")
        print(f"Saved to: {OUTPUT_FILE}")
        print("=" * 65)

    except requests.exceptions.Timeout:
        print("\nERROR: Ollama timed out; refusing to continue with a short demo fallback script.")
        return 2
    except requests.exceptions.ConnectionError:
        print("\nERROR: Ollama is not reachable; refusing to continue with a short demo fallback script.")
        return 2
    except Exception as e:
        print(f"\nERROR: Script generation failed: {e}")
        return 2

if __name__ == "__main__":
    raise SystemExit(generate_script())
