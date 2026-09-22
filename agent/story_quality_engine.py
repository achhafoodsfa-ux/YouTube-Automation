import os
import json
import re
from datetime import datetime, timezone

# ============================================================
# STORY QUALITY & FACT VERIFICATION ENGINE v1.0
# ============================================================
# Purpose:
# Evaluate shortlisted YouTube stories using measurable
# story-quality signals.
#
# No Ollama required.
# No internet required.
# Uses existing research files.
#
# Output:
# research/story_quality/story_quality_results.json
# research/story_quality/story_quality_report.txt
# ============================================================

BASE_DIR = os.getcwd()

INPUT_FILE = os.path.join(
    BASE_DIR,
    "research",
    "opportunity_ranking",
    "opportunity_ranking_results.json"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "research",
    "story_quality"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_quality_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "story_quality_report.txt"
)

CHANNEL_NICHE = "AI & Future Technology"
TARGET_MARKET = "United States"

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# HELPERS
# ============================================================

def clamp(value, minimum=0, maximum=100):
    try:
        value = float(value)
    except Exception:
        value = 0

    return max(minimum, min(maximum, value))


def text_words(text):
    return len(
        re.findall(
            r"\b[a-zA-Z0-9]+\b",
            str(text or "")
        )
    )


def contains_any(text, terms):
    text = str(text or "").lower()

    for term in terms:
        if term.lower() in text:
            return True

    return False


def count_terms(text, terms):
    text = str(text or "").lower()

    count = 0

    for term in terms:
        if term.lower() in text:
            count += 1

    return count


# ============================================================
# STORY SUBJECT QUALITY
# ============================================================

def niche_relevance(title, story):
    text = " ".join([
        str(title),
        str(story.get("core_subject", "")),
        str(story.get("what_happened", "")),
        str(story.get("why_it_matters", ""))
    ]).lower()

    strong_terms = [
        "artificial intelligence",
        "ai",
        "ai agent",
        "agent",
        "automation",
        "machine learning",
        "generative ai",
        "robotics",
        "robot",
        "openai",
        "nvidia",
        "google",
        "microsoft",
        "meta",
        "amazon",
        "cloud",
        "data center",
        "software",
        "technology",
        "startup"
    ]

    matches = count_terms(
        text,
        strong_terms
    )

    if matches >= 6:
        return 100

    if matches >= 4:
        return 90

    if matches >= 3:
        return 80

    if matches >= 2:
        return 70

    if matches >= 1:
        return 55

    return 20


# ============================================================
# ENTITY / COMPANY STRENGTH
# ============================================================

def entity_strength(title, story):
    text = " ".join([
        str(title),
        str(story.get("who_is_involved", "")),
        str(story.get("core_subject", ""))
    ]).lower()

    major_entities = [
        "openai",
        "nvidia",
        "google",
        "microsoft",
        "meta",
        "amazon",
        "apple",
        "tesla",
        "anthropic",
        "xai",
        "sam altman",
        "elon musk",
        "jeff dean",
        "mark zuckerberg",
        "deepmind",
        "chatgpt"
    ]

    known_companies = [
        "startup",
        "company",
        "business",
        "investor",
        "fund",
        "enterprise"
    ]

    major = count_terms(
        text,
        major_entities
    )

    business = count_terms(
        text,
        known_companies
    )

    score = 25

    score += major * 18
    score += business * 6

    return clamp(score)


# ============================================================
# MONEY / BUSINESS IMPACT
# ============================================================

def money_impact(title, story):
    text = " ".join([
        str(title),
        str(story.get("money_angle", "")),
        str(story.get("why_it_matters", "")),
        str(story.get("opportunity", ""))
    ]).lower()

    high_value = [
        "billion",
        "million",
        "valuation",
        "funding",
        "investment",
        "revenue",
        "profit",
        "market",
        "enterprise",
        "business",
        "startup",
        "investor",
        "data center",
        "cloud",
        "advertising",
        "saas",
        "automation"
    ]

    matches = count_terms(
        text,
        high_value
    )

    score = 20 + matches * 7

    return clamp(score)


# ============================================================
# STORY DEPTH
# ============================================================

def story_depth(story):
    fields = [
        "what_happened",
        "who_is_involved",
        "why_it_matters",
        "money_angle",
        "risk_or_conflict",
        "opportunity",
        "recommended_story_direction"
    ]

    score = 0

    for field in fields:

        value = str(
            story.get(field, "")
        ).strip()

        words = text_words(value)

        if words >= 20:
            score += 12

        elif words >= 10:
            score += 8

        elif words >= 5:
            score += 4

    return clamp(score)


# ============================================================
# CONFLICT / TENSION
# ============================================================

def conflict_score(title, story):
    text = " ".join([
        str(title),
        str(story.get("risk_or_conflict", "")),
        str(story.get("why_it_matters", ""))
    ]).lower()

    conflict_terms = [
        "risk",
        "problem",
        "challenge",
        "conflict",
        "competition",
        "battle",
        "liability",
        "lawsuit",
        "controversy",
        "threat",
        "crisis",
        "loss",
        "burning money",
        "broke",
        "regulation",
        "regulatory",
        "uncertainty",
        "disruption"
    ]

    matches = count_terms(
        text,
        conflict_terms
    )

    score = 20 + matches * 8

    return clamp(score)


