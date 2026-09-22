import json
import os
from datetime import datetime


INPUT_FILE = "research/source_verification_v2/source_verification_queue.json"

OUTPUT_DIR = "research/verified_story_research"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "verified_story_research_queue.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "verified_story_research_report.txt"
)


# ============================================================
# HELPERS
# ============================================================

def clean_text(value):
    if value is None:
        return ""

    return str(value).strip()


def unique_list(items):
    result = []

    for item in items:

        item = clean_text(item)

        if item and item not in result:
            result.append(item)

    return result


def build_primary_source_requirements(item):

    event_types = item.get("event_types", [])

    requirements = []

    requirements.append(
        "Official company newsroom, website or investor-relations page"
    )

    if "FUNDING" in event_types:
        requirements.append(
            "Official funding announcement or investor announcement"
        )

    if "VALUATION" in event_types:
        requirements.append(
            "Official company/investor information confirming valuation context"
        )

    if "BUSINESS_STRATEGY" in event_types:
        requirements.append(
            "Company financial results, investor presentation or SEC filing where applicable"
        )

    if "PRODUCT_LAUNCH" in event_types:
        requirements.append(
            "Official product announcement or documentation"
        )

    if "REGULATION" in event_types:
        requirements.append(
            "Relevant government, regulator or court record"
        )

    return unique_list(requirements)


def build_independent_sources(item):

    preferred = item.get(
        "preferred_source_targets",
        []
    )

    independent = []

    preferred_independent = [
        "Reuters",
        "Associated Press",
        "Bloomberg",
        "CNBC",
        "TechCrunch",
        "The Verge",
        "Wired",
        "Wall Street Journal",
        "Financial Times",
    ]

    for source in preferred_independent:

        if source in preferred:
            independent.append(source)

    # If fewer than two were available, use credible defaults.
    defaults = [
        "Reuters",
        "Associated Press",
        "Financial Times",
        "Bloomberg",
        "CNBC",
    ]

    for source in defaults:

        if source not in independent:
            independent.append(source)

    return independent[:5]


def build_search_plan(item):

    title = clean_text(
        item.get("normalized_title")
        or item.get("news_title")
    )

    entities = item.get(
        "entities",
        []
    )

    event_types = item.get(
        "event_types",
        []
    )

    existing_queries = item.get(
        "search_queries",
        []
    )

    queries = []

    # Keep existing high-quality queries first.
    for query in existing_queries:
        queries.append(query)

    # Exact title verification.
    queries.append(
        f'"{title}" Reuters'
    )

    queries.append(
        f'"{title}" Financial Times'
    )

    queries.append(
        f'"{title}" Bloomberg'
    )

    # Entity-specific searches.
    for entity in entities[:3]:

        queries.append(
            f'"{entity}" "{title}"'
        )

    # Event-specific searches.
    if "FUNDING" in event_types:

        queries.append(
            f'"{title}" funding raised investors'
        )

    if "VALUATION" in event_types:

        queries.append(
            f'"{title}" valuation'
        )

    if "BUSINESS_STRATEGY" in event_types:

        queries.append(
            f'"{title}" revenue spending financial results'
        )

    if "PRODUCT_LAUNCH" in event_types:

        queries.append(
            f'"{title}" official launch announcement'
        )

    if "REGULATION" in event_types:

        queries.append(
            f'"{title}" regulation legal official'
        )

    return unique_list(queries)[:12]


