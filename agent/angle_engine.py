import os
import json
import re
from datetime import datetime, timezone

# ============================================================
# ANGLE ENGINE v1.0
# Converts researched topics into YouTube-ready angles
# ============================================================

INPUT_FILE = (
    "research/topic_intelligence/"
    "topic_intelligence_results.json"
)

OUTPUT_DIR = "research/angles"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "angle_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "angle_report.txt"
)

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# LOAD INPUT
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
        "python agent\\topic_intelligence_engine.py"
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


# ============================================================
# LIMIT
# ============================================================

topics = topics[:15]


# ============================================================
# TEXT HELPERS
# ============================================================

def clean_text(text):

    text = str(text or "")

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def title_case_words(words):

    return " ".join(
        word.capitalize()
        for word in words
    )


def contains_any(text, words):

    text = text.lower()

    return any(
        word.lower() in text
        for word in words
    )


# ============================================================
# SUBJECT-SPECIFIC ENTITIES
# ============================================================

def detect_entity(
    topic,
    subject
):

    text = topic.lower()

    known_entities = [

        "nvidia",
        "openai",
        "meta",
        "google",
        "microsoft",
        "amazon",
        "sierra",
        "faraday future",
        "jeff dean"

    ]

    for entity in known_entities:

        if entity in text:

            return entity.title()


    if subject:

        return subject


    return "AI"


# ============================================================
# ANGLE GENERATION
# ============================================================

def generate_angles(
    topic,
    subject,
    entity,
    keywords
):

    topic = clean_text(
        topic
    )

    subject = clean_text(
        subject
    )

    entity = clean_text(
        entity
    )


    angles = []


    # ========================================================
    # 1. MONEY / BUSINESS
    # ========================================================

    if contains_any(
        topic,
        [
            "spend",
            "revenue",
            "valuation",
            "funding",
            "investment",
            "billion",
            "million",
            "business",
            "profit",
            "money"
        ]
    ):

        title = (
            f"Why {entity} Is Winning "
            f"While the AI Industry Burns Money"
        )

        description = (
            "Focus on the economics, money flow, "
            "business model and winners versus losers."
        )

    else:

        title = (
            f"How {entity} Could Change "
            f"the AI Business"
        )

        description = (
            "Explain the commercial impact "
            "and business opportunity."
        )


    angles.append({

        "angle_type":
            "BUSINESS",

        "title":
            title,

        "description":
            description,

        "story_focus":
            "Money, business model, winners and losers"

    })


    # ========================================================
    # 2. CONFLICT / PROBLEM
    # ========================================================

    if contains_any(
        topic,
        [
            "risk",
            "liable",
            "problem",
            "burn",
            "losing",
            "challenge",
            "less",
            "struggle"
        ]
    ):

        title = (
            f"The Hidden Problem With "
            f"{entity} Nobody Is Talking About"
        )

    else:

        title = (
            f"The Biggest Problem "
            f"{entity} Still Has to Solve"
        )


    angles.append({

        "angle_type":
            "CONFLICT",

        "title":
            title,

        "description":
            "Build tension around a real limitation, "
            "risk, contradiction or challenge.",

        "story_focus":
            "Problem, tension and consequences"

    })


    # ========================================================
    # 3. OPPORTUNITY
    # ========================================================

    if contains_any(
        topic,
        [
            "startup",
            "investment",
            "fund",
            "business",
            "enterprise"
        ]
    ):

        title = (
            f"Why Investors Are Betting Big "
            f"on {entity}"
        )

    else:

        title = (
            f"Why {entity} Could Be "
            f"AI's Next Big Opportunity"
        )


    angles.append({

        "angle_type":
            "OPPORTUNITY",

        "title":
            title,

        "description":
            "Focus on growth potential, opportunity "
            "and why the market is paying attention.",

        "story_focus":
            "Growth, opportunity and market potential"

    })


    # ========================================================
    # 4. FUTURE
    # ========================================================

    if contains_any(
        topic,
        [
            "future",
            "new",
            "launch",
            "startup",
            "robotics",
            "agent",
            "automation"
        ]
    ):

        title = (
            f"What {entity}'s Rise Means "
            f"for the Future of AI"
        )

    else:

        title = (
            f"Where {entity} Goes From Here "
            f"Could Change AI"
        )


    angles.append({

        "angle_type":
            "FUTURE",

        "title":
            title,

        "description":
            "Explore what the development could mean "
            "for the next 3–5 years.",

        "story_focus":
            "Future impact and technological change"

    })


    # ========================================================
    # 5. DOCUMENTARY / STORY
    # ========================================================

    if contains_any(
        topic,
        [
            "startup",
            "launch",
            "funding",
            "valuation",
            "company"
        ]
    ):

        title = (
            f"Inside the Rise of {entity}: "
            f"The AI Story Behind the Hype"
        )

    else:

        title = (
            f"The AI Story Behind "
            f"{entity}'s Rise"
        )


    angles.append({

        "angle_type":
            "DOCUMENTARY",

        "title":
            title,

        "description":
            "Tell the story chronologically with "
            "characters, turning points and consequences.",

        "story_focus":
            "Story, timeline, people and turning points"

    })


    return angles


# ============================================================
# ANGLE SCORING
# ============================================================

