import os
import json
import re
import time
import html
from datetime import datetime, timezone
from urllib.parse import urlparse, quote_plus

import requests
from bs4 import BeautifulSoup


# ============================================================
# SOURCE VERIFICATION ENGINE v1.0
# ============================================================
# Purpose:
# Verify whether news stories are backed by real web sources.
#
# IMPORTANT:
# - Uses internet
# - Does NOT download videos
# - Does NOT use Ollama
# - Does NOT assume headlines are facts
# - Collects source evidence for later topic selection
#
# Input:
# research/opportunity_ranking/opportunity_ranking_results.json
#
# Output:
# research/source_verification/source_verification_results.json
# research/source_verification/source_verification_report.txt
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
    "source_verification"
)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "source_verification_results.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "source_verification_report.txt"
)

CHANNEL_NICHE = "AI & Future Technology"
TARGET_MARKET = "United States"

MAX_STORIES = 15
MAX_SEARCH_RESULTS = 8

REQUEST_TIMEOUT = 15

USER_AGENT = (
    "Mozilla/5.0 "
    "(Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 "
    "(KHTML, like Gecko) "
    "Chrome/140.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "en-US,en;q=0.9"
}

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# HELPERS
# ============================================================

def clean_text(text):
    text = html.unescape(
        str(text or "")
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def normalize_title(title):
    title = clean_text(title)

    title = re.sub(
        r"\s*[-|]\s*(Yahoo Finance|LinkedIn|Tech Funding News|"
        r"SiliconANGLE|Gadget Review|McKinsey.*)$",
        "",
        title,
        flags=re.IGNORECASE
    )

    return title.strip()


def words(text):
    return re.findall(
        r"\b[a-zA-Z0-9]+\b",
        str(text or "").lower()
    )


def title_keywords(title):
    stop_words = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "to",
        "of",
        "in",
        "on",
        "for",
        "with",
        "why",
        "how",
        "what",
        "is",
        "are",
        "was",
        "were",
        "that",
        "this",
        "new",
        "company",
        "according",
        "just",
        "their",
        "than",
        "most"
    }

    result = []

    for word in words(title):

        if (
            len(word) >= 4
            and word not in stop_words
        ):
            result.append(word)

    return list(
        dict.fromkeys(result)
    )


def domain_from_url(url):
    try:
        domain = urlparse(
            url
        ).netloc.lower()

        domain = domain.replace(
            "www.",
            ""
        )

        return domain

    except Exception:
        return ""


def source_type(domain):

    if not domain:
        return "UNKNOWN"

    primary_domains = [
        "openai.com",
        "nvidia.com",
        "google.com",
        "microsoft.com",
        "about.fb.com",
        "meta.com",
        "amazon.com",
        "anthropic.com"
    ]

    major_news = [
        "reuters.com",
        "apnews.com",
        "bloomberg.com",
        "wsj.com",
        "nytimes.com",
        "cnbc.com",
        "bbc.com",
        "theverge.com",
        "techcrunch.com",
        "wired.com",
        "forbes.com",
        "fortune.com",
        "axios.com",
        "arstechnica.com"
    ]

    finance = [
        "yahoo.com",
        "marketwatch.com",
        "fool.com",
        "businessinsider.com"
    ]

    if any(
        domain == x or
        domain.endswith("." + x)
        for x in primary_domains
    ):
        return "PRIMARY"

    if any(
        domain == x or
        domain.endswith("." + x)
        for x in major_news
    ):
        return "MAJOR_NEWS"

    if any(
        domain == x or
        domain.endswith("." + x)
        for x in finance
    ):
        return "FINANCE_MEDIA"

    return "OTHER"


def credibility_score(domain):

    kind = source_type(
        domain
    )

    if kind == "PRIMARY":
        return 100

    if kind == "MAJOR_NEWS":
        return 90

    if kind == "FINANCE_MEDIA":
        return 78

    if domain.endswith(
        ".gov"
    ):
        return 95

    if domain.endswith(
        ".edu"
    ):
        return 88

    return 60


# ============================================================
# GOOGLE NEWS RSS SEARCH
# ============================================================

