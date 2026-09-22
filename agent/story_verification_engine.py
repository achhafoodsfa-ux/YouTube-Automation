import os
import json
import re
import math
from datetime import datetime, timezone


# ============================================================
# STORY VERIFICATION & SCORING ENGINE v1.0
# ============================================================

INPUT_FILE = (
    "research/story_understanding/"
    "story_understanding_results.json"
)

OUTPUT_DIR = (
    "research/story_verification"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_verification_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_verification_report.txt"
)

TOP_RESULTS = 15


# ============================================================
# SETTINGS
# ============================================================

# Channel constitution
CHANNEL_NICHE = "AI & Future Technology"
TARGET_MARKET = "United States"

# Minimum acceptable scores
MIN_STORY_SCORE = 45
MIN_US_RELEVANCE = 40

# Weighting
WEIGHTS = {
    "demand": 25,
    "competition": 15,
    "content_gap": 15,
    "audience_relevance": 15,
    "story_strength": 10,
    "freshness": 8,
    "evergreen": 5,
    "money_potential": 7
}


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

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
    print("Run this first:")
    print(
        "python agent\\story_understanding_engine.py"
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
        min(
            maximum,
            value
        )
    )


def normalize_log(value, low, high):

    """
    Converts large view counts into 0-100
    using logarithmic scaling.
    """

    try:
        value = float(value)

    except Exception:

        return 0

    if value <= 0:

        return 0

    log_value = math.log10(
        value
    )

    log_low = math.log10(
        max(low, 1)
    )

    log_high = math.log10(
        max(high, 10)
    )

    if log_high == log_low:

        return 50

    score = (
        (log_value - log_low)
        /
        (log_high - log_low)
    ) * 100

    return clamp(
        score
    )


def word_count(text):

    if not text:

        return 0

    return len(
        re.findall(
            r"\b\w+\b",
            str(text)
        )
    )


def contains_any(text, words):

    text = str(
        text or ""
    ).lower()

    return any(
        word in text
        for word in words
    )


# ============================================================
# DEMAND SCORE
# ============================================================

def calculate_demand(signal):

    demand = clamp(
        signal.get(
            "demand",
            0
        )
    )

    median_views = signal.get(
        "median_views",
        0
    )

    recent_videos = signal.get(
        "recent_videos",
        0
    )

    highest_views = signal.get(
        "highest_views",
        0
    )


    median_score = normalize_log(
        median_views,
        100,
        5000000
    )

    highest_score = normalize_log(
        highest_views,
        1000,
        50000000
    )

    recent_score = clamp(
        recent_videos * 12
    )


    score = (

        demand * 0.45
        +
        median_score * 0.30
        +
        highest_score * 0.15
        +
        recent_score * 0.10

    )

    return round(
        clamp(score),
        2
    )


# ============================================================
# COMPETITION SCORE
# ============================================================

def calculate_competition(signal):

    competition = clamp(
        signal.get(
            "competition",
            0
        )
    )

    return round(
        competition,
        2
    )


# ============================================================
# CONTENT GAP
# ============================================================

def calculate_content_gap(
    demand,
    competition
):

    """
    High demand + lower competition
    = stronger opportunity.
    """

    gap = (

        demand * 0.60
        +
        (100 - competition) * 0.40

    )

    return round(
        clamp(gap),
        2
    )


# ============================================================
# FRESHNESS
# ============================================================

def calculate_freshness(
    signal,
    title
):

    recent_videos = signal.get(
        "recent_videos",
        0
    )

    title = str(
        title or ""
    ).lower()


    score = 20


    if recent_videos >= 10:

        score += 45

    elif recent_videos >= 5:

        score += 35

    elif recent_videos >= 2:

        score += 25

    elif recent_videos >= 1:

        score += 15


    fresh_words = [

        "new",
        "launch",
        "launches",
        "latest",
        "today",
        "recent",
        "2026",
        "funding",
        "valued",
        "raises",
        "raised",
        "announces",
        "announced",
        "exclusive"

    ]


    for word in fresh_words:

        if word in title:

            score += 5

            break


    return round(
        clamp(score),
        2
    )


