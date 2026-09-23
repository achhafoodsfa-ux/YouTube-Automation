import os
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

# ============================================================
# SOURCE VERIFICATION ENGINE v2.0
# ============================================================
# Purpose:
# Build a reliable verification queue for shortlisted stories.
#
# IMPORTANT:
# v1 depended on Google News RSS and returned 0 sources.
#
# v2:
# - DOES NOT use Google News RSS
# - DOES NOT mark search failures as weak stories
# - Separates "SEARCH_FAILED" from "WEAK"
# - Builds verification queries
# - Extracts entities / money / event signals
# - Creates a structured verification queue
#
# This is a preparation layer before final web verification.
# ============================================================

BASE_DIR = os.getcwd()

INPUT_FILE = os.path.join(
    BASE_DIR,
    "research",
    "youtube_competition",
    "youtube_competition_results_v2.json"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "research",
    "source_verification_v2"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "source_verification_queue.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "source_verification_queue_report.txt"
)

CHANNEL_NICHE = "AI & Future Technology"
TARGET_MARKET = "United States"

MAX_STORIES = 15

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# BASIC HELPERS
# ============================================================

def clean_text(text):
    text = str(text or "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def words(text):
    return re.findall(
        r"\b[a-zA-Z0-9]+\b",
        clean_text(text).lower()
    )


def contains(text, term):
    return term.lower() in clean_text(text).lower()


def count_terms(text, terms):

    text = clean_text(text).lower()

    return sum(
        1
        for term in terms
        if term.lower() in text
    )


# ============================================================
# TITLE NORMALIZATION
# ============================================================

def normalize_title(title):

    title = clean_text(title)

    # Remove common publisher suffixes
    publishers = [
        " - Gadget Review",
        " - Tech Funding News",
        " - LinkedIn",
        " - Harvard Business Review",
        " - Mexico Business News",
        " - SiliconANGLE",
        " - Yahoo Finance",
        " - McKinsey & Company",
        " - businesswire.com"
    ]

    for publisher in publishers:

        if title.lower().endswith(
            publisher.lower()
        ):

            title = title[
                :-len(publisher)
            ].strip()

    return title


# ============================================================
# ENTITY DETECTION
# ============================================================

def detect_entities(title, story):

    text = " ".join([
        title,
        story.get(
            "core_subject",
            ""
        ),
        story.get(
            "what_happened",
            ""
        ),
        story.get(
            "who_is_involved",
            ""
        )
    ])

    known_entities = [
        "OpenAI",
        "NVIDIA",
        "Google",
        "Microsoft",
        "Meta",
        "Amazon",
        "Apple",
        "Anthropic",
        "xAI",
        "Tesla",
        "Sierra",
        "Jeff Dean",
        "Sam Altman",
        "Jensen Huang",
        "Mark Zuckerberg",
        "Faraday Future",
        "Robotics",
        "AI startups",
        "AI agents"
    ]

    found = []

    lower_text = text.lower()

    for entity in known_entities:

        if entity.lower() in lower_text:

            found.append(
                entity
            )

    return list(
        dict.fromkeys(found)
    )


# ============================================================
# MONEY SIGNALS
# ============================================================

def detect_money_signals(
    title,
    story
):

    text = " ".join([
        title,
        story.get(
            "money_angle",
            ""
        ),
        story.get(
            "what_happened",
            ""
        ),
        story.get(
            "why_it_matters",
            ""
        )
    ])

    signals = []

    money_patterns = [
        r"\$\d+(?:\.\d+)?\s*billion",
        r"\$\d+(?:\.\d+)?\s*million",
        r"\d+(?:\.\d+)?\s*billion",
        r"\d+(?:\.\d+)?\s*million",
        r"\$\d+(?:\.\d+)?B",
        r"\$\d+(?:\.\d+)?M",
        r"\d+%"
    ]

    for pattern in money_patterns:

        matches = re.findall(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        signals.extend(
            matches
        )

    return list(
        dict.fromkeys(
            signals
        )
    )


# ============================================================
# EVENT TYPE
# ============================================================

def detect_event_type(
    title,
    story
):

    text = " ".join([
        title,
        story.get(
            "what_happened",
            ""
        ),
        story.get(
            "money_angle",
            ""
        )
    ]).lower()

    event_types = {

        "FUNDING":
            [
                "funding",
                "raised",
                "raises",
                "investment",
                "investor"
            ],

        "VALUATION":
            [
                "valuation",
                "valued",
                "billion valuation"
            ],

        "PRODUCT_LAUNCH":
            [
                "launch",
                "launched",
                "new product"
            ],

        "COMPANY_LAUNCH":
            [
                "new company",
                "startup launches",
                "founded"
            ],

        "ACQUISITION":
            [
                "acquisition",
                "acquired",
                "acquire"
            ],

        "REGULATION":
            [
                "regulation",
                "regulatory",
                "law",
                "policy",
                "fcc"
            ],

        "BUSINESS_STRATEGY":
            [
                "strategy",
                "business model",
                "revenue",
                "profit",
                "spending"
            ],

        "AI_AGENT":
            [
                "ai agent",
                "ai agents",
                "agentic"
            ],

        "ROBOTICS":
            [
                "robotics",
                "robot"
            ]
    }

    detected = []

    for event_type, terms in event_types.items():

        if any(
            term in text
            for term in terms
        ):

            detected.append(
                event_type
            )

    if not detected:

        detected.append(
            "GENERAL_AI_NEWS"
        )

    return detected


# ============================================================
# VERIFICATION QUERIES
# ============================================================

def build_queries(
    title,
    entities,
    event_types
):

    clean_title = normalize_title(
        title
    )

    queries = []

    # 1. Exact headline
    queries.append(
        '"' + clean_title + '"'
    )

    # 2. Main headline
    queries.append(
        clean_title
    )

    # 3. Entity + event
    if entities:

        entity = entities[0]

        queries.append(
            f"{entity} "
            f"{' '.join(event_types[:2])}"
        )

    # 4. Business verification
    if entities:

        queries.append(
            f"{entities[0]} "
            f"funding valuation revenue"
        )

    # 5. Primary-source search
    if entities:

        queries.append(
            f"{entities[0]} official announcement"
        )

    return list(
        dict.fromkeys(
            queries
        )
    )


# ============================================================
# SOURCE TARGETS
# ============================================================

def build_source_targets(
    entities
):

    targets = [
        "official company website",
        "Reuters",
        "Associated Press",
        "Bloomberg",
        "CNBC",
        "TechCrunch",
        "The Verge",
        "Wired",
        "Wall Street Journal",
        "Financial Times"
    ]

    if entities:

        targets.insert(
            0,
            f"{entities[0]} official newsroom"
        )

    return targets


# ============================================================
# STORY EVIDENCE REQUIREMENTS
# ============================================================

def build_evidence_requirements(
    title,
    story,
    event_types,
    money_signals
):

    requirements = []

    requirements.append(
        "Confirm the core event actually happened."
    )

    requirements.append(
        "Confirm the main company/person involved."
    )

    requirements.append(
        "Confirm the publication date or event date."
    )

    if money_signals:

        requirements.append(
            "Verify all financial numbers independently."
        )

    if "FUNDING" in event_types:

        requirements.append(
            "Verify funding amount and investors."
        )

    if "VALUATION" in event_types:

        requirements.append(
            "Verify valuation and valuation date."
        )

    if "ACQUISITION" in event_types:

        requirements.append(
            "Verify buyer, target and transaction value."
        )

    if "REGULATION" in event_types:

        requirements.append(
            "Verify the relevant government/regulatory action."
        )

    if "AI_AGENT" in event_types:

        requirements.append(
            "Verify what the AI agent actually does."
        )

    requirements.append(
        "Determine whether the headline exaggerates the evidence."
    )

    requirements.append(
        "Find at least two independent credible sources."
    )

    return requirements


# ============================================================
# VERIFICATION PRIORITY
# ============================================================

def priority_score(
    opportunity_score,
    entities,
    money_signals,
    event_types
):

    score = float(
        opportunity_score or 0
    )

    if entities:
        score += 8

    if money_signals:
        score += 7

    if (
        "FUNDING" in event_types
        or
        "VALUATION" in event_types
    ):
        score += 7

    if (
        "BUSINESS_STRATEGY"
        in event_types
    ):
        score += 4

    return round(
        min(
            100,
            score
        ),
        2
    )


# ============================================================
# STORY VERIFICATION OBJECT
# ============================================================

def build_verification_record(
    item
):

    title = item.get(
        "topic_title",
        item.get("news_title", "")
    )

    # The YouTube competition record is intentionally treated as an
    # opportunity signal, not as factual evidence.
    story = {
        "core_subject":
            clean_text(title),

        "what_happened":
            "",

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

    opportunity_score = item.get(
        "final_opportunity_score",
        item.get("final_score", 0)
    )

    entities = detect_entities(
        title,
        story
    )

    money_signals = (
        detect_money_signals(
            title,
            story
        )
    )

    event_types = detect_event_type(
        title,
        story
    )

    queries = build_queries(
        title,
        entities,
        event_types
    )

    source_targets = (
        build_source_targets(
            entities
        )
    )

    evidence_requirements = (
        build_evidence_requirements(
            title,
            story,
            event_types,
            money_signals
        )
    )

    priority = priority_score(
        opportunity_score,
        entities,
        money_signals,
        event_types
    )

    return {

        "news_title":
            title,

        "normalized_title":
            normalize_title(
                title
            ),

        "original_opportunity_score":
            opportunity_score,

        "topic_type":
            item.get("topic_type", ""),

        "youtube_signal": {
            "videos_sampled": item.get("videos_sampled", 0),
            "highest_views": item.get("highest_views", 0),
            "median_views": item.get("median_views", 0),
            "recent_video_ratio": item.get("recent_video_ratio", 0),
            "demand_score": item.get("demand_score", 0),
            "competition_score": item.get("competition_score", 0),
            "content_gap_score": item.get("content_gap_score", 0),
            "originality_opportunity": item.get("originality_opportunity", 0)
        },

        "entities":
            entities,

        "event_types":
            event_types,

        "money_signals":
            money_signals,

        "verification_priority":
            priority,

        "search_queries":
            queries,

        "preferred_source_targets":
            source_targets,

        "evidence_requirements":
            evidence_requirements,

        "verification_status":
            "PENDING_WEB_VERIFICATION",

        "source_count":
            None,

        "verified_facts":
            [],

        "contradictions":
            [],

        "source_urls":
            [],

        "final_confidence":
            None
    }


# ============================================================
# LOAD DATA
# ============================================================

print("=" * 70)
print("       SOURCE VERIFICATION ENGINE v2.0")
print("=" * 70)
print()

print(
    "Project root:"
)
print(
    BASE_DIR
)

print()

print(
    "Input:"
)
print(
    INPUT_FILE
)

print()

if not os.path.isfile(
    INPUT_FILE
):

    print(
        "ERROR: INPUT FILE NOT FOUND"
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

stories = stories[
    :MAX_STORIES
]

print(
    "Stories received:",
    len(stories)
)

print()


# ============================================================
# BUILD QUEUE
# ============================================================

verification_queue = []

for index, item in enumerate(
    stories,
    start=1
):

    record = (
        build_verification_record(
            item
        )
    )

    verification_queue.append(
        record
    )

    print(
        f"{index:02d}. "
        f"{record['verification_priority']:5.2f} "
        f"{record['event_types']} "
        f"{record['normalized_title'][:65]}"
    )


# ============================================================
# SORT BY VERIFICATION PRIORITY
# ============================================================

verification_queue.sort(
    key=lambda item:
        item[
            "verification_priority"
        ],
    reverse=True
)


for rank, item in enumerate(
    verification_queue,
    start=1
):

    item[
        "verification_rank"
    ] = rank


# ============================================================
# OUTPUT JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Source Verification Engine v2.0",

    "channel":
        CHANNEL_NICHE,

    "target_market":
        TARGET_MARKET,

    "verification_method":
        "DIRECT_WEB_VERIFICATION_REQUIRED",

    "stories":
        len(
            verification_queue
        ),

    "results":
        verification_queue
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
        "SOURCE VERIFICATION ENGINE v2.0\n"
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
        "Method: DIRECT WEB VERIFICATION REQUIRED\n\n"
    )

    for item in verification_queue:

        file.write(
            f"RANK #{item['verification_rank']}\n"
        )

        file.write(
            f"Priority: "
            f"{item['verification_priority']}\n"
        )

        file.write(
            f"Title: "
            f"{item['normalized_title']}\n"
        )

        file.write(
            f"Entities: "
            f"{', '.join(item['entities'])}\n"
        )

        file.write(
            f"Event Types: "
            f"{', '.join(item['event_types'])}\n"
        )

        file.write(
            f"Money Signals: "
            f"{', '.join(item['money_signals'])}\n"
        )

        file.write(
            "\nSEARCH QUERIES:\n"
        )

        for query in item[
            "search_queries"
        ]:

            file.write(
                f"- {query}\n"
            )

        file.write(
            "\nSOURCE TARGETS:\n"
        )

        for source in item[
            "preferred_source_targets"
        ]:

            file.write(
                f"- {source}\n"
            )

        file.write(
            "\nEVIDENCE REQUIREMENTS:\n"
        )

        for requirement in item[
            "evidence_requirements"
        ]:

            file.write(
                f"- {requirement}\n"
            )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# CONSOLE OUTPUT
# ============================================================

print()
print("=" * 70)
print("VERIFICATION QUEUE CREATED")
print("=" * 70)

print()

print(
    f"{'RANK':<7}"
    f"{'PRIORITY':<11}"
    f"EVENT"
)

print(
    "-" * 70
)

for item in verification_queue:

    event = ", ".join(
        item[
            "event_types"
        ]
    )

    if len(event) > 35:

        event = (
            event[:32]
            + "..."
        )

    print(
        f"{item['verification_rank']:<7}"
        f"{item['verification_priority']:<11.2f}"
        f"{event}"
    )


print()
print("=" * 70)
print("TOP 5 STORIES FOR WEB VERIFICATION")
print("=" * 70)

print()

for item in verification_queue[:5]:

    print(
        f"{item['verification_rank']}. "
        f"{item['normalized_title']}"
    )

    print(
        f"   Priority: "
        f"{item['verification_priority']}"
    )

    print(
        f"   Entities: "
        f"{', '.join(item['entities'])}"
    )

    print(
        f"   Event: "
        f"{', '.join(item['event_types'])}"
    )

    print(
        f"   Queries: "
        f"{len(item['search_queries'])}"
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
print("ENGINE FINISHED SUCCESSFULLY")
print("=" * 70)