def google_news_search(query):

    url = (
        "https://news.google.com/rss/search?"
        "q="
        + quote_plus(query)
        + "&hl=en-US"
        "&gl=US"
        "&ceid=US:en"
    )

    try:

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.content,
            "xml"
        )

        items = soup.find_all(
            "item"
        )

        results = []

        for item in items[
            :MAX_SEARCH_RESULTS
        ]:

            title_node = item.find(
                "title"
            )

            link_node = item.find(
                "link"
            )

            pub_node = item.find(
                "pubDate"
            )

            source_node = item.find(
                "source"
            )

            description_node = item.find(
                "description"
            )

            title = (
                title_node.get_text(
                    strip=True
                )
                if title_node
                else ""
            )

            link = (
                link_node.get_text(
                    strip=True
                )
                if link_node
                else ""
            )

            published = (
                pub_node.get_text(
                    strip=True
                )
                if pub_node
                else ""
            )

            source = (
                source_node.get_text(
                    strip=True
                )
                if source_node
                else ""
            )

            description = (
                description_node.get_text(
                    strip=True
                )
                if description_node
                else ""
            )

            results.append({
                "title": clean_text(
                    title
                ),
                "url": link,
                "published": clean_text(
                    published
                ),
                "source": clean_text(
                    source
                ),
                "description": clean_text(
                    BeautifulSoup(
                        description,
                        "html.parser"
                    ).get_text(" ")
                )
            })

        return results

    except Exception as e:

        return [{
            "error": str(e)
        }]


# ============================================================
# SEARCH QUERY GENERATION
# ============================================================

def build_queries(title):

    clean_title = normalize_title(
        title
    )

    keywords = title_keywords(
        clean_title
    )

    queries = []

    # Exact headline
    queries.append(
        '"' + clean_title + '"'
    )

    # First major keywords
    if keywords:

        queries.append(
            " ".join(
                keywords[:6]
            )
        )

    # Company/entity oriented
    if len(keywords) >= 2:

        queries.append(
            " ".join(
                keywords[:4]
            )
            + " official"
        )

    # Business angle
    if len(keywords) >= 2:

        queries.append(
            " ".join(
                keywords[:5]
            )
            + " funding valuation business"
        )

    return list(
        dict.fromkeys(
            queries
        )
    )


# ============================================================
# TITLE SIMILARITY
# ============================================================

def similarity_score(
    original_title,
    source_title
):

    a = set(
        title_keywords(
            original_title
        )
    )

    b = set(
        title_keywords(
            source_title
        )
    )

    if not a or not b:
        return 0

    intersection = (
        a.intersection(b)
    )

    union = (
        a.union(b)
    )

    return round(
        len(intersection)
        / len(union)
        * 100,
        2
    )


# ============================================================
# STORY SIGNALS
# ============================================================

def story_signal_score(
    title,
    description
):

    text = (
        str(title)
        + " "
        + str(description)
    ).lower()

    strong_terms = [
        "funding",
        "investment",
        "valuation",
        "valued",
        "revenue",
        "profit",
        "launch",
        "launched",
        "acquisition",
        "acquire",
        "raises",
        "raised",
        "billion",
        "million",
        "ai agent",
        "artificial intelligence",
        "robotics",
        "automation",
        "data center",
        "strategy",
        "competition",
        "regulation",
        "liability"
    ]

    matches = sum(
        1
        for term in strong_terms
        if term in text
    )

    return round(
        min(
            100,
            30 + matches * 5
        ),
        2
    )


# ============================================================
# SOURCE COLLECTION
# ============================================================

def collect_sources(title):

    queries = build_queries(
        title
    )

    all_results = []

    for query in queries:

        results = google_news_search(
            query
        )

        for result in results:

            if result.get(
                "error"
            ):
                continue

            result[
                "search_query"
            ] = query

            all_results.append(
                result
            )

        time.sleep(
            0.5
        )

    # Deduplicate by URL
    unique = {}

    for result in all_results:

        url = result.get(
            "url",
            ""
        ).strip()

        if not url:
            continue

        if url not in unique:

            unique[
                url
            ] = result

    sources = list(
        unique.values()
    )

    # Score sources
    for source in sources:

        domain = domain_from_url(
            source.get(
                "url",
                ""
            )
        )

        source[
            "domain"
        ] = domain

        source[
            "source_type"
        ] = source_type(
            domain
        )

        source[
            "credibility_score"
        ] = credibility_score(
            domain
        )

        source[
            "title_similarity"
        ] = similarity_score(
            title,
            source.get(
                "title",
                ""
            )
        )

        source[
            "story_signal"
        ] = story_signal_score(
            source.get(
                "title",
                ""
            ),
            source.get(
                "description",
                ""
            )
        )

        source[
            "evidence_score"
        ] = round(
            (
                source[
                    "credibility_score"
                ]
                * 0.40
                +
                source[
                    "title_similarity"
                ]
                * 0.35
                +
                source[
                    "story_signal"
                ]
                * 0.25
            ),
            2
        )

    sources.sort(
        key=lambda x:
            x[
                "evidence_score"
            ],
        reverse=True
    )

    return sources