# ============================================================
# MONEY POTENTIAL
# ============================================================

def calculate_money_potential(
    title,
    story
):

    text = (

        str(title)
        +
        " "
        +
        str(
            story.get(
                "money_angle",
                ""
            )
        )
        +
        " "
        +
        str(
            story.get(
                "opportunity",
                ""
            )
        )

    ).lower()


    score = 30


    high_value_terms = [

        "business",
        "investment",
        "investor",
        "funding",
        "revenue",
        "profit",
        "valuation",
        "billion",
        "million",
        "enterprise",
        "startup",
        "company",
        "finance",
        "market",
        "cloud",
        "data center",
        "automation",
        "saas",
        "ai agent",
        "advertising"

    ]


    medium_value_terms = [

        "robotics",
        "technology",
        "software",
        "platform",
        "product",
        "future",
        "innovation"

    ]


    high_matches = sum(
        1
        for word in high_value_terms
        if word in text
    )

    medium_matches = sum(
        1
        for word in medium_value_terms
        if word in text
    )


    score += (
        high_matches * 7
    )

    score += (
        medium_matches * 3
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# STORY STRENGTH
# ============================================================

def calculate_story_strength(
    title,
    story
):

    score = 20


    what_happened = story.get(
        "what_happened",
        ""
    )

    why_matters = story.get(
        "why_it_matters",
        ""
    )

    conflict = story.get(
        "risk_or_conflict",
        ""
    )

    opportunity = story.get(
        "opportunity",
        ""
    )


    # Information density

    fields = [

        what_happened,
        why_matters,
        conflict,
        opportunity

    ]


    for field in fields:

        if word_count(field) >= 8:

            score += 8


    # Storytelling triggers

    combined = (

        str(title)
        +
        " "
        +
        " ".join(
            str(x)
            for x in fields
        )

    ).lower()


    strong_terms = [

        "why",
        "how",
        "problem",
        "challenge",
        "risk",
        "change",
        "competition",
        "billion",
        "million",
        "funding",
        "valuation",
        "breakthrough",
        "new",
        "future",
        "liability",
        "strategy"

    ]


    matches = sum(

        1
        for word in strong_terms
        if word in combined

    )


    score += (
        matches * 3
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# NICHE RELEVANCE
# ============================================================

def calculate_niche_relevance(
    title,
    story
):

    text = (

        str(title)
        +
        " "
        +
        str(
            story.get(
                "core_subject",
                ""
            )
        )
        +
        " "
        +
        str(
            story.get(
                "what_happened",
                ""
            )
        )

    ).lower()


    ai_terms = [

        "ai",
        "artificial intelligence",
        "agent",
        "automation",
        "machine learning",
        "robotics",
        "robot",
        "generative",
        "chatgpt",
        "openai",
        "google",
        "meta",
        "nvidia",
        "cloud",
        "data center",
        "software",
        "technology",
        "startup"

    ]


    matches = sum(

        1
        for term in ai_terms
        if term in text

    )


    score = 25 + (
        matches * 10
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# US AUDIENCE RELEVANCE
# ============================================================

def calculate_us_relevance(
    title,
    story
):

    text = (

        str(title)
        +
        " "
        +
        str(
            story.get(
                "core_subject",
                ""
            )
        )
        +
        " "
        +
        str(
            story.get(
                "why_it_matters",
                ""
            )
        )

    ).lower()


    score = 30


    direct_us_terms = [

        "us",
        "u.s.",
        "america",
        "american",
        "united states",
        "silicon valley",
        "nvidia",
        "openai",
        "google",
        "microsoft",
        "meta",
        "amazon",
        "apple"

    ]


    global_terms = [

        "global",
        "world",
        "international",
        "enterprise",
        "business"

    ]


    local_non_us_terms = [

        "african",
        "africa",
        "mexico",
        "mexican",
        "saudi",
        "arabia",
        "european",
        "europe",
        "uk",
        "british"

    ]


    direct_matches = sum(

        1
        for term in direct_us_terms
        if term in text

    )


    global_matches = sum(

        1
        for term in global_terms
        if term in text

    )


    non_us_matches = sum(

        1
        for term in local_non_us_terms
        if term in text

    )


    score += (
        direct_matches * 10
    )

    score += (
        global_matches * 4
    )

    score -= (
        non_us_matches * 12
    )


    return round(
        clamp(score),
        2
    )


# ============================================================
# EVERGREEN
# ============================================================

def calculate_evergreen(
    title,
    story
):

    text = (

        str(title)
        +
        " "
        +
        str(
            story.get(
                "why_it_matters",
                ""
            )
        )
        +
        " "
        +
        str(
            story.get(
                "recommended_story_direction",
                ""
            )
        )

    ).lower()


    score = 40


    evergreen_terms = [

        "why",
        "how",
        "business model",
        "strategy",
        "explained",
        "future",
        "investment",
        "automation",
        "leadership",
        "technology",
        "economics",
        "industry",
        "market"

    ]


    news_only_terms = [

        "today",
        "this week",
        "breaking",
        "announced",
        "launches",
        "just raised",
        "latest"

    ]


    for term in evergreen_terms:

        if term in text:

            score += 4


    for term in news_only_terms:

        if term in text:

            score -= 5


    return round(
        clamp(score),
        2
    )


# ============================================================
# FINAL OPPORTUNITY SCORE
# ============================================================

def calculate_final_score(scores):

    final_score = (

        scores["demand"]
        * WEIGHTS["demand"]
        / 100

        +

        (100 - scores["competition"])
        * WEIGHTS["competition"]
        / 100

        +

        scores["content_gap"]
        * WEIGHTS["content_gap"]
        / 100

        +

        scores["audience_relevance"]
        * WEIGHTS["audience_relevance"]
        / 100

        +

        scores["story_strength"]
        * WEIGHTS["story_strength"]
        / 100

        +

        scores["freshness"]
        * WEIGHTS["freshness"]
        / 100

        +

        scores["evergreen"]
        * WEIGHTS["evergreen"]
        / 100

        +

        scores["money_potential"]
        * WEIGHTS["money_potential"]
        / 100

    )


    return round(
        clamp(final_score),
        2
    )


# ============================================================
# DECISION
# ============================================================

def make_decision(
    score,
    us_relevance,
    niche_relevance,
    story
):

    if niche_relevance < 40:

        return (
            "REJECT",
            "Outside the locked channel niche."
        )


    if us_relevance < MIN_US_RELEVANCE:

        return (
            "REJECT",
            "Weak US audience relevance."
        )


    if score >= 70:

        return (
            "STRONG",
            "High-potential story."
        )


    if score >= 60:

        return (
            "GOOD",
            "Promising story worth deeper validation."
        )


    if score >= MIN_STORY_SCORE:

        return (
            "WATCH",
            "Potential exists but more validation is needed."
        )


    return (
        "REJECT",
        "Overall opportunity is too weak."
    )


# ============================================================
# PROCESS
# ============================================================

verified_results = []


print("=" * 70)
print("       STORY VERIFICATION & SCORING ENGINE v1.0")
print("=" * 70)

print()

print(
    "Stories received:",
    len(results)
)

print(
    "Channel:",
    CHANNEL_NICHE
)

print(
    "Market:",
    TARGET_MARKET
)

print()


for index, item in enumerate(
    results,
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


    demand = calculate_demand(
        signal
    )

    competition = calculate_competition(
        signal
    )

    content_gap = calculate_content_gap(
        demand,
        competition
    )

    audience_relevance = calculate_us_relevance(
        title,
        story
    )

    niche_relevance = calculate_niche_relevance(
        title,
        story
    )

    story_strength = calculate_story_strength(
        title,
        story
    )

    freshness = calculate_freshness(
        signal,
        title
    )

    evergreen = calculate_evergreen(
        title,
        story
    )

    money_potential = calculate_money_potential(
        title,
        story
    )


    scores = {

        "demand":
            demand,

        "competition":
            competition,

        "content_gap":
            content_gap,

        "audience_relevance":
            audience_relevance,

        "niche_relevance":
            niche_relevance,

        "story_strength":
            story_strength,

        "freshness":
            freshness,

        "evergreen":
            evergreen,

        "money_potential":
            money_potential

    }


    final_score = calculate_final_score(
        scores
    )


    decision, reason = make_decision(

        final_score,

        audience_relevance,

        niche_relevance,

        story

    )


    verified = {

        "original_rank":
            item.get(
                "rank",
                index
            ),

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

        "recommended_story_direction":
            story.get(
                "recommended_story_direction",
                ""
            ),

        "scores":
            scores,

        "final_opportunity_score":
            final_score,

        "decision":
            decision,

        "decision_reason":
            reason

    }


    verified_results.append(
        verified
    )


# ============================================================
# SORT
# ============================================================

verified_results.sort(

    key=lambda x:
        x["final_opportunity_score"],

    reverse=True

)


# ============================================================
# ADD FINAL RANK
# ============================================================

for rank, item in enumerate(
    verified_results,
    start=1
):

    item[
        "verified_rank"
    ] = rank


# ============================================================
# SAVE JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Story Verification & Scoring Engine v1.0",

    "channel":
        CHANNEL_NICHE,

    "target_market":
        TARGET_MARKET,

    "stories_analyzed":
        len(verified_results),

    "results":
        verified_results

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
        "STORY VERIFICATION & SCORING REPORT\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )


    for item in verified_results:

        scores = item[
            "scores"
        ]


        file.write(
            f"RANK #{item['verified_rank']}\n"
        )

        file.write(
            f"Title: {item['news_title']}\n"
        )

        file.write(
            f"Subject: {item['core_subject']}\n"
        )

        file.write(
            f"Decision: {item['decision']}\n"
        )

        file.write(
            f"Final Score: "
            f"{item['final_opportunity_score']}/100\n"
        )

        file.write(
            f"Demand: "
            f"{scores['demand']}\n"
        )

        file.write(
            f"Competition: "
            f"{scores['competition']}\n"
        )

        file.write(
            f"Content Gap: "
            f"{scores['content_gap']}\n"
        )

        file.write(
            f"US Relevance: "
            f"{scores['audience_relevance']}\n"
        )

        file.write(
            f"Niche Relevance: "
            f"{scores['niche_relevance']}\n"
        )

        file.write(
            f"Story Strength: "
            f"{scores['story_strength']}\n"
        )

        file.write(
            f"Freshness: "
            f"{scores['freshness']}\n"
        )

        file.write(
            f"Evergreen: "
            f"{scores['evergreen']}\n"
        )

        file.write(
            f"Money Potential: "
            f"{scores['money_potential']}\n"
        )

        file.write(
            f"Reason: "
            f"{item['decision_reason']}\n"
        )

        file.write(
            f"Direction: "
            f"{item['recommended_story_direction']}\n"
        )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# CONSOLE OUTPUT
# ============================================================

print("=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)

print()

print(
    f"{'RANK':<6}"
    f"{'SCORE':<9}"
    f"{'DECISION':<10}"
    f"TITLE"
)

print("-" * 70)


for item in verified_results:

    title = item[
        "news_title"
    ]

    if len(title) > 55:

        title = title[:52] + "..."


    print(

        f"{item['verified_rank']:<6}"
        f"{item['final_opportunity_score']:<9.2f}"
        f"{item['decision']:<10}"
        f"{title}"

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