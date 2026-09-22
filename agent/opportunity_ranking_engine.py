import os
import json
import math
from datetime import datetime, timezone


# ============================================================
# OPPORTUNITY RANKING ENGINE v2.1
# ============================================================
# Purpose:
# Rank YouTube story opportunities for the locked channel:
# AI & Future Technology
#
# IMPORTANT:
# - No Ollama required
# - No internet required
# - Uses existing research JSON
# - Automatically creates output directory
# - Uses absolute paths
# ============================================================


# ============================================================
# PROJECT PATHS
# ============================================================

BASE_DIR = os.getcwd()

INPUT_FILE = os.path.join(
    BASE_DIR,
    "research",
    "story_understanding",
    "story_understanding_results.json"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "research",
    "opportunity_ranking"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "opportunity_ranking_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "opportunity_ranking_report.txt"
)


# ============================================================
# CHANNEL SETTINGS
# ============================================================

CHANNEL_NICHE = "AI & Future Technology"

TARGET_MARKET = "United States"


# ============================================================
# WEIGHTS
# ============================================================

WEIGHTS = {
    "youtube_demand": 20,
    "median_views": 20,
    "recent_interest": 10,
    "competition_opportunity": 15,
    "content_gap": 10,
    "us_relevance": 10,
    "story_strength": 5,
    "money_potential": 5,
    "evergreen_value": 3,
    "trend_potential": 2
}


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def clamp(value, minimum=0, maximum=100):

    try:
        value = float(value)
    except Exception:
        value = 0

    return max(
        minimum,
        min(maximum, value)
    )


def log_score(
    value,
    minimum,
    maximum
):

    try:
        value = float(value)
    except Exception:
        return 0

    if value <= 0:
        return 0

    value = max(
        value,
        minimum
    )

    low = math.log10(
        max(minimum, 1)
    )

    high = math.log10(
        max(
            maximum,
            minimum + 1
        )
    )

    current = math.log10(
        value
    )

    if high <= low:
        return 50

    score = (
        (current - low)
        /
        (high - low)
        *
        100
    )

    return clamp(score)


def count_terms(
    text,
    terms
):

    text = str(
        text or ""
    ).lower()

    count = 0

    for term in terms:

        if term in text:
            count += 1

    return count


# ============================================================
# YOUTUBE DEMAND
# ============================================================

def youtube_demand_score(
    signal
):

    return round(
        clamp(
            signal.get(
                "demand",
                0
            )
        ),
        2
    )


# ============================================================
# MEDIAN VIEWS
# ============================================================

def median_view_score(
    signal
):

    median_views = signal.get(
        "median_views",
        0
    )

    return round(
        log_score(
            median_views,
            100,
            1000000
        ),
        2
    )


# ============================================================
# RECENT INTEREST
# ============================================================

def recent_interest_score(
    signal
):

    recent_videos = signal.get(
        "recent_videos",
        0
    )

    highest_views = signal.get(
        "highest_views",
        0
    )

    recent_score = clamp(
        recent_videos * 10
    )

    highest_score = log_score(
        highest_views,
        1000,
        50000000
    )

    score = (
        recent_score * 0.65
        +
        highest_score * 0.35
    )

    return round(
        clamp(score),
        2
    )


# ============================================================
# COMPETITION OPPORTUNITY
# ============================================================

def competition_opportunity(
    signal
):

    actual_competition = clamp(
        signal.get(
            "competition",
            50
        )
    )

    opportunity = (
        100
        -
        actual_competition
    )

    return round(
        clamp(opportunity),
        2
    )


# ============================================================
# CONTENT GAP
# ============================================================

def content_gap_score(
    demand,
    actual_competition
):

    gap = (
        demand * 0.60
        +
        (
            100
            -
            actual_competition
        )
        * 0.40
    )

    return round(
        clamp(gap),
        2
    )


# ============================================================
# US AUDIENCE RELEVANCE
# ============================================================