# ============================================================
# VERIFICATION SCORE
# ============================================================

def verification_score(
    sources
):

    if not sources:
        return 0

    primary_count = sum(
        1
        for s in sources
        if s[
            "source_type"
        ] == "PRIMARY"
    )

    major_count = sum(
        1
        for s in sources
        if s[
            "source_type"
        ] == "MAJOR_NEWS"
    )

    strong_sources = sum(
        1
        for s in sources
        if s[
            "evidence_score"
        ] >= 65
    )

    best_score = max(
        s[
            "evidence_score"
        ]
        for s in sources
    )

    independent_domains = len(
        set(
            s[
                "domain"
            ]
            for s in sources
            if s.get(
                "domain"
            )
        )
    )

    score = 0

    score += min(
        primary_count * 20,
        35
    )

    score += min(
        major_count * 12,
        30
    )

    score += min(
        strong_sources * 5,
        20
    )

    score += min(
        independent_domains * 3,
        15
    )

    score = (
        score * 0.65
        +
        best_score * 0.35
    )

    return round(
        min(
            100,
            score
        ),
        2
    )


# ============================================================
# CROSS-SOURCE AGREEMENT
# ============================================================

def agreement_score(
    original_title,
    sources
):

    if not sources:
        return 0

    strong = [
        s
        for s in sources
        if s[
            "title_similarity"
        ] >= 35
    ]

    domains = set(
        s[
            "domain"
        ]
        for s in strong
        if s.get(
            "domain"
        )
    )

    score = (
        len(domains)
        * 15
    )

    if len(strong) >= 5:
        score += 20

    if len(strong) >= 3:
        score += 15

    return round(
        min(
            100,
            score
        ),
        2
    )


# ============================================================
# FINAL SOURCE CONFIDENCE
# ============================================================

def final_confidence(
    verification,
    agreement,
    source_count
):

    score = (
        verification * 0.60
        +
        agreement * 0.30
        +
        min(
            source_count * 2,
            10
        )
    )

    return round(
        min(
            100,
            score
        ),
        2
    )


# ============================================================
# DECISION
# ============================================================

def decision(
    confidence,
    source_count
):

    if (
        confidence >= 75
        and source_count >= 3
    ):
        return (
            "VERIFIED",
            "Strong multi-source evidence."
        )

    if (
        confidence >= 60
        and source_count >= 2
    ):
        return (
            "SUPPORTED",
            "Good supporting evidence; deeper verification recommended."
        )

    if confidence >= 45:
        return (
            "UNCONFIRMED",
            "Some evidence found but confidence is limited."
        )

    return (
        "WEAK",
        "Insufficient source evidence."
    )


# ============================================================
# START
# ============================================================

print("=" * 70)
print("       SOURCE VERIFICATION ENGINE v1.0")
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

print(
    "Internet source verification enabled."
)

print()


if not os.path.isfile(
    INPUT_FILE
):

    print(
        "ERROR: INPUT FILE NOT FOUND"
    )

    print()
    print(
        INPUT_FILE
    )

    raise SystemExit(1)


# ============================================================
# LOAD INPUT
# ============================================================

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
    "Stories to verify:",
    len(stories)
)

print()


# ============================================================
# VERIFY
# ============================================================

verified_results = []


