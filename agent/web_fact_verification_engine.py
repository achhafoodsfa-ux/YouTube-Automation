import json
import os
from datetime import datetime


# ============================================================
# WEB FACT VERIFICATION ENGINE
# ============================================================
#
# Purpose:
# Convert research_queue dossiers into a structured
# fact-verification workspace.
#
# IMPORTANT:
# This engine does NOT invent verification.
# It creates a verification record for every story.
#
# Human/web research evidence can later be inserted into
# the evidence section.
#
# ============================================================


INPUT_FILE = (
    "research/verified_story_research/"
    "verified_story_research_queue.json"
)

OUTPUT_DIR = "research/web_fact_verification"

OUTPUT_JSON = os.path.join(
    OUTPUT_DIR,
    "web_fact_verification_database.json"
)

OUTPUT_REPORT = os.path.join(
    OUTPUT_DIR,
    "web_fact_verification_report.txt"
)


# ------------------------------------------------------------
# CHANNEL
# ------------------------------------------------------------

CHANNEL = {
    "name": "AI & Future Technology",
    "target_market": "United States",
    "language": "English",
    "style": "Faceless Documentary / Explainer",
    "format": "Long-form YouTube"
}


# ------------------------------------------------------------
# SOURCE QUALITY
# ------------------------------------------------------------

PRIMARY_SOURCE_TYPES = [
    "official company website",
    "official newsroom",
    "investor relations",
    "official filing",
    "government source",
    "official regulatory document"
]

INDEPENDENT_SOURCE_TYPES = [
    "Reuters",
    "Associated Press",
    "Bloomberg",
    "CNBC",
    "Financial Times",
    "Wall Street Journal",
    "TechCrunch",
    "The Verge",
    "Wired"
]


# ------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------

def clean(value):

    if value is None:
        return ""

    return str(value).strip()


def as_list(value):

    if isinstance(value, list):
        return value

    return []


def source_type(url, title=""):

    text = (
        clean(url) + " " + clean(title)
    ).lower()

    primary_domains = [
        ".gov",
        "nasa.gov",
        "sec.gov",
        "openai.com",
        "about.fb.com",
        "investor.nvidia.com",
        "microsoft.com",
        "google.com",
        "amazon.com"
    ]

    for domain in primary_domains:

        if domain in text:
            return "PRIMARY"

    independent_names = [
        "reuters",
        "associated press",
        "bloomberg",
        "cnbc",
        "financial times",
        "wall street journal",
        "techcrunch",
        "the verge",
        "wired"
    ]

    for name in independent_names:

        if name in text:
            return "INDEPENDENT"

    return "OTHER"


def create_search_plan(story):

    title = clean(
        story.get("normalized_title")
        or story.get("news_title")
    )

    entities = as_list(
        story.get("entities")
    )

    event_types = as_list(
        story.get("event_types")
    )

    queries = []

    if title:
        queries.append(
            f'"{title}"'
        )

    if title:
        queries.append(
            f'{title} Reuters'
        )

    if title:
        queries.append(
            f'{title} Bloomberg'
        )

    if title:
        queries.append(
            f'{title} TechCrunch'
        )

    if entities:

        entity_text = " ".join(
            str(x) for x in entities
        )

        queries.append(
            f'{entity_text} official announcement'
        )

        queries.append(
            f'{entity_text} funding valuation revenue'
        )

    if event_types:

        event_text = " ".join(
            str(x) for x in event_types
        )

        queries.append(
            f'{title} {event_text}'
        )

    # Remove duplicates while preserving order

    unique = []

    for query in queries:

        if query not in unique:
            unique.append(query)

    return unique


