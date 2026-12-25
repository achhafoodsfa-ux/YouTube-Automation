import os
import json
import re
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import quote

# ============================================================
# YOUTUBE AUTOMATION AGENT
# TOPIC SIGNAL COLLECTOR v1.0
# ============================================================

OUTPUT_DIR = "research/topic_signals"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "topic_signal_candidates.json"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}


# ============================================================
# CHANNEL CONSTITUTION
# ============================================================

CHANNEL_FILE = (
    "research/channel/channel_identity.json"
)

if not os.path.exists(CHANNEL_FILE):

    print("ERROR: Channel identity not found.")
    print()
    print(
        "Run: python agent\\channel_manager.py"
    )

    raise SystemExit


with open(
    CHANNEL_FILE,
    "r",
    encoding="utf-8"
) as file:

    channel = json.load(file)


PRIMARY_NICHE = channel[
    "channel_identity"
]["primary_niche"]

SUB_NICHES = channel[
    "channel_identity"
]["sub_niches"]

TARGET_COUNTRY = channel[
    "channel_identity"
]["target_country"]


# ============================================================
# SEARCH TOPICS
# ============================================================

def build_search_topics(sub_niches):
    templates = [
        "new {niche} release announcement",
        "{niche} what it does how it works",
        "how to use {niche} practical guide",
        "{niche} tools features update",
        "{niche} real world use cases",
        "{niche} launches products breakthroughs",
    ]
    queries = []
    seen = set()
    for niche in sub_niches:
        niche = re.sub(r'\s+', ' ', str(niche or '').strip())
        if not niche:
            continue
        for template in templates:
            q = template.format(niche=niche)
            key = q.lower()
            if key not in seen:
                seen.add(key)
                queries.append(q)
    for q in [
        "new AI tools released what they do",
        "how people use new AI agents",
        "AI software update features release",
        "practical AI automation workflow guide",
    ]:
        if q.lower() not in seen:
            seen.add(q.lower())
            queries.append(q)
    return queries[:60]

SEARCH_TOPICS = build_search_topics(SUB_NICHES)


# ============================================================
# GOOGLE NEWS RSS
# ============================================================

def google_news_search(query):

    url = (
        "https://news.google.com/rss/search?"
        "q=" + quote(query) +
        "&hl=en-US"
        "&gl=US"
        "&ceid=US:en"
    )

    try:

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=20
        )

        response.raise_for_status()

        root = ET.fromstring(
            response.content
        )

        items = []

        for item in root.findall(".//item"):

            title = item.findtext(
                "title",
                ""
            )

            link = item.findtext(
                "link",
                ""
            )

            pub_date = item.findtext(
                "pubDate",
                ""
            )

            source = item.find(
                "source"
            )

            source_name = ""

            if source is not None:
                source_name = source.text or ""

            items.append({

                "title": title.strip(),

                "link": link.strip(),

                "published": pub_date.strip(),

                "source": source_name.strip()

            })

        return items

    except Exception as error:

        print(
            "News request failed:",
            query
        )

        print(
            "Reason:",
            error
        )

        return []


# ============================================================
# CLEAN TITLE
# ============================================================

def clean_title(title):

    title = re.sub(
        r"\s+",
        " ",
        title
    )

    return title.strip()


# ============================================================
# KEYWORD EXTRACTION
# ============================================================

def extract_keywords(title):

    stop_words = {

        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "are",
        "was",
        "has",
        "have",
        "into",
        "about",
        "after",
        "new",
        "how",
        "why",
        "what",
        "you",
        "your",
        "its",
        "will",
        "can",
        "more",
        "than",
        "over",
        "their",
        "they"

    }

    words = re.findall(
        r"[A-Za-z][A-Za-z0-9\-]+",
        title.lower()
    )

    keywords = []

    for word in words:

        if len(word) < 3:
            continue

        if word in stop_words:
            continue

        if word not in keywords:

            keywords.append(
                word
            )

    return keywords


# ============================================================
# TOPIC TYPE DETECTOR
# ============================================================

def detect_topic_type(title):

    text = title.lower()

    if any(
        word in text
        for word in [
            "launch",
            "released",
            "release",
            "announces",
            "announced",
            "new model",
            "update"
        ]
    ):
        return "NEWS / LAUNCH"

    if any(
        word in text
        for word in [
            "company",
            "startup",
            "business",
            "revenue",
            "funding",
            "investment"
        ]
    ):
        return "AI BUSINESS"

    if any(
        word in text
        for word in [
            "agent",
            "agents",
            "automation"
        ]
    ):
        return "AI AGENTS / AUTOMATION"

    if any(
        word in text
        for word in [
            "robot",
            "robotics",
            "humanoid"
        ]
    ):
        return "ROBOTICS"

    if any(
        word in text
        for word in [
            "model",
            "llm",
            "generative"
        ]
    ):
        return "GENERATIVE AI"

    if any(
        word in text
        for word in [
            "tool",
            "software",
            "app"
        ]
    ):
        return "AI TOOLS"

    return "AI TECHNOLOGY"


