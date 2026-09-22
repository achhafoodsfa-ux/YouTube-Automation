import os
import json
import re
from datetime import datetime, timezone

# ============================================================
# TOPIC INTELLIGENCE ENGINE v1.0
# ============================================================

INPUT_FILE = (
    "research/youtube_competition/"
    "youtube_competition_results_v2.json"
)

OUTPUT_DIR = "research/topic_intelligence"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "topic_intelligence_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "topic_intelligence_report.txt"
)

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# CONFIGURATION
# ============================================================

MAX_TOPICS = 15

ANGLES_PER_TOPIC = 5


# ============================================================
# STOP WORDS
# ============================================================

STOP_WORDS = {
    "the", "a", "an", "and", "or", "of", "to",
    "in", "on", "for", "with", "from", "by",
    "at", "as", "is", "are", "was", "were",
    "this", "that", "these", "those",
    "new", "how", "why", "what",
    "according", "says", "said",
    "company", "companies",
    "launches", "launch",
    "business", "global",
    "just", "could", "would",
    "their", "they", "its",
    "than", "into", "over",
    "up", "about"
}


PUBLISHER_PATTERNS = [
    r"\s*-\s*Tech Funding News.*$",
    r"\s*-\s*Gadget Review.*$",
    r"\s*-\s*LinkedIn.*$",
    r"\s*-\s*Yahoo Finance.*$",
    r"\s*-\s*Mexico Business News.*$",
    r"\s*-\s*Harvard Business Review.*$",
    r"\s*-\s*OpenAI.*$",
    r"\s*-\s*McKinsey.*$",
    r"\s*-\s*Arabian Gulf Business Insight.*$",
    r"\s*-\s*SiliconANGLE.*$",
    r"\s*-\s*Tech In Africa.*$",
    r"\s*-\s*businesswire\.com.*$",
]


# ============================================================
# LOAD DATA
# ============================================================

if not os.path.exists(INPUT_FILE):

    print("=" * 70)
    print("ERROR")
    print("=" * 70)

    print()
    print("Input file not found:")
    print(INPUT_FILE)

    print()
    print("Run first:")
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


results = data.get(
    "results",
    []
)


results = results[:MAX_TOPICS]


# ============================================================
# CLEAN TITLE
# ============================================================

def clean_title(title):

    cleaned = title.strip()

    for pattern in PUBLISHER_PATTERNS:

        cleaned = re.sub(
            pattern,
            "",
            cleaned,
            flags=re.IGNORECASE
        )

    cleaned = re.sub(
        r"\s+",
        " ",
        cleaned
    )

    return cleaned.strip(
        " -"
    )


# ============================================================
# EXTRACT KEYWORDS
# ============================================================

def extract_keywords(title):

    words = re.findall(
        r"[A-Za-z0-9$%]+",
        title.lower()
    )

    keywords = []

    for word in words:

        if word in STOP_WORDS:
            continue

        if len(word) < 3:
            continue

        if word not in keywords:

            keywords.append(
                word
            )

    return keywords[:12]


# ============================================================
# DETECT SUBJECT
# ============================================================

def detect_subject(title):

    text = title.lower()

    if (
        "agent" in text
        or "agents" in text
    ):
        return "AI Agents"

    if (
        "startup" in text
        or "startups" in text
    ):
        return "AI Startups"

    if (
        "investment" in text
        or "investor" in text
        or "valuation" in text
        or "fund" in text
        or "funding" in text
    ):
        return "AI Investment & Business"

    if (
        "nvidia" in text
    ):
        return "Nvidia & AI Economics"

    if (
        "robotics" in text
        or "robotics company" in text
    ):
        return "AI Robotics"

    if (
        "data centre" in text
        or "data center" in text
    ):
        return "AI Infrastructure"

    if (
        "business model" in text
        or "business models" in text
    ):
        return "AI Business Models"

    if (
        "automation" in text
        or "workforce" in text
    ):
        return "AI Automation"

    if (
        "OpenAI" in title
        or "openai" in text
    ):
        return "OpenAI"

    if (
        "Meta" in title
        or "meta" in text
    ):
        return "Meta AI"

    return "AI & Future Technology"


# ============================================================
# ANGLE GENERATOR
# ============================================================

def generate_angles(
    subject,
    clean_title,
    keywords
):

    angles = []


    # --------------------------------------------------------
    # EXPLAINER
    # --------------------------------------------------------

    angles.append({

        "angle_type":
            "EXPLAINER",

        "title":
            f"What Is Really Happening With {subject}?",

        "purpose":
            "Explain the underlying development simply."

    })


    # --------------------------------------------------------
    # MONEY / BUSINESS
    # --------------------------------------------------------

    angles.append({

        "angle_type":
            "MONEY",

        "title":
            f"How {subject} Could Change the AI Business",

        "purpose":
            "Focus on money, business impact and economics."

    })


    # --------------------------------------------------------
    # PROBLEM / CONFLICT
    # --------------------------------------------------------

    angles.append({

        "angle_type":
            "PROBLEM",

        "title":
            f"The Problem Nobody Sees in {subject}",

        "purpose":
            "Create curiosity around a hidden risk."

    })


    # --------------------------------------------------------
    # FUTURE
    # --------------------------------------------------------

    angles.append({

        "angle_type":
            "FUTURE",

        "title":
            f"Where {subject} Is Heading Next",

        "purpose":
            "Explain future implications."

    })


    # --------------------------------------------------------
    # STORY
    # --------------------------------------------------------

    angles.append({

        "angle_type":
            "STORY",

        "title":
            f"How {subject} Became AI's Next Big Story",

        "purpose":
            "Turn the development into a documentary story."

    })


    return angles[:ANGLES_PER_TOPIC]