def create_claim_checklist(story):

    event_types = as_list(
        story.get("event_types")
    )

    checklist = [

        {
            "claim_type": "CENTRAL_CLAIM",
            "question": (
                "Is the main claim supported by "
                "reliable evidence?"
            ),
            "required": True
        },

        {
            "claim_type": "DATE",
            "question": (
                "What is the actual event date, "
                "separate from publication date?"
            ),
            "required": True
        },

        {
            "claim_type": "ENTITY",
            "question": (
                "Are all major companies, people "
                "and organizations correctly identified?"
            ),
            "required": True
        },

        {
            "claim_type": "SOURCE_INDEPENDENCE",
            "question": (
                "Are multiple sources genuinely "
                "independent?"
            ),
            "required": True
        }
    ]

    if "FUNDING" in event_types:

        checklist.append({
            "claim_type": "FUNDING",
            "question": (
                "What was the exact funding amount "
                "and financing type?"
            ),
            "required": True
        })

        checklist.append({
            "claim_type": "INVESTORS",
            "question": (
                "Which investors participated?"
            ),
            "required": True
        })

    if "VALUATION" in event_types:

        checklist.append({
            "claim_type": "VALUATION",
            "question": (
                "What was the valuation and "
                "valuation date?"
            ),
            "required": True
        })

        checklist.append({
            "claim_type": "VALUATION_TYPE",
            "question": (
                "Is the figure post-money, pre-money, "
                "estimated value or market cap?"
            ),
            "required": True
        })

    if "PRODUCT_LAUNCH" in event_types:

        checklist.append({
            "claim_type": "PRODUCT_LAUNCH",
            "question": (
                "Did the product/company actually "
                "launch as claimed?"
            ),
            "required": True
        })

    if "REGULATION" in event_types:

        checklist.append({
            "claim_type": "REGULATION",
            "question": (
                "What regulation/policy actually "
                "changed and when?"
            ),
            "required": True
        })

    if "ROBOTICS" in event_types:

        checklist.append({
            "claim_type": "ROBOTICS",
            "question": (
                "Are the robot capabilities, "
                "deployment and production claims verified?"
            ),
            "required": True
        })

    if "AI_AGENT" in event_types:

        checklist.append({
            "claim_type": "AI_AGENT",
            "question": (
                "Is the claimed AI-agent capability "
                "actually documented?"
            ),
            "required": True
        })

    return checklist


# ------------------------------------------------------------
# CREATE DOSSIER
# ------------------------------------------------------------