# ============================================================
# INITIAL SIGNAL SCORE
# ============================================================

def calculate_signal_score(
    title,
    frequency
):

    text = title.lower()

    score = 0

    # Repeated appearance
    score += min(
        frequency * 8,
        30
    )

    # Business signals
    business_words = [
        "business",
        "revenue",
        "money",
        "funding",
        "startup",
        "company",
        "investment"
    ]

    for word in business_words:

        if word in text:
            score += 6

    # Growth / change signals
    growth_words = [
        "new",
        "launch",
        "breakthrough",
        "revolution",
        "future",
        "next",
        "major",
        "first"
    ]

    for word in growth_words:

        if word in text:
            score += 4

    # Curiosity signals
    curiosity_words = [
        "why",
        "how",
        "secret",
        "surprising",
        "shocking",
        "changes",
        "could"
    ]

    for word in curiosity_words:

        if word in text:
            score += 3

    return min(
        score,
        100
    )


# ============================================================
# MAIN
# ============================================================

print("=" * 70)
print("             TOPIC SIGNAL COLLECTOR v1.0")
print("=" * 70)

print()

print(
    "Channel:",
    PRIMARY_NICHE
)

print(
    "Target Market:",
    TARGET_COUNTRY
)

print()

print(
    "Collecting current AI market signals..."
)

print(
    "Source: Google News RSS"
)

print()


# ============================================================
# COLLECT
# ============================================================

all_news = []

for index, query in enumerate(
    SEARCH_TOPICS,
    start=1
):

    print(
        f"[{index}/{len(SEARCH_TOPICS)}] "
        f"Searching: {query}"
    )

    news_items = google_news_search(
        query
    )

    print(
        f"    Results: {len(news_items)}"
    )

    for item in news_items:

        item["search_query"] = query

        all_news.append(
            item
        )


# ============================================================
# DEDUPLICATE
# ============================================================

unique_news = {}

for item in all_news:

    title = clean_title(
        item["title"]
    )

    key = title.lower()

    if key and key not in unique_news:

        unique_news[key] = item


news_items = list(
    unique_news.values()
)


# ============================================================
# FREQUENCY ANALYSIS
# ============================================================

keyword_frequency = {}

for item in news_items:

    keywords = extract_keywords(
        item["title"]
    )

    for keyword in keywords:

        keyword_frequency[keyword] = (
            keyword_frequency.get(
                keyword,
                0
            ) + 1
        )


# ============================================================
# BUILD CANDIDATES
# ============================================================

candidates = []

for item in news_items:

    title = item["title"]

    keywords = extract_keywords(
        title
    )

    frequency = 0

    for keyword in keywords:

        frequency += keyword_frequency.get(
            keyword,
            0
        )

    score = calculate_signal_score(
        title,
        frequency
    )

    candidate = {

        "topic_title": title,

        "topic_type": detect_topic_type(
            title
        ),

        "source": item["source"],

        "published": item["published"],

        "source_url": item["link"],

        "search_query": item[
            "search_query"
        ],

        "signal_score": score,

        "keyword_count": len(
            keywords
        ),

        "keywords": keywords[:12]

    }

    candidates.append(
        candidate
    )


# ============================================================
# SORT
# ============================================================

candidates.sort(
    key=lambda x: x[
        "signal_score"
    ],
    reverse=True
)


# ============================================================
# TOP 100
# ============================================================

candidates = candidates[:100]


# ============================================================
# SAVE
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "channel": {

        "primary_niche":
            PRIMARY_NICHE,

        "sub_niches":
            SUB_NICHES,

        "target_country":
            TARGET_COUNTRY

    },

    "source": [
        "Google News RSS"
    ],

    "searches_performed":
        len(SEARCH_TOPICS),

    "raw_results":
        len(all_news),

    "unique_results":
        len(news_items),

    "candidate_topics":
        len(candidates),

    "topics":
        candidates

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
# DISPLAY
# ============================================================

print()
print("=" * 70)
print("                 TOP CURRENT SIGNALS")
print("=" * 70)

for index, topic in enumerate(
    candidates[:15],
    start=1
):

    print()

    print(
        f"{index:02d}. "
        f"{topic['topic_title']}"
    )

    print(
        f"    Type: "
        f"{topic['topic_type']}"
    )

    print(
        f"    Signal Score: "
        f"{topic['signal_score']}/100"
    )

    print(
        f"    Source: "
        f"{topic['source']}"
    )


# ============================================================
# FINAL
# ============================================================

print()
print("=" * 70)
print("TOPIC SIGNAL COLLECTION COMPLETE")
print("=" * 70)

print()

print(
    "Raw news results:",
    len(all_news)
)

print(
    "Unique news results:",
    len(news_items)
)

print(
    "Candidate topics:",
    len(candidates)
)

print()

print("Saved at:")
print(OUTPUT_FILE)

print()
print(
    "No Ollama request was used."
)

print("=" * 70)