def us_relevance_score(
    title,
    story
):

    text = (
        str(title)
        + " "
        + str(
            story.get(
                "core_subject",
                ""
            )
        )
        + " "
        + str(
            story.get(
                "why_it_matters",
                ""
            )
        )
    ).lower()


    direct_us_terms = [

        "united states",
        "u.s.",
        "us ",
        "america",
        "american",
        "silicon valley",

        "nvidia",
        "openai",
        "google",
        "microsoft",
        "meta",
        "amazon",
        "apple",
        "linkedin"

    ]


    global_terms = [

        "global",
        "world",
        "international",
        "enterprise",
        "business",
        "market"

    ]


    foreign_terms = [

        "africa",
        "african",
        "mexico",
        "mexican",
        "saudi",
        "arabia",
        "european",
        "europe",
        "uk",
        "britain",
        "british"

    ]


    direct_count = count_terms(
        text,
        direct_us_terms
    )

    global_count = count_terms(
        text,
        global_terms
    )

    foreign_count = count_terms(
        text,
        foreign_terms
    )


    score = 40

    score += (
        direct_count
        * 12
    )

    score += (
        global_count
        * 3
    )

    score -= (
        foreign_count
        * 10
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# STORY STRENGTH
# ============================================================

def story_strength(
    title,
    story
):

    combined = (

        str(title)
        + " "

        + str(
            story.get(
                "what_happened",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "why_it_matters",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "money_angle",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "risk_or_conflict",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "opportunity",
                ""
            )
        )

    ).lower()


    strong_story_terms = [

        "why",
        "how",
        "problem",
        "challenge",
        "risk",
        "conflict",
        "competition",
        "change",
        "breakthrough",

        "billion",
        "million",
        "funding",
        "valuation",
        "revenue",
        "profit",

        "strategy",
        "liability",
        "future",
        "shift"

    ]


    score = 25


    matches = count_terms(
        combined,
        strong_story_terms
    )


    score += (
        matches
        * 4
    )


    important_fields = [

        "what_happened",
        "why_it_matters",
        "money_angle",
        "risk_or_conflict",
        "opportunity"

    ]


    for field in important_fields:

        value = str(
            story.get(
                field,
                ""
            )
        )

        words = len(
            value.split()
        )

        if words >= 8:

            score += 5


    return round(
        clamp(score),
        2
    )


# ============================================================
# MONEY POTENTIAL
# ============================================================

def money_potential(
    title,
    story
):

    text = (

        str(title)
        + " "

        + str(
            story.get(
                "money_angle",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "opportunity",
                ""
            )
        )

    ).lower()


    high_value_terms = [

        "revenue",
        "profit",
        "funding",
        "investment",
        "investor",
        "valuation",
        "billion",
        "million",
        "enterprise",
        "business",
        "startup",
        "market",
        "cloud",
        "advertising",
        "saas",
        "automation",
        "data center"

    ]


    medium_value_terms = [

        "software",
        "robotics",
        "technology",
        "platform",
        "product",
        "innovation"

    ]


    score = 25


    score += (
        count_terms(
            text,
            high_value_terms
        )
        * 8
    )


    score += (
        count_terms(
            text,
            medium_value_terms
        )
        * 4
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# EVERGREEN VALUE
# ============================================================

def evergreen_score(
    title,
    story
):

    text = (

        str(title)
        + " "

        + str(
            story.get(
                "why_it_matters",
                ""
            )
        )

        + " "

        + str(
            story.get(
                "recommended_story_direction",
                ""
            )
        )

    ).lower()


    evergreen_terms = [

        "why",
        "how",
        "strategy",
        "business model",
        "explained",
        "future",
        "investment",
        "automation",
        "leadership",
        "economics",
        "industry",
        "market",
        "technology"

    ]


    temporary_terms = [

        "today",
        "breaking",
        "this week",
        "just announced",
        "latest",
        "launches"

    ]


    score = 40


    score += (
        count_terms(
            text,
            evergreen_terms
        )
        * 5
    )


    score -= (
        count_terms(
            text,
            temporary_terms
        )
        * 5
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# TREND POTENTIAL
# ============================================================

def trend_potential(
    title,
    signal
):

    text = str(
        title or ""
    ).lower()


    trend_terms = [

        "new",
        "launch",
        "launches",
        "funding",
        "raised",
        "valuation",
        "valued",
        "exclusive",
        "2026",
        "agent",
        "ai",
        "robotics",
        "breakthrough"

    ]


    matches = count_terms(
        text,
        trend_terms
    )


    recent_videos = signal.get(
        "recent_videos",
        0
    )


    score = 20

    score += (
        matches
        * 7
    )

    score += min(
        recent_videos * 4,
        40
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# NICHE RELEVANCE
# ============================================================

def niche_relevance(
    title,
    story
):

    text = (

        str(title)
        + " "

        + str(
            story.get(
                "core_subject",
                ""
            )
        )

    ).lower()


    niche_terms = [

        "ai",
        "artificial intelligence",
        "agent",
        "automation",
        "machine learning",
        "robotics",
        "robot",
        "generative",
        "openai",
        "nvidia",
        "google",
        "meta",
        "microsoft",
        "software",
        "technology",
        "data center",
        "cloud",
        "startup"

    ]


    matches = count_terms(
        text,
        niche_terms
    )


    score = (
        20
        +
        matches * 10
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# FINAL WEIGHTED SCORE
# ============================================================

def calculate_final_score(
    scores
):

    total = 0


    for key, weight in WEIGHTS.items():

        total += (
            scores.get(
                key,
                0
            )
            *
            weight
            /
            100
        )


    return round(
        clamp(total),
        2
    )


# ============================================================
# DECISION
# ============================================================

def make_decision(
    score,
    niche,
    us
):

    if niche < 40:

        return (
            "REJECT",
            "Weak relevance to locked AI & Future Technology channel."
        )


    if us < 35:

        return (
            "REJECT",
            "Weak US audience relevance."
        )


    if score >= 70:

        return (
            "TOP",
            "Excellent opportunity."
        )


    if score >= 60:

        return (
            "STRONG",
            "Strong opportunity."
        )


    if score >= 50:

        return (
            "PROMISING",
            "Promising but needs further validation."
        )


    if score >= 40:

        return (
            "WATCH",
            "Possible opportunity but not yet strong."
        )


    return (
        "REJECT",
        "Low overall opportunity."
    )


# ============================================================
# LOAD STORIES
# ============================================================

print("=" * 70)
print("       OPPORTUNITY RANKING ENGINE v2.1")
print("=" * 70)

print()
print("Project root:")
print(BASE_DIR)

print()
print("Input file:")
print(INPUT_FILE)

print()


if not os.path.isfile(
    INPUT_FILE
):

    print("=" * 70)
    print("ERROR: INPUT FILE NOT FOUND")
    print("=" * 70)

    print()
    print(
        "Expected file:"
    )

    print(
        INPUT_FILE
    )

    print()
    print(
        "Run this first:"
    )

    print(
        "python agent\\story_understanding_engine.py"
    )

    raise SystemExit(1)


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as file:

    data = json.load(
        file
    )


stories = data.get(
    "results",
    []
)


print(
    "Stories received:",
    len(stories)
)

print(
    "Channel:",
    CHANNEL_NICHE
)

print(
    "Target market:",
    TARGET_MARKET
)

print()


# ============================================================
# PROCESS
# ============================================================

ranked = []


for index, item in enumerate(
    stories,
    start=1
):

    title = item.get(
        "news_title",
        ""
    )


    story = item.get(
        "story",
        {}
    )


    signal = item.get(
        "youtube_signal",
        {}
    )


    demand = youtube_demand_score(
        signal
    )


    median = median_view_score(
        signal
    )


    recent = recent_interest_score(
        signal
    )


    competition_opportunity_score = (
        competition_opportunity(
            signal
        )
    )


    actual_competition = (
        100
        -
        competition_opportunity_score
    )


    content_gap = content_gap_score(
        demand,
        actual_competition
    )


    us = us_relevance_score(
        title,
        story
    )


    strength = story_strength(
        title,
        story
    )


    money = money_potential(
        title,
        story
    )


    evergreen = evergreen_score(
        title,
        story
    )


    trend = trend_potential(
        title,
        signal
    )


    niche = niche_relevance(
        title,
        story
    )


    scores = {

        "youtube_demand":
            demand,

        "median_views":
            median,

        "recent_interest":
            recent,

        "competition_opportunity":
            competition_opportunity_score,

        "content_gap":
            content_gap,

        "us_relevance":
            us,

        "story_strength":
            strength,

        "money_potential":
            money,

        "evergreen_value":
            evergreen,

        "trend_potential":
            trend,

        "niche_relevance":
            niche

    }


    total = calculate_final_score(
        scores
    )


    status, reason = make_decision(
        total,
        niche,
        us
    )


    ranked.append({

        "news_title":
            title,

        "core_subject":
            story.get(
                "core_subject",
                ""
            ),

        "what_happened":
            story.get(
                "what_happened",
                ""
            ),

        "why_it_matters":
            story.get(
                "why_it_matters",
                ""
            ),

        "money_angle":
            story.get(
                "money_angle",
                ""
            ),

        "risk_or_conflict":
            story.get(
                "risk_or_conflict",
                ""
            ),

        "opportunity":
            story.get(
                "opportunity",
                ""
            ),

        "recommended_story_direction":
            story.get(
                "recommended_story_direction",
                ""
            ),

        "youtube_signal":
            signal,

        "scores":
            scores,

        "final_score":
            total,

        "decision":
            status,

        "decision_reason":
            reason

    })


# ============================================================
# SORT
# ============================================================

ranked.sort(
    key=lambda item:
        item["final_score"],
    reverse=True
)


# ============================================================
# ADD RANK
# ============================================================

for rank, item in enumerate(
    ranked,
    start=1
):

    item[
        "verified_rank"
    ] = rank


# ============================================================
# SAVE JSON
# ============================================================

output_data = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Opportunity Ranking Engine v2.1",

    "channel":
        CHANNEL_NICHE,

    "target_market":
        TARGET_MARKET,

    "stories_analyzed":
        len(ranked),

    "weights":
        WEIGHTS,

    "results":
        ranked

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        output_data,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# SAVE TEXT REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "OPPORTUNITY RANKING ENGINE v2.1\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )

    file.write(
        "Channel: "
        + CHANNEL_NICHE
        + "\n"
    )

    file.write(
        "Target Market: "
        + TARGET_MARKET
        + "\n\n"
    )


    for item in ranked:

        scores = item[
            "scores"
        ]


        file.write(
            f"RANK #{item['verified_rank']}\n"
        )

        file.write(
            f"Score: "
            f"{item['final_score']}/100\n"
        )

        file.write(
            f"Decision: "
            f"{item['decision']}\n"
        )

        file.write(
            f"Title: "
            f"{item['news_title']}\n"
        )

        file.write(
            f"Subject: "
            f"{item['core_subject']}\n"
        )

        file.write(
            f"Demand: "
            f"{scores['youtube_demand']}\n"
        )

        file.write(
            f"Median Views Score: "
            f"{scores['median_views']}\n"
        )

        file.write(
            f"Recent Interest: "
            f"{scores['recent_interest']}\n"
        )

        file.write(
            f"Competition Opportunity: "
            f"{scores['competition_opportunity']}\n"
        )

        file.write(
            f"Content Gap: "
            f"{scores['content_gap']}\n"
        )

        file.write(
            f"US Relevance: "
            f"{scores['us_relevance']}\n"
        )

        file.write(
            f"Story Strength: "
            f"{scores['story_strength']}\n"
        )

        file.write(
            f"Money Potential: "
            f"{scores['money_potential']}\n"
        )

        file.write(
            f"Evergreen Value: "
            f"{scores['evergreen_value']}\n"
        )

        file.write(
            f"Trend Potential: "
            f"{scores['trend_potential']}\n"
        )

        file.write(
            f"Niche Relevance: "
            f"{scores['niche_relevance']}\n"
        )

        file.write(
            f"Reason: "
            f"{item['decision_reason']}\n"
        )

        file.write(
            "Story Direction: "
            + item[
                "recommended_story_direction"
            ]
            + "\n"
        )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# CONSOLE RESULTS
# ============================================================

print("=" * 70)
print("RANKING COMPLETE")
print("=" * 70)

print()

print(
    f"{'RANK':<7}"
    f"{'SCORE':<10}"
    f"{'STATUS':<13}"
    f"TITLE"
)

print(
    "-" * 70
)


for item in ranked:

    title = item[
        "news_title"
    ]


    if len(title) > 50:

        title = (
            title[:47]
            + "..."
        )


    print(
        f"{item['verified_rank']:<7}"
        f"{item['final_score']:<10.2f}"
        f"{item['decision']:<13}"
        f"{title}"
    )


# ============================================================
# FILE LOCATIONS
# ============================================================

print()

print("=" * 70)
print("FILES CREATED")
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
    "REPORT:"
)

print(
    REPORT_FILE
)


# ============================================================
# TOP 5
# ============================================================

print()

print("=" * 70)
print("TOP 5 CURRENT OPPORTUNITIES")
print("=" * 70)

print()


for item in ranked[:5]:

    print(
        f"{item['verified_rank']}. "
        f"{item['news_title']}"
    )

    print(
        f"   Score: "
        f"{item['final_score']}/100"
    )

    print(
        f"   Status: "
        f"{item['decision']}"
    )

    print()


# ============================================================
# FINISHED
# ============================================================

print("=" * 70)
print("ENGINE FINISHED SUCCESSFULLY")
print("=" * 70)