def create_verification_dossier(item):

    story = item.get("story", {})

    title = clean(
        story.get("normalized_title")
        or story.get("news_title")
    )

    dossier = {

        "research_id": clean(
            item.get("research_id")
        ),

        "verification_rank": item.get(
            "verification_rank"
        ),

        "created_at": datetime.now().isoformat(),

        "story": {

            "news_title": story.get(
                "news_title"
            ),

            "normalized_title": story.get(
                "normalized_title"
            ),

            "original_opportunity_score": story.get(
                "original_opportunity_score"
            ),

            "verification_priority": story.get(
                "verification_priority"
            )
        },

        "entities": as_list(
            item.get("entities")
        ),

        "event_types": as_list(
            item.get("event_types")
        ),

        "financial_signals": as_list(
            item.get("financial_signals")
        ),

        "verification_objective": (
            "Determine whether the story can be "
            "used safely as the factual foundation "
            "of an original YouTube documentary."
        ),

        "search_plan": create_search_plan(
            story
        ),

        "claim_checklist": create_claim_checklist(
            story
        ),

        # ----------------------------------------------------
        # EVIDENCE
        # ----------------------------------------------------

        "evidence": {

            "primary_sources": [],

            "independent_sources": [],

            "other_sources": [],

            "verified_facts": [],

            "financial_facts": [],

            "date_facts": [],

            "contradictions": [],

            "headline_accuracy_notes": [],

            "source_relationship_notes": []
        },

        # ----------------------------------------------------
        # VERIFICATION STATUS
        # ----------------------------------------------------

        "verification": {

            "primary_source_found": False,

            "independent_source_1_found": False,

            "independent_source_2_found": False,

            "central_claim_verified": False,

            "financial_claims_verified": False,

            "dates_verified": False,

            "contradictions_checked": False,

            "headline_accuracy_checked": False,

            "source_independence_checked": False,

            "final_confidence": None,

            "final_status": (
                "PENDING_WEB_VERIFICATION"
            )
        },

        # ----------------------------------------------------
        # PRODUCTION GATE
        # ----------------------------------------------------

        "production_gate": {

            "allowed": False,

            "reason": (
                "Story must pass factual "
                "verification first."
            )
        },

        # ----------------------------------------------------
        # FUTURE ANGLE
        # ----------------------------------------------------

        "story_development": {

            "recommended_angle": "",

            "title_options": [],

            "hook_options": [],

            "visual_opportunities": [],

            "narrative_structure": []
        }
    }

    return dossier


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():

    print("=" * 70)
    print("             WEB FACT VERIFICATION ENGINE")
    print("=" * 70)

    print("\nLoading research queue...")

    if not os.path.exists(INPUT_FILE):

        print("\nERROR:")
        print("Input file not found:")
        print(INPUT_FILE)

        return

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    queue = data.get(
        "research_queue",
        []
    )

    if not isinstance(queue, list):

        print("\nERROR:")
        print("'research_queue' is not a list.")

        return

    print(
        "Research dossiers loaded:",
        len(queue)
    )

    os.makedirs(
        OUTPUT_DIR,
        exist_ok=True
    )

    dossiers = []

    for index, item in enumerate(
        queue,
        start=1
    ):

        dossier = create_verification_dossier(
            item
        )

        dossiers.append(dossier)

        title = clean(
            dossier["story"]["normalized_title"]
        )

        print(
            f"[{index:02d}] "
            f"{dossier['research_id']} | "
            f"PENDING | "
            f"{title[:65]}"
        )

    # --------------------------------------------------------
    # DATABASE
    # --------------------------------------------------------

    database = {

        "generated_at": datetime.now().isoformat(),

        "engine": "Web Fact Verification Engine",

        "version": "1.0",

        "channel": CHANNEL,

        "verification_policy": {

            "minimum_primary_sources": 1,

            "minimum_independent_sources": 2,

            "unverified_claims_allowed": False,

            "contradictions_must_be_checked": True,

            "headline_accuracy_must_be_checked": True,

            "production_requires_verified_status": True
        },

        "total_stories": len(dossiers),

        "stories": dossiers
    }

    # --------------------------------------------------------
    # SAVE JSON
    # --------------------------------------------------------

    with open(
        OUTPUT_JSON,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            database,
            file,
            indent=4,
            ensure_ascii=False
        )

    # --------------------------------------------------------
    # REPORT
    # --------------------------------------------------------

    with open(
        OUTPUT_REPORT,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "WEB FACT VERIFICATION REPORT\n"
        )

        file.write(
            "=" * 70 + "\n\n"
        )

        file.write(
            f"Generated: "
            f"{database['generated_at']}\n"
        )

        file.write(
            f"Stories: "
            f"{len(dossiers)}\n\n"
        )

        file.write(
            "VERIFICATION POLICY\n"
        )

        file.write(
            "-" * 70 + "\n"
        )

        file.write(
            "Minimum primary sources: 1\n"
        )

        file.write(
            "Minimum independent sources: 2\n"
        )

        file.write(
            "Unverified claims allowed: NO\n"
        )

        file.write(
            "Contradictions must be checked: YES\n"
        )

        file.write(
            "Headline accuracy must be checked: YES\n"
        )

        file.write(
            "Production requires verified status: YES\n\n"
        )

        file.write(
            "STORIES\n"
        )

        file.write(
            "-" * 70 + "\n"
        )

        for dossier in dossiers:

            file.write(
                f"\n{dossier['research_id']}\n"
            )

            file.write(
                f"Title: "
                f"{dossier['story']['normalized_title']}\n"
            )

            file.write(
                f"Status: "
                f"{dossier['verification']['final_status']}\n"
            )

            file.write(
                "\nSearch Queries:\n"
            )

            for query in dossier[
                "search_plan"
            ]:

                file.write(
                    f"  - {query}\n"
                )

            file.write(
                "\nClaim Checks:\n"
            )

            for check in dossier[
                "claim_checklist"
            ]:

                file.write(
                    f"  - "
                    f"{check['claim_type']}: "
                    f"{check['question']}\n"
                )

    # --------------------------------------------------------
    # FINAL CONSOLE
    # --------------------------------------------------------

    print("\n")
    print("=" * 70)
    print("       VERIFICATION WORKSPACE CREATED")
    print("=" * 70)

    print(
        "\nTotal stories:",
        len(dossiers)
    )

    print(
        "\nAll stories currently remain:"
    )

    print(
        "PENDING_WEB_VERIFICATION"
    )

    print(
        "\nThis is intentional."
    )

    print(
        "No story has been marked verified "
        "without evidence."
    )

    print(
        "\nJSON:"
    )

    print(
        OUTPUT_JSON
    )

    print(
        "\nReport:"
    )

    print(
        OUTPUT_REPORT
    )

    print(
        "\n" + "=" * 70
    )


if __name__ == "__main__":
    main()