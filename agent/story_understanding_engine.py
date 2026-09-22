import os
import json
import requests
import time
from datetime import datetime, timezone

# ============================================================
# STORY UNDERSTANDING ENGINE v1.0
# ============================================================

INPUT_FILE = (
    "research/youtube_competition/"
    "youtube_competition_results_v2.json"
)

OUTPUT_DIR = "research/story_understanding"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_understanding_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_understanding_report.txt"
)

OLLAMA_URL = (
    "http://localhost:11434/api/generate"
)

MODEL = "llama3.2"

MAX_TOPICS = 15

REQUEST_TIMEOUT = 75

RETRY_COUNT = 2

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# LOAD DATA
# ============================================================

if not os.path.exists(INPUT_FILE):

    print("=" * 70)
    print("ERROR")
    print("=" * 70)

    print()
    print(
        "Input file not found:"
    )

    print(INPUT_FILE)

    print()
    print(
        "Run first:"
    )

    print(
        "python agent\\youtube_competition_engine.py"
    )

    raise SystemExit


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as file:

    data = json.load(file)


topics = data.get(
    "results",
    []
)

topics = topics[:MAX_TOPICS]


# ============================================================
# OLLAMA REQUEST
# ============================================================

def ask_ollama(prompt):

    payload = {

        "model":
            MODEL,

        "prompt":
            prompt,

        "stream":
            False,

        "format":
            "json",

        "options": {

            "temperature":
                0.2,

            "num_predict":
                500

        }

    }


    for attempt in range(
        1,
        RETRY_COUNT + 1
    ):

        try:

            response = requests.post(

                OLLAMA_URL,

                json=payload,

                timeout=REQUEST_TIMEOUT

            )

            response.raise_for_status()

            result = response.json()

            text = result.get(
                "response",
                ""
            ).strip()


            if not text:

                raise ValueError(
                    "Ollama returned an empty response."
                )


            return text


        except Exception as error:

            print(
                f"    Ollama attempt "
                f"{attempt}/{RETRY_COUNT} failed:"
            )

            print(
                f"    {error}"
            )


            if attempt < RETRY_COUNT:

                print(
                    "    Retrying..."
                )

                time.sleep(2)


    return None


# ============================================================
# JSON PARSER
# ============================================================

def parse_json(text):

    if not text:

        return None

    try:

        return json.loads(
            text
        )

    except Exception:

        return None


# ============================================================
# VALIDATE AI RESPONSE
# ============================================================

def validate_story(data):

    if not isinstance(
        data,
        dict
    ):

        return False


    required_fields = [

        "core_subject",
        "what_happened",
        "who_is_involved",
        "why_it_matters",
        "money_angle",
        "risk_or_conflict",
        "opportunity",
        "us_audience_relevance",
        "evergreen_potential",
        "story_potential",
        "recommended_story_direction"

    ]


    for field in required_fields:

        if field not in data:

            return False


    return True


# ============================================================
# FALLBACK
# ============================================================

def fallback_story(topic):

    title = topic.get(
        "topic_title",
        ""
    )


    return {

        "core_subject":
            title,

        "what_happened":
            "The news signal requires manual verification.",

        "who_is_involved":
            "Entities mentioned in the source headline.",

        "why_it_matters":
            "Potential relevance to AI and future technology.",

        "money_angle":
            "Unknown.",

        "risk_or_conflict":
            "Unknown.",

        "opportunity":
            "Unknown.",

        "us_audience_relevance":
            50,

        "evergreen_potential":
            50,

        "story_potential":
            50,

        "recommended_story_direction":
            "Investigative explainer",

        "ai_status":
            "FALLBACK"

    }


# ============================================================
# PROCESS ONE TOPIC
# ============================================================

def understand_topic(topic):

    title = topic.get(
        "topic_title",
        ""
    )

    topic_type = topic.get(
        "topic_type",
        ""
    )

    demand = topic.get(
        "demand_score",
        0
    )

    competition = topic.get(
        "competition_score",
        0
    )

    median_views = topic.get(
        "median_views",
        0
    )

    recent_videos = topic.get(
        "recent_videos_90_days",
        0
    )


    prompt = f"""
You are a professional YouTube documentary researcher.

Analyze ONE news signal for a faceless English YouTube channel.

CHANNEL:
AI & Future Technology

TARGET AUDIENCE:
United States

NEWS SIGNAL:
{title}

TOPIC TYPE:
{topic_type}

YOUTUBE SIGNALS:
Demand score: {demand}
Competition score: {competition}
Median views: {median_views}
Recent videos in sample: {recent_videos}

Your job is NOT to write a script.

Understand the underlying story.

Return ONLY valid JSON.

Use EXACTLY these fields:

{{
  "core_subject": "",
  "what_happened": "",
  "who_is_involved": "",
  "why_it_matters": "",
  "money_angle": "",
  "risk_or_conflict": "",
  "opportunity": "",
  "us_audience_relevance": 0,
  "evergreen_potential": 0,
  "story_potential": 0,
  "recommended_story_direction": ""
}}

RULES:

1. Do not invent facts.
2. If the headline does not provide enough information, say "Unknown" rather than guessing.
3. Separate what the headline actually says from possible implications.
4. US audience relevance must be 0 to 100.
5. Evergreen potential must be 0 to 100.
6. Story potential must be 0 to 100.
7. recommended_story_direction must be short.
8. Do not create a YouTube title.
9. Do not write a script.
10. Do not add extra JSON fields.
"""


    response = ask_ollama(
        prompt
    )


    parsed = parse_json(
        response
    )


    if validate_story(
        parsed
    ):

        parsed[
            "ai_status"
        ] = "SUCCESS"

        return parsed


    return fallback_story(
        topic
    )