for index, item in enumerate(
    stories,
    start=1
):

    title = item.get(
        "news_title",
        ""
    )

    print(
        f"[{index}/{len(stories)}] "
        f"{title[:75]}"
    )

    try:

        sources = collect_sources(
            title
        )

        verification = (
            verification_score(
                sources
            )
        )

        agreement = (
            agreement_score(
                title,
                sources
            )
        )

        confidence = (
            final_confidence(
                verification,
                agreement,
                len(sources)
            )
        )

        status, reason = decision(
            confidence,
            len(sources)
        )

        top_sources = []

        for source in sources[:5]:

            top_sources.append({
                "title":
                    source.get(
                        "title",
                        ""
                    ),

                "url":
                    source.get(
                        "url",
                        ""
                    ),

                "domain":
                    source.get(
                        "domain",
                        ""
                    ),

                "source":
                    source.get(
                        "source",
                        ""
                    ),

                "published":
                    source.get(
                        "published",
                        ""
                    ),

                "source_type":
                    source.get(
                        "source_type",
                        ""
                    ),

                "credibility_score":
                    source.get(
                        "credibility_score",
                        0
                    ),

                "title_similarity":
                    source.get(
                        "title_similarity",
                        0
                    ),

                "story_signal":
                    source.get(
                        "story_signal",
                        0
                    ),

                "evidence_score":
                    source.get(
                        "evidence_score",
                        0
                    )
            })

        result = {

            "news_title":
                title,

            "normalized_title":
                normalize_title(
                    title
                ),

            "source_count":
                len(sources),

            "verification_score":
                verification,

            "cross_source_agreement":
                agreement,

            "source_confidence":
                confidence,

            "decision":
                status,

            "decision_reason":
                reason,

            "sources":
                top_sources
        }

        verified_results.append(
            result
        )

        print(
            f"    Sources: {len(sources)}"
        )

        print(
            f"    Confidence: "
            f"{confidence}/100"
        )

        print(
            f"    Decision: "
            f"{status}"
        )

    except Exception as e:

        print(
            "    ERROR:",
            str(e)
        )

        verified_results.append({

            "news_title":
                title,

            "normalized_title":
                normalize_title(
                    title
                ),

            "source_count":
                0,

            "verification_score":
                0,

            "cross_source_agreement":
                0,

            "source_confidence":
                0,

            "decision":
                "ERROR",

            "decision_reason":
                str(e),

            "sources":
                []
        })

    print()


# ============================================================
# SORT
# ============================================================

verified_results.sort(
    key=lambda x:
        x[
            "source_confidence"
        ],
    reverse=True
)


for rank, item in enumerate(
    verified_results,
    start=1
):

    item[
        "verification_rank"
    ] = rank


# ============================================================
# JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "Source Verification Engine v1.0",

    "channel":
        CHANNEL_NICHE,

    "target_market":
        TARGET_MARKET,

    "stories_verified":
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
        "SOURCE VERIFICATION ENGINE v1.0\n"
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
        f"Stories Verified: "
        f"{len(verified_results)}\n\n"
    )

    for item in verified_results:

        file.write(
            f"RANK #{item['verification_rank']}\n"
        )

        file.write(
            f"Title: "
            f"{item['news_title']}\n"
        )

        file.write(
            f"Confidence: "
            f"{item['source_confidence']}/100\n"
        )

        file.write(
            f"Decision: "
            f"{item['decision']}\n"
        )

        file.write(
            f"Source Count: "
            f"{item['source_count']}\n"
        )

        file.write(
            f"Verification Score: "
            f"{item['verification_score']}\n"
        )

        file.write(
            f"Cross Source Agreement: "
            f"{item['cross_source_agreement']}\n"
        )

        file.write(
            f"Reason: "
            f"{item['decision_reason']}\n\n"
        )

        file.write(
            "TOP SOURCES:\n"
        )

        for source in item[
            "sources"
        ]:

            file.write(
                f"- {source['title']}\n"
            )

            file.write(
                f"  Domain: "
                f"{source['domain']}\n"
            )

            file.write(
                f"  Type: "
                f"{source['source_type']}\n"
            )

            file.write(
                f"  Evidence Score: "
                f"{source['evidence_score']}\n"
            )

            file.write(
                f"  URL: "
                f"{source['url']}\n"
            )

        file.write(
            "\n"
            + "-" * 70
            + "\n\n"
        )


# ============================================================
# FINAL CONSOLE OUTPUT
# ============================================================

print("=" * 70)
print("SOURCE VERIFICATION COMPLETE")
print("=" * 70)

print()

print(
    f"{'RANK':<7}"
    f"{'CONF.':<9}"
    f"{'STATUS':<13}"
    f"TITLE"
)

print(
    "-" * 70
)

for item in verified_results:

    title = item[
        "news_title"
    ]

    if len(title) > 52:

        title = (
            title[:49]
            + "..."
        )

    print(
        f"{item['verification_rank']:<7}"
        f"{item['source_confidence']:<9.2f}"
        f"{item['decision']:<13}"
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
print("TOP VERIFIED STORIES")
print("=" * 70)

print()

for item in verified_results[:5]:

    print(
        f"{item['verification_rank']}. "
        f"{item['news_title']}"
    )

    print(
        f"   Confidence: "
        f"{item['source_confidence']}/100"
    )

    print(
        f"   Status: "
        f"{item['decision']}"
    )

    print(
        f"   Sources: "
        f"{item['source_count']}"
    )

    print()


print("=" * 70)
print("ENGINE FINISHED SUCCESSFULLY")
print("=" * 70)