# ============================================================
# CURIOSITY / CLICK POTENTIAL
# ============================================================

def curiosity_score(title):
    title = str(title or "").lower()

    curiosity_terms = [
        "why",
        "how",
        "what",
        "could",
        "actually",
        "secret",
        "truth",
        "problem",
        "risk",
        "future",
        "billion",
        "million",
        "exclusive",
        "nobody",
        "everyone",
        "except",
        "valued",
        "winning",
        "losing",
        "changed",
        "challenge"
    ]

    matches = count_terms(
        title,
        curiosity_terms
    )

    score = 30 + matches * 7

    return clamp(score)


# ============================================================
# US AUDIENCE RELEVANCE
# ============================================================

def us_relevance(title, story):
    text = " ".join([
        str(title),
        str(story.get("core_subject", "")),
        str(story.get("what_happened", "")),
        str(story.get("why_it_matters", ""))
    ]).lower()

    strong_us = [
        "united states",
        "u.s.",
        "america",
        "american",
        "silicon valley",
        "openai",
        "nvidia",
        "google",
        "microsoft",
        "meta",
        "amazon",
        "apple",
        "tesla",
        "anthropic"
    ]

    global_terms = [
        "global",
        "world",
        "international",
        "enterprise",
        "technology",
        "business",
        "market"
    ]

    foreign_focus = [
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

    strong = count_terms(
        text,
        strong_us
    )

    global_count = count_terms(
        text,
        global_terms
    )

    foreign = count_terms(
        text,
        foreign_focus
    )

    score = 45

    score += strong * 10
    score += global_count * 3
    score -= foreign * 8

    return clamp(score)


# ============================================================
# ORIGINALITY POTENTIAL
# ============================================================

def originality_score(title, story):
    text = " ".join([
        str(title),
        str(story.get("recommended_story_direction", "")),
        str(story.get("why_it_matters", "")),
        str(story.get("risk_or_conflict", ""))
    ]).lower()

    deeper_terms = [
        "why",
        "how",
        "economics",
        "strategy",
        "business model",
        "risk",
        "future",
        "impact",
        "competition",
        "liability",
        "revenue",
        "profit",
        "industry",
        "market",
        "shift"
    ]

    matches = count_terms(
        text,
        deeper_terms
    )

    score = 35 + matches * 5

    return clamp(score)


# ============================================================
# VISUAL STORY POTENTIAL
# ============================================================

def visual_potential(title, story):
    text = " ".join([
        str(title),
        str(story.get("what_happened", "")),
        str(story.get("who_is_involved", "")),
        str(story.get("recommended_story_direction", ""))
    ]).lower()

    visual_terms = [
        "company",
        "startup",
        "robot",
        "robotics",
        "ai",
        "agent",
        "data center",
        "server",
        "computer",
        "software",
        "office",
        "investor",
        "market",
        "factory",
        "technology",
        "funding",
        "valuation"
    ]

    matches = count_terms(
        text,
        visual_terms
    )

    score = 25 + matches * 6

    return clamp(score)


# ============================================================
# STORY FORMAT POTENTIAL
# ============================================================

def documentary_potential(title, story):
    text = " ".join([
        str(title),
        str(story.get("what_happened", "")),
        str(story.get("why_it_matters", "")),
        str(story.get("risk_or_conflict", "")),
        str(story.get("recommended_story_direction", ""))
    ]).lower()

    documentary_terms = [
        "history",
        "began",
        "started",
        "rise",
        "growth",
        "competition",
        "strategy",
        "problem",
        "challenge",
        "future",
        "industry",
        "business",
        "company",
        "market",
        "shift",
        "change"
    ]

    matches = count_terms(
        text,
        documentary_terms
    )

    score = 30 + matches * 5

    return clamp(score)


# ============================================================
# FINAL QUALITY SCORE
# ============================================================

def final_quality_score(scores):

    weights = {
        "niche_relevance": 18,
        "entity_strength": 10,
        "money_impact": 12,
        "story_depth": 15,
        "conflict": 10,
        "curiosity": 10,
        "us_relevance": 10,
        "originality": 7,
        "visual_potential": 4,
        "documentary_potential": 4
    }

    total = 0

    for key, weight in weights.items():

        total += (
            scores.get(key, 0)
            * weight
            / 100
        )

    return round(
        clamp(total),
        2
    )


# ============================================================
# DECISION
# ============================================================

def decision(score):

    if score >= 75:
        return (
            "APPROVE",
            "Excellent story candidate."
        )

    if score >= 65:
        return (
            "STRONG",
            "Strong story candidate."
        )

    if score >= 55:
        return (
            "PROMISING",
            "Promising story; requires source validation."
        )

    if score >= 45:
        return (
            "WATCH",
            "Potential story but needs stronger evidence."
        )

    return (
        "REJECT",
        "Story quality is too weak."
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("       STORY QUALITY & FACT VERIFICATION ENGINE v1.0")
print("=" * 70)
print()

print("Project root:")
print(BASE_DIR)
print()

print("Input:")
print(INPUT_FILE)
print()

if not os.path.isfile(INPUT_FILE):

    print("=" * 70)
    print("ERROR: INPUT FILE NOT FOUND")
    print("=" * 70)

    print()
    print("Expected:")
    print(INPUT_FILE)

    raise SystemExit(1)


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as file:

    data = json.load(file)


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
# PROCESS STORIES
# ============================================================

results = []

for index, item in enumerate(
    stories,
    start=1
):

    title = item.get(
        "news_title",
        ""
    )

    story = {
        "core_subject":
            item.get(
                "core_subject",
                ""
            ),

        "what_happened":
            item.get(
                "what_happened",
                ""
            ),

        "who_is_involved":
            item.get(
                "who_is_involved",
                ""
            ),

        "why_it_matters":
            item.get(
                "why_it_matters",
                ""
            ),

        "money_angle":
            item.get(
                "money_angle",
                ""
            ),

        "risk_or_conflict":
            item.get(
                "risk_or_conflict",
                ""
            ),

        "opportunity":
            item.get(
                "opportunity",
                ""
            ),

        "recommended_story_direction":
            item.get(
                "recommended_story_direction",
                ""
            )
    }

    signal = item.get(
        "youtube_signal",
        {}
    )

    scores = {

        "niche_relevance":
            niche_relevance(
                title,
                story
            ),

        "entity_strength":
            entity_strength(
                title,
                story
            ),

        "money_impact":
            money_impact(
                title,
                story
            ),

        "story_depth":
            story_depth(
                story
            ),

        "conflict":
            conflict_score(
                title,
                story
            ),

        "curiosity":
            curiosity_score(
                title
            ),

        "us_relevance":
            us_relevance(
                title,
                story
            ),

        "originality":
            originality_score(
                title,
                story
            ),

        "visual_potential":
            visual_potential(
                title,
                story
            ),

        "documentary_potential":
            documentary_potential(
                title,
                story
            )
    }

    quality = final_quality_score(
        scores
    )

    status, reason = decision(
        quality
    )

    result = {

        "news_title":
            title,

        "core_subject":
            story[
                "core_subject"
            ],

        "story":
            story,

        "youtube_signal":
            signal,

        "quality_scores":
            scores,

        "story_quality_score":
            quality,

        "decision":
            status,

        "decision_reason":
            reason
    }

    results.append(
        result
    )

    print(
        f"{index:02d}. "
        f"{quality:5.2f} "
        f"{status:<10} "
        f"{title[:70]}"
    )


# ============================================================
# SORT
# ============================================================

results.sort(
    key=lambda x:
        x[
            "story_quality_score"
        ],
    reverse=True
)


for rank, item in enumerate(
    results,
    start=1
):

    item[
        "quality_rank"
    ] = rank


# ============================================================
# JSON OUTPUT
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Story Quality & Fact Verification Engine v1.0",

    "channel":
        CHANNEL_NICHE,

    "target_market":
        TARGET_MARKET,

    "stories_analyzed":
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
# REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "STORY QUALITY & FACT VERIFICATION ENGINE v1.0\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )

    file.write(
        f"Channel: {CHANNEL_NICHE}\n"
    )

    file.write(
        f"Target Market: {TARGET_MARKET}\n"
    )

    file.write(
        f"Stories Analyzed: {len(results)}\n\n"
    )

    for item in results:

        file.write(
            f"RANK #{item['quality_rank']}\n"
        )

        file.write(
            f"Score: "
            f"{item['story_quality_score']}/100\n"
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
            f"{item['core_subject']}\n\n"
        )

        file.write(
            "QUALITY SCORES\n"
        )

        for key, value in item[
            "quality_scores"
        ].items():

            file.write(
                f"  {key}: {value}\n"
            )

        file.write("\n")

        file.write(
            "Decision reason: "
            + item[
                "decision_reason"
            ]
            + "\n"
        )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# FINAL OUTPUT
# ============================================================

print()
print("=" * 70)
print("STORY QUALITY ANALYSIS COMPLETE")
print("=" * 70)

print()

print(
    f"{'RANK':<7}"
    f"{'SCORE':<10}"
    f"{'STATUS':<12}"
    f"TITLE"
)

print("-" * 70)

for item in results:

    title = item[
        "news_title"
    ]

    if len(title) > 55:
        title = (
            title[:52]
            + "..."
        )

    print(
        f"{item['quality_rank']:<7}"
        f"{item['story_quality_score']:<10.2f}"
        f"{item['decision']:<12}"
        f"{title}"
    )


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

print()

print("=" * 70)
print("TOP 5 STORY QUALITY CANDIDATES")
print("=" * 70)

print()

for item in results[:5]:

    print(
        f"{item['quality_rank']}. "
        f"{item['news_title']}"
    )

    print(
        f"   Score: "
        f"{item['story_quality_score']}/100"
    )

    print(
        f"   Status: "
        f"{item['decision']}"
    )

    print()


print("=" * 70)
print("ENGINE FINISHED SUCCESSFULLY")
print("=" * 70)