def build_verification_checks(item):

    event_types = item.get(
        "event_types",
        []
    )

    checks = [

        "Verify that the central event actually happened.",

        "Verify the main companies, organizations or people involved.",

        "Verify the event date separately from the article publication date.",

        "Verify the original claim against a primary source where possible.",

        "Verify the central claim using at least two independent credible sources.",

        "Check whether different sources are simply repeating the same original report.",

        "Check whether the headline exaggerates or simplifies the underlying evidence.",

        "Check for conflicting numbers, dates or descriptions.",

    ]

    if "FUNDING" in event_types:

        checks.extend([
            "Verify the exact funding amount.",
            "Verify whether the amount is equity, debt, grant or another financing type.",
            "Verify named investors.",
            "Verify whether the figure is new funding or cumulative funding.",
        ])

    if "VALUATION" in event_types:

        checks.extend([
            "Verify the valuation figure.",
            "Verify the date of the valuation.",
            "Determine whether it is post-money, pre-money, estimated valuation or market capitalization.",
        ])

    if "BUSINESS_STRATEGY" in event_types:

        checks.extend([
            "Verify revenue, spending, profit or loss figures.",
            "Determine whether financial figures are actual results, forecasts or estimates.",
        ])

    if "PRODUCT_LAUNCH" in event_types:

        checks.extend([
            "Verify official launch date.",
            "Verify whether the product is publicly available or only announced.",
        ])

    if "REGULATION" in event_types:

        checks.extend([
            "Determine whether the legal matter is an allegation, investigation, lawsuit, ruling or final decision.",
            "Verify legal claims against an official record where possible.",
        ])

    return unique_list(checks)


def build_dossier(item, rank):

    title = clean_text(
        item.get("normalized_title")
        or item.get("news_title")
    )

    news_title = clean_text(
        item.get("news_title")
    )

    event_types = item.get(
        "event_types",
        []
    )

    entities = item.get(
        "entities",
        []
    )

    money_signals = item.get(
        "money_signals",
        []
    )

    priority = item.get(
        "verification_priority",
        item.get("original_opportunity_score", 0)
    )

    original_score = item.get(
        "original_opportunity_score",
        0
    )

    preferred_sources = item.get(
        "preferred_source_targets",
        []
    )

    dossier = {

        "research_id": f"VR-{rank:03d}",

        "verification_rank": rank,

        "created_at": datetime.now().isoformat(),

        "story": {

            "news_title": news_title,

            "normalized_title": title,

            "original_opportunity_score": original_score,

            "verification_priority": priority
        },

        "entities": entities,

        "event_types": event_types,

        "financial_signals": money_signals,

        "research_objective": (
            "Determine whether the central story is factually supported "
            "by reliable primary and independent sources."
        ),

        "source_plan": {

            "primary_source_targets":
                build_primary_source_requirements(item),

            "independent_source_targets":
                build_independent_sources(item),

            "original_preferred_source_targets":
                preferred_sources,

            "minimum_independent_sources": 2
        },

        "search_plan": {

            "queries":
                build_search_plan(item)
        },

        "verification_checks":
            build_verification_checks(item),

        "evidence": {

            "central_claim": "",

            "verified_facts": [],

            "financial_facts": [],

            "date_facts": [],

            "source_records": [],

            "contradictions": []
        },

        "verification": {

            "primary_source_found": False,

            "independent_source_1_found": False,

            "independent_source_2_found": False,

            "central_claim_verified": False,

            "financial_claims_verified": False,

            "dates_verified": False,

            "contradictions_checked": False,

            "final_confidence": None,

            "final_status": "PENDING_WEB_VERIFICATION"
        }
    }

    return dossier


# ============================================================
# START
# ============================================================

print("=" * 67)
print("        VERIFIED STORY RESEARCH ENGINE")
print("=" * 67)

print(
    "\nLoading verification queue..."
)


# ============================================================
# CHECK INPUT
# ============================================================

if not os.path.exists(INPUT_FILE):

    print("\nERROR:")
    print("Input file not found:")

    print(INPUT_FILE)

    raise SystemExit(1)


# ============================================================
# LOAD JSON
# ============================================================

try:

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

except Exception as error:

    print("\nERROR READING JSON:")
    print(error)

    raise SystemExit(1)


# ============================================================
# READ ACTUAL STORY LIST
# ============================================================

results = data.get(
    "results"
)


if not isinstance(results, list):

    print("\nERROR:")
    print("'results' is not a list.")

    print(
        "Detected type:",
        type(results).__name__
    )

    raise SystemExit(1)


print(
    f"Stories loaded: {len(results)}"
)


# ============================================================
# OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# CREATE DOSSIERS
# ============================================================

research_queue = []


for index, item in enumerate(
    results,
    start=1
):

    dossier = build_dossier(
        item,
        index
    )

    research_queue.append(
        dossier
    )

    title = dossier["story"]["normalized_title"]

    priority = dossier["story"]["verification_priority"]

    event_types = dossier["event_types"]

    print(
        f"[{index:02d}] "
        f"Priority {priority:05.2f} | "
        f"{', '.join(event_types) or 'GENERAL'} | "
        f"{title[:65]}"
    )


