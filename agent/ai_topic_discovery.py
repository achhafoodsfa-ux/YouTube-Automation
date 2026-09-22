import os
import json
import requests
from datetime import datetime

# ============================================================
# AUTONOMOUS YOUTUBE AGENT
# AI TOPIC DISCOVERY ENGINE v1.0
# ============================================================

CHANNEL_FILE = "research/channel/channel_identity.json"

OUTPUT_DIR = "research/topics"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "ai_topic_candidates.json"
)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2"

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# LOAD CHANNEL IDENTITY
# ============================================================

if not os.path.exists(CHANNEL_FILE):

    print("ERROR:")
    print("Channel identity file not found.")
    print()
    print("Run:")
    print("python agent\\channel_manager.py")
    raise SystemExit


with open(
    CHANNEL_FILE,
    "r",
    encoding="utf-8"
) as file:

    channel = json.load(file)


primary_niche = channel[
    "channel_identity"
]["primary_niche"]

sub_niches = channel[
    "channel_identity"
]["sub_niches"]


# ============================================================
# DISPLAY
# ============================================================

print("=" * 70)
print("          AI TOPIC DISCOVERY ENGINE v1.0")
print("=" * 70)

print()
print("Channel Niche:")
print(primary_niche)

print()
print("Approved Sub-Niches:")

for item in sub_niches:
    print(" •", item)

print()
print("The agent will discover topics automatically.")
print("No topic selection is required.")
print()


# ============================================================
# SMALL AI REQUEST FUNCTION
# ============================================================

def ask_ollama(prompt):

    try:

        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            },
            timeout=90
        )

        response.raise_for_status()

        data = response.json()

        return data.get(
            "response",
            ""
        )

    except Exception as error:

        print()
        print("Ollama request failed:")
        print(error)

        return ""


# ============================================================
# DISCOVER TOPICS FOR ONE SUB-NICHE
# ============================================================

def discover_topics(sub_niche):

    prompt = f"""
You are a YouTube content strategist.

CHANNEL NICHE:
{primary_niche}

SUB-NICHE:
{sub_niche}

Generate exactly 8 original YouTube topic opportunities.

The topics must be suitable for a faceless documentary/explainer
YouTube channel.

Focus on topics that could have:

- strong viewer interest
- business value
- high advertiser value
- long-term content potential
- curiosity
- strong storytelling potential
- potential for high click-through rate

Do NOT choose topics outside the channel niche.

Avoid generic topics such as:

"Top 10 AI tools"

"Best AI tools"

"What is AI?"

Instead look for specific stories, developments,
business cases, surprising facts, major changes,
controversies, failures, breakthroughs and future trends.

Return ONLY valid JSON.

Use exactly this structure:

{{
    "topics": [
        {{
            "title": "YouTube topic title",
            "core_angle": "What makes this topic interesting",
            "story_type": "Business / Technology / Investigation / Future / Case Study",
            "target_viewer": "Description of viewer",
            "why_people_might_click": "Reason for curiosity",
            "evergreen_potential": 1,
            "commercial_potential": 1,
            "storytelling_potential": 1
        }}
    ]
}}

All scores must be integers from 1 to 10.

Do not write anything outside the JSON.
"""

    result = ask_ollama(prompt)

    if not result:
        return []

    try:

        data = json.loads(result)

        topics = data.get(
            "topics",
            []
        )

        return topics

    except Exception as error:

        print(
            f"JSON error for {sub_niche}:",
            error
        )

        return []


# ============================================================
# DISCOVER
# ============================================================

all_topics = []

for index, sub_niche in enumerate(
    sub_niches,
    start=1
):

    print(
        f"[{index}/{len(sub_niches)}] "
        f"Analyzing: {sub_niche}"
    )

    topics = discover_topics(
        sub_niche
    )

    for topic in topics:

        topic["sub_niche"] = sub_niche

        all_topics.append(
            topic
        )

    print(
        f"    Topics found: {len(topics)}"
    )


# ============================================================
# REMOVE DUPLICATE TITLES
# ============================================================

unique_topics = {}

for topic in all_topics:

    title = topic.get(
        "title",
        ""
    ).strip().lower()

    if title and title not in unique_topics:

        unique_topics[title] = topic


all_topics = list(
    unique_topics.values()
)


# ============================================================
# CALCULATE INITIAL OPPORTUNITY
# ============================================================

for topic in all_topics:

    evergreen = int(
        topic.get(
            "evergreen_potential",
            1
        )
    )

    commercial = int(
        topic.get(
            "commercial_potential",
            1
        )
    )

    storytelling = int(
        topic.get(
            "storytelling_potential",
            1
        )
    )

    topic["initial_opportunity_score"] = round(
        (
            evergreen * 0.30
            +
            commercial * 0.35
            +
            storytelling * 0.35
        ) * 10
    )


# ============================================================
# SORT
# ============================================================

all_topics.sort(
    key=lambda x: x[
        "initial_opportunity_score"
    ],
    reverse=True
)


# ============================================================
# SAVE
# ============================================================

output = {

    "generated_at":
        datetime.now().isoformat(),

    "channel": {

        "primary_niche":
            primary_niche,

        "sub_niches":
            sub_niches

    },

    "total_topics":
        len(all_topics),

    "topics":
        all_topics

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        output,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# DISPLAY TOP TOPICS
# ============================================================

print()
print("=" * 70)
print("              TOP DISCOVERED TOPICS")
print("=" * 70)

for index, topic in enumerate(
    all_topics[:15],
    start=1
):

    print()

    print(
        f"{index:02d}. "
        f"{topic['title']}"
    )

    print(
        f"    Sub-niche: "
        f"{topic['sub_niche']}"
    )

    print(
        f"    Opportunity: "
        f"{topic['initial_opportunity_score']}/100"
    )


# ============================================================
# FINAL
# ============================================================

print()
print("=" * 70)
print("AI TOPIC DISCOVERY COMPLETE")
print("=" * 70)

print()
print(
    "Total unique topics:",
    len(all_topics)
)

print()
print("Saved at:")
print(OUTPUT_FILE)

print()
print(
    "No topic was manually selected."
)

print("=" * 70)