# ============================================================
# ANGLE QUALITY
# ============================================================

def score_angle(
    angle,
    base_result
):

    demand = base_result.get(
        "demand_score",
        0
    )

    competition = base_result.get(
        "competition_score",
        0
    )

    gap = base_result.get(
        "content_gap_score",
        0
    )

    originality = base_result.get(
        "originality_opportunity",
        0
    )


    angle_bonus = {

        "EXPLAINER": 5,

        "MONEY": 10,

        "PROBLEM": 12,

        "FUTURE": 8,

        "STORY": 10

    }.get(
        angle["angle_type"],
        0
    )


    score = (

        demand * 0.30

        +

        gap * 0.30

        +

        originality * 0.20

        +

        (100 - competition)
        * 0.10

        +

        angle_bonus

    )


    return round(
        min(
            score,
            100
        ),
        2
    )


# ============================================================
# TOPIC INTELLIGENCE
# ============================================================

intelligence_results = []


for index, item in enumerate(
    results,
    start=1
):

    original_title = item.get(
        "topic_title",
        ""
    )

    clean = clean_title(
        original_title
    )

    keywords = extract_keywords(
        clean
    )

    subject = detect_subject(
        clean
    )

    angles = generate_angles(
        subject,
        clean,
        keywords
    )


    scored_angles = []


    for angle in angles:

        angle_score = score_angle(
            angle,
            item
        )

        scored_angles.append({

            **angle,

            "angle_score":
                angle_score

        })


    scored_angles.sort(
        key=lambda x:
            x["angle_score"],
        reverse=True
    )


    # --------------------------------------------------------
    # OVERALL TOPIC SCORE
    # --------------------------------------------------------

    base_opportunity = item.get(
        "final_opportunity_score",
        0
    )


    topic_score = (

        base_opportunity * 0.60

        +

        item.get(
            "content_gap_score",
            0
        ) * 0.15

        +

        item.get(
            "originality_opportunity",
            0
        ) * 0.15

        +

        item.get(
            "demand_score",
            0
        ) * 0.10

    )


    intelligence_results.append({

        "rank":
            index,

        "original_news_title":
            original_title,

        "clean_topic":
            clean,

        "subject":
            subject,

        "keywords":
            keywords,

        "base_youtube_score":
            base_opportunity,

        "demand_score":
            item.get(
                "demand_score",
                0
            ),

        "competition_score":
            item.get(
                "competition_score",
                0
            ),

        "content_gap_score":
            item.get(
                "content_gap_score",
                0
            ),

        "originality_opportunity":
            item.get(
                "originality_opportunity",
                0
            ),

        "highest_views":
            item.get(
                "highest_views",
                0
            ),

        "median_views":
            item.get(
                "median_views",
                0
            ),

        "recent_videos":
            item.get(
                "recent_videos_90_days",
                0
            ),

        "topic_intelligence_score":
            round(
                topic_score,
                2
            ),

        "youtube_angles":
            scored_angles

    })


# ============================================================
# SORT
# ============================================================

intelligence_results.sort(

    key=lambda item:
        item[
            "topic_intelligence_score"
        ],

    reverse=True
)


# Reassign ranking

for index, item in enumerate(
    intelligence_results,
    start=1
):

    item["rank"] = index


# ============================================================
# SAVE JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Topic Intelligence Engine v1.0",

    "channel_niche":
        "AI & Future Technology",

    "topics_analyzed":
        len(
            intelligence_results
        ),

    "results":
        intelligence_results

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
        "TOPIC INTELLIGENCE ENGINE v1.0\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )


    for item in intelligence_results:

        file.write(
            f"{item['rank']:02d}. "
            f"{item['clean_topic']}\n"
        )

        file.write(
            f"Subject: "
            f"{item['subject']}\n"
        )

        file.write(
            f"Intelligence Score: "
            f"{item['topic_intelligence_score']}/100\n"
        )

        file.write(
            f"Demand: "
            f"{item['demand_score']}/100\n"
        )

        file.write(
            f"Competition: "
            f"{item['competition_score']}/100\n"
        )

        file.write(
            f"Median Views: "
            f"{item['median_views']:,}\n"
        )

        file.write(
            "\nBest angles:\n"
        )


        for angle in item[
            "youtube_angles"
        ][:3]:

            file.write(

                f"  - "
                f"{angle['title']} "
                f"("
                f"{angle['angle_score']}"
                f")\n"

            )


        file.write(
            "\n"
        )


# ============================================================
# DISPLAY
# ============================================================

print()
print("=" * 70)
print("          TOPIC INTELLIGENCE RESULTS")
print("=" * 70)


for item in intelligence_results:

    print()

    print(
        f"{item['rank']:02d}. "
        f"{item['clean_topic']}"
    )

    print(
        "    Subject:",
        item["subject"]
    )

    print(
        "    Intelligence:",
        f"{item['topic_intelligence_score']}/100"
    )

    print(
        "    Demand:",
        item["demand_score"]
    )

    print(
        "    Competition:",
        item["competition_score"]
    )

    print(
        "    Median views:",
        f"{item['median_views']:,}"
    )

    print(
        "    Best angle:",
        item[
            "youtube_angles"
        ][0]["title"]
    )


# ============================================================
# COMPLETE
# ============================================================

print()
print("=" * 70)
print("TOPIC INTELLIGENCE ENGINE COMPLETE")
print("=" * 70)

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

print()

print(
    "Next stage:"
)

print(
    "AI topic selection + final video angle"
)

print("=" * 70)