# ============================================================
# SORT BY VERIFICATION PRIORITY
# ============================================================

research_queue.sort(
    key=lambda x: float(
        x["story"]["verification_priority"]
    ),
    reverse=True
)


# Reassign rank after sorting.
for index, dossier in enumerate(
    research_queue,
    start=1
):

    dossier["verification_rank"] = index

    dossier["research_id"] = (
        f"VR-{index:03d}"
    )


# ============================================================
# FINAL JSON
# ============================================================

output_data = {

    "generated_at":
        datetime.now().isoformat(),

    "engine":
        "Verified Story Research Engine",

    "version":
        "2.0",

    "source_file":
        INPUT_FILE,

    "channel":
        data.get("channel"),

    "target_market":
        data.get("target_market"),

    "verification_method":
        data.get("verification_method"),

    "total_stories":
        len(research_queue),

    "research_queue":
        research_queue
}


# ============================================================
# SAVE JSON
# ============================================================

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
# CREATE HUMAN-READABLE REPORT
# ============================================================

report = []

report.append(
    "=" * 67
)

report.append(
    "        VERIFIED STORY RESEARCH REPORT"
)

report.append(
    "=" * 67
)

report.append("")

report.append(
    f"Generated: {datetime.now().isoformat()}"
)

report.append(
    f"Total stories: {len(research_queue)}"
)

report.append("")

report.append(
    "IMPORTANT:"
)

report.append(
    "This engine prepares structured research dossiers."
)

report.append(
    "It does NOT claim that the stories are factually verified."
)

report.append("")


for dossier in research_queue:

    story = dossier["story"]

    report.append(
        "=" * 67
    )

    report.append(
        f"{dossier['research_id']} | "
        f"Rank {dossier['verification_rank']} | "
        f"Priority {story['verification_priority']}"
    )

    report.append(
        f"Title: {story['normalized_title']}"
    )

    report.append(
        f"Opportunity score: "
        f"{story['original_opportunity_score']}"
    )

    report.append(
        f"Entities: "
        f"{', '.join(dossier['entities']) or 'None'}"
    )

    report.append(
        f"Event types: "
        f"{', '.join(dossier['event_types']) or 'General'}"
    )

    report.append(
        f"Financial signals: "
        f"{', '.join(dossier['financial_signals']) or 'None'}"
    )

    report.append("")

    report.append(
        "PRIMARY SOURCE TARGETS:"
    )

    for source in dossier[
        "source_plan"
    ][
        "primary_source_targets"
    ]:

        report.append(
            f"  - {source}"
        )

    report.append("")

    report.append(
        "INDEPENDENT SOURCE TARGETS:"
    )

    for source in dossier[
        "source_plan"
    ][
        "independent_source_targets"
    ]:

        report.append(
            f"  - {source}"
        )

    report.append("")

    report.append(
        "SEARCH QUERIES:"
    )

    for query in dossier[
        "search_plan"
    ][
        "queries"
    ][:8]:

        report.append(
            f"  - {query}"
        )

    report.append("")

    report.append(
        "VERIFICATION CHECKS:"
    )

    for check in dossier[
        "verification_checks"
    ]:

        report.append(
            f"  - {check}"
        )

    report.append("")

    report.append(
        "STATUS: PENDING_WEB_VERIFICATION"
    )

    report.append("")


# ============================================================
# SAVE REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "\n".join(report)
    )


# ============================================================
# FINAL
# ============================================================

print("")
print("=" * 67)
print("       VERIFIED RESEARCH QUEUE CREATED")
print("=" * 67)

print(
    f"\nTotal stories prepared: {len(research_queue)}"
)

print(
    "\nJSON file:"
)

print(
    OUTPUT_FILE
)

print(
    "\nReport file:"
)

print(
    REPORT_FILE
)

print("")
print("=" * 67)

print(
    "STATUS: RESEARCH DOSSIERS READY"
)

print(
    "No story has been marked as factually verified."
)

print("=" * 67)