# ============================================================
# MAIN
# ============================================================

results = []


print("=" * 70)
print("       STORY UNDERSTANDING ENGINE v1.0")
print("=" * 70)

print()

print(
    "Topics to analyze:",
    len(topics)
)

print(
    "Model:",
    MODEL
)

print()


for index, topic in enumerate(
    topics,
    start=1
):

    title = topic.get(
        "topic_title",
        ""
    )

    print(
        f"[{index}/{len(topics)}]"
    )

    print(
        "    ",
        title
    )

    story = understand_topic(
        topic
    )


    result = {

        "rank":
            index,

        "news_title":
            title,

        "youtube_signal": {

            "demand":
                topic.get(
                    "demand_score",
                    0
                ),

            "competition":
                topic.get(
                    "competition_score",
                    0
                ),

            "median_views":
                topic.get(
                    "median_views",
                    0
                ),

            "recent_videos":
                topic.get(
                    "recent_videos_90_days",
                    0
                )

        },

        "story":
            story

    }


    results.append(
        result
    )


    print(
        "    Status:",
        story.get(
            "ai_status",
            "UNKNOWN"
        )
    )

    print(
        "    Subject:",
        story.get(
            "core_subject",
            ""
        )
    )

    print(
        "    US relevance:",
        story.get(
            "us_audience_relevance",
            0
        )
    )

    print(
        "    Evergreen:",
        story.get(
            "evergreen_potential",
            0
        )
    )

    print(
        "    Story potential:",
        story.get(
            "story_potential",
            0
        )
    )

    print()


# ============================================================
# SAVE JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Story Understanding Engine v1.0",

    "channel":
        "AI & Future Technology",

    "target_market":
        "United States",

    "topics_analyzed":
        len(results),

    "results":
        results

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
# SAVE REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "STORY UNDERSTANDING ENGINE v1.0\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )


    for item in results:

        story = item[
            "story"
        ]

        file.write(
            f"{item['rank']:02d}. "
            f"{item['news_title']}\n\n"
        )

        file.write(
            f"Core Subject: "
            f"{story.get('core_subject', '')}\n"
        )

        file.write(
            f"What Happened: "
            f"{story.get('what_happened', '')}\n"
        )

        file.write(
            f"Who Is Involved: "
            f"{story.get('who_is_involved', '')}\n"
        )

        file.write(
            f"Why It Matters: "
            f"{story.get('why_it_matters', '')}\n"
        )

        file.write(
            f"Money Angle: "
            f"{story.get('money_angle', '')}\n"
        )

        file.write(
            f"Risk / Conflict: "
            f"{story.get('risk_or_conflict', '')}\n"
        )

        file.write(
            f"Opportunity: "
            f"{story.get('opportunity', '')}\n"
        )

        file.write(
            f"US Relevance: "
            f"{story.get('us_audience_relevance', 0)}/100\n"
        )

        file.write(
            f"Evergreen: "
            f"{story.get('evergreen_potential', 0)}/100\n"
        )

        file.write(
            f"Story Potential: "
            f"{story.get('story_potential', 0)}/100\n"
        )

        file.write(
            f"Recommended Direction: "
            f"{story.get('recommended_story_direction', '')}\n"
        )

        file.write(
            f"AI Status: "
            f"{story.get('ai_status', '')}\n"
        )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# FINAL SUMMARY
# ============================================================

successful = sum(

    1
    for item in results
    if item[
        "story"
    ].get(
        "ai_status"
    ) == "SUCCESS"

)


fallbacks = len(
    results
) - successful


print("=" * 70)
print("STORY UNDERSTANDING COMPLETE")
print("=" * 70)

print()

print(
    "Topics analyzed:",
    len(results)
)

print(
    "AI successful:",
    successful
)

print(
    "Fallback:",
    fallbacks
)

print()

print(
    "JSON:"
)

print(
    OUTPUT_FILE
)

print()

print(
    "Report:"
)

print(
    REPORT_FILE
)

print("=" * 70)