def score_angle(
    angle,
    item
):

    demand = float(
        item.get(
            "demand_score",
            0
        )
    )

    competition = float(
        item.get(
            "competition_score",
            0
        )
    )

    gap = float(
        item.get(
            "content_gap_score",
            0
        )
    )

    originality = float(
        item.get(
            "originality_opportunity",
            0
        )
    )


    angle_type = angle[
        "angle_type"
    ]


    # --------------------------------------------------------
    # Angle-specific modifiers
    # --------------------------------------------------------

    modifier = 0


    if angle_type == "BUSINESS":

        if contains_any(
            item.get(
                "clean_topic",
                ""
            ),
            [
                "revenue",
                "valuation",
                "investment",
                "fund",
                "money",
                "business"
            ]
        ):

            modifier += 12

        else:

            modifier += 4


    elif angle_type == "CONFLICT":

        if contains_any(
            item.get(
                "clean_topic",
                ""
            ),
            [
                "risk",
                "liable",
                "problem",
                "challenge",
                "losing"
            ]
        ):

            modifier += 12

        else:

            modifier += 4


    elif angle_type == "OPPORTUNITY":

        if contains_any(
            item.get(
                "clean_topic",
                ""
            ),
            [
                "startup",
                "investment",
                "fund",
                "enterprise"
            ]
        ):

            modifier += 10

        else:

            modifier += 5


    elif angle_type == "FUTURE":

        if contains_any(
            item.get(
                "clean_topic",
                ""
            ),
            [
                "agent",
                "automation",
                "robotics",
                "launch",
                "new"
            ]
        ):

            modifier += 10

        else:

            modifier += 5


    elif angle_type == "DOCUMENTARY":

        if contains_any(
            item.get(
                "clean_topic",
                ""
            ),
            [
                "startup",
                "company",
                "launch",
                "funding",
                "valuation"
            ]
        ):

            modifier += 9

        else:

            modifier += 5


    # --------------------------------------------------------
    # Base score
    # --------------------------------------------------------

    score = (

        demand * 0.25

        +

        gap * 0.25

        +

        originality * 0.25

        +

        (100 - competition)
        * 0.15

        +

        modifier

    )


    return round(
        min(
            score,
            100
        ),
        2
    )


# ============================================================
# BUILD RESULTS
# ============================================================

all_results = []


print("=" * 70)
print("              ANGLE ENGINE v1.0")
print("=" * 70)

print()

print(
    "Topics:",
    len(topics)
)

print()


for index, item in enumerate(
    topics,
    start=1
):

    topic = clean_text(
        item.get(
            "clean_topic",
            item.get(
                "original_news_title",
                ""
            )
        )
    )

    subject = clean_text(
        item.get(
            "subject",
            "AI & Future Technology"
        )
    )

    keywords = item.get(
        "keywords",
        []
    )


    entity = detect_entity(
        topic,
        subject
    )


    angles = generate_angles(
        topic,
        subject,
        entity,
        keywords
    )


    scored_angles = []


    for angle in angles:

        score = score_angle(
            angle,
            item
        )


        scored_angles.append({

            **angle,

            "score":
                score

        })


    scored_angles.sort(

        key=lambda x:
            x["score"],

        reverse=True

    )


    all_results.append({

        "topic_rank":
            index,

        "topic":
            topic,

        "original_news_title":
            item.get(
                "original_news_title",
                ""
            ),

        "subject":
            subject,

        "entity":
            entity,

        "keywords":
            keywords,

        "topic_intelligence_score":
            item.get(
                "topic_intelligence_score",
                0
            ),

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

        "median_views":
            item.get(
                "median_views",
                0
            ),

        "angles":
            scored_angles

    })


# ============================================================
# SAVE JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Angle Engine v1.0",

    "channel_niche":
        "AI & Future Technology",

    "topics_processed":
        len(all_results),

    "results":
        all_results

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
# REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "ANGLE ENGINE v1.0\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )


    for item in all_results:

        file.write(
            f"{item['topic_rank']:02d}. "
            f"{item['topic']}\n"
        )

        file.write(
            f"Subject: "
            f"{item['subject']}\n"
        )

        file.write(
            f"Entity: "
            f"{item['entity']}\n"
        )

        file.write(
            "\n"
        )


        for number, angle in enumerate(
            item["angles"],
            start=1
        ):

            file.write(

                f"  {number}. "
                f"{angle['angle_type']} | "
                f"{angle['score']}/100\n"

            )

            file.write(

                f"     {angle['title']}\n"

            )

            file.write(
                f"     Focus: "
                f"{angle['story_focus']}\n"
            )

            file.write(
                "\n"
            )


        file.write(
            "-" * 70
            + "\n\n"
        )


# ============================================================
# DISPLAY
# ============================================================

print(
    "=" * 70
)

print(
    "             GENERATED ANGLES"
)

print(
    "=" * 70
)


for item in all_results:

    print()

    print(
        f"{item['topic_rank']:02d}. "
        f"{item['topic']}"
    )

    print(
        f"    Entity: {item['entity']}"
    )


    for number, angle in enumerate(
        item["angles"],
        start=1
    ):

        print(

            f"    {number}. "
            f"[{angle['angle_type']}] "
            f"{angle['score']}/100"

        )

        print(
            f"       {angle['title']}"
        )


# ============================================================
# COMPLETE
# ============================================================

print()
print("=" * 70)
print("ANGLE ENGINE COMPLETE")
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
    "Generated 5 angles per topic."
)

print(
    "No Ollama request used."
)

print("=" * 70)