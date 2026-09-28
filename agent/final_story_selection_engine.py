"""Final story selection engine.

This engine is the last gate before production.
It never treats traffic alone as permission to publish.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from config_loader import CONFIG

PROJECT_ROOT = Path(__file__).resolve().parent.parent
QUEUE_FILE = PROJECT_ROOT / CONFIG["paths"]["verification_queue"]
VERIFICATION_FILE = PROJECT_ROOT / CONFIG["paths"]["verification_database"]
OUTPUT_DIR = PROJECT_ROOT / "research" / "final_story_selection"
OUTPUT_JSON = OUTPUT_DIR / "final_story_selection.json"
OUTPUT_TXT = OUTPUT_DIR / "final_story_selection_report.txt"

SEARCH_ENGINE_DOMAINS = {
    "google.com", "google.co.uk", "news.google.com", "bing.com",
    "search.yahoo.com", "yahoo.com", "duckduckgo.com", "yandex.com"
}

TRUSTED_INDEPENDENT_PUBLISHERS = {
    "reuters.com", "apnews.com", "bloomberg.com", "cnbc.com",
    "ft.com", "wsj.com", "techcrunch.com", "theverge.com", "wired.com",
    "nytimes.com", "forbes.com", "fortune.com", "bbc.com"
}

def clean(value) -> str:
    return str(value or "").strip()

def domain_from_url(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower().split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""

def source_domains(evidence: list[dict]) -> set[str]:
    domains = set()
    for item in evidence:
        domain = clean(item.get("source_domain")) or domain_from_url(clean(item.get("url")))
        if not domain or domain in SEARCH_ENGINE_DOMAINS:
            continue
        if any(domain == d or domain.endswith("." + d) for d in SEARCH_ENGINE_DOMAINS):
            continue
        domains.add(domain)
    return domains

def count_trusted_independent_sources(evidence: list[dict]) -> int:
    domains = source_domains(evidence)
    return sum(
        1 for domain in domains
        if any(domain == trusted or domain.endswith("." + trusted) for trusted in TRUSTED_INDEPENDENT_PUBLISHERS)
    )

def approved_status(status: str) -> bool:
    return clean(status).upper() in {
        str(x).upper() for x in CONFIG["verification"]["approved_statuses"]
    }

def verification_passes(item: dict) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    verification = item.get("verification") or {}
    gate = item.get("production_gate") or {}
    evidence = item.get("evidence") or {}
    all_evidence = []
    for key in ("primary_sources", "independent_sources", "other_sources"):
        values = evidence.get(key)
        if isinstance(values, list):
            all_evidence.extend(values)

    domains = source_domains(all_evidence)
    primary_count = len(evidence.get("primary_sources") or [])
    independent_count = len(evidence.get("independent_sources") or [])
    verified_facts = len(evidence.get("verified_facts") or [])
    status = clean(verification.get("final_status")).upper()

    if not approved_status(status):
        reasons.append(f"verification_status={status or 'MISSING'}")

    if gate.get("allowed") is not True:
        reasons.append("production_gate=BLOCKED")

    if CONFIG["verification"].get("require_central_claim_verified") and verification.get("central_claim_verified") is not True:
        reasons.append("central_claim_not_verified")

    if CONFIG["verification"].get("require_entity_verified") and not (verification.get("entity_verified") is True or verification.get("entities_verified") is True):
        reasons.append("entity_verification_missing")

    if CONFIG["verification"].get("require_date_verified") and verification.get("dates_verified") is not True:
        reasons.append("date_verification_missing")

    if CONFIG["verification"].get("require_headline_accuracy_checked") and verification.get("headline_accuracy_checked") is not True:
        reasons.append("headline_accuracy_not_checked")

    if CONFIG["verification"].get("require_source_independence_checked") and verification.get("source_independence_checked") is not True:
        reasons.append("source_independence_not_checked")

    if CONFIG["verification"].get("require_contradictions_checked") and verification.get("contradictions_checked") is not True:
        reasons.append("contradictions_not_checked")

    if primary_count < int(CONFIG["verification"]["minimum_primary_sources"]):
        reasons.append(f"primary_sources={primary_count}")

    if independent_count < int(CONFIG["verification"]["minimum_independent_sources"]):
        reasons.append(f"independent_sources={independent_count}")

    if len(domains) < int(CONFIG["verification"]["minimum_unique_independent_domains"]):
        reasons.append(f"unique_evidence_domains={len(domains)}")

    if verified_facts < 2:
        reasons.append(f"verified_facts={verified_facts}")

    if len(evidence.get("contradictions") or []) > int(CONFIG["story_selection"]["max_contradictions_allowed"]):
        reasons.append("unresolved_contradictions_present")

    return len(reasons) == 0, reasons

def opportunity_score(queue_item: dict) -> float:
    story = queue_item.get("story") or {}
    raw = story.get("original_opportunity_score", 0)
    try:
        return max(0.0, min(100.0, float(raw)))
    except (TypeError, ValueError):
        return 0.0

def verification_quality_score(item: dict) -> float:
    evidence = item.get("evidence") or {}
    verification = item.get("verification") or {}
    score = 0.0
    if verification.get("central_claim_verified") is True:
        score += 30
    if verification.get("dates_verified") is True:
        score += 10
    if verification.get("headline_accuracy_checked") is True:
        score += 10
    if verification.get("source_independence_checked") is True:
        score += 10
    if verification.get("contradictions_checked") is True:
        score += 10
    if verification.get("financial_claims_verified") is True:
        score += 10
    primary = len(evidence.get("primary_sources") or [])
    independent = len(evidence.get("independent_sources") or [])
    score += min(primary, 3) * 4
    score += min(independent, 5) * 2
    return min(100.0, score)

def candidate_score(queue_item: dict, verification_item: dict) -> float:
    demand = opportunity_score(queue_item)
    quality = verification_quality_score(verification_item)
    priority = queue_item.get("verification_priority") or 0
    try:
        priority = max(0.0, min(100.0, float(priority)))
    except (TypeError, ValueError):
        priority = 0.0
    return round((quality * 0.60) + (demand * 0.30) + (priority * 0.10), 2)


def demo_verification_passes(item: dict) -> tuple[bool, list[str]]:
    """Controlled demo gate for generating one non-publishable test video.

    This mode is intentionally softer than the publication gate, but it still
    requires enough evidence to keep the generated demo grounded:
    one primary source, two independent domains, one verified fact, a verified
    central claim, and zero unresolved contradictions.
    """
    policy = CONFIG["verification"].get("demo_production") or {}
    evidence = item.get("evidence") or {}
    verification = item.get("verification") or {}
    reasons: list[str] = []

    if len(evidence.get("primary_sources") or []) < int(policy.get("requires_primary_sources", 1)):
        reasons.append("demo_primary_sources_below_minimum")

    independent = evidence.get("independent_sources") or []
    if len(independent) < int(policy.get("requires_independent_sources", 2)):
        reasons.append("demo_independent_sources_below_minimum")

    domains = source_domains(independent)
    if len(domains) < int(policy.get("requires_unique_independent_domains", 2)):
        reasons.append("demo_unique_independent_domains_below_minimum")

    if len(evidence.get("verified_facts") or []) < int(policy.get("minimum_verified_facts", 1)):
        reasons.append("demo_verified_facts_below_minimum")

    if policy.get("require_central_claim_verified", True) and verification.get("central_claim_verified") is not True:
        reasons.append("demo_central_claim_not_verified")

    if policy.get("require_zero_contradictions", True) and (evidence.get("contradictions") or []):
        reasons.append("demo_unresolved_contradictions_present")

    return len(reasons) == 0, reasons

def run_final_selector() -> int:
    print("=" * 72)
    print("FINAL STORY SELECTION ENGINE v3 — VERIFICATION GATED")
    print("=" * 72)

    if not QUEUE_FILE.exists() or not VERIFICATION_FILE.exists():
        print("ERROR: Required verification files are missing.")
        print("Queue:", QUEUE_FILE.exists())
        print("Verification database:", VERIFICATION_FILE.exists())
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    queue_data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    verification_data = json.loads(VERIFICATION_FILE.read_text(encoding="utf-8"))

    queue_items = queue_data.get("research_queue", [])
    verification_items = verification_data.get("stories", [])
    verification_map = {clean(item.get("research_id")): item for item in verification_items}

    candidates = []
    demo_candidates = []
    disqualified = []

    for queue_item in queue_items:
        research_id = clean(queue_item.get("research_id"))
        verification_item = verification_map.get(research_id)
        title_data = queue_item.get("story") or {}
        title = clean(title_data.get("normalized_title") or title_data.get("news_title"))

        if not verification_item:
            disqualified.append({
                "research_id": research_id,
                "title": title,
                "reason": "No verification dossier exists."
            })
            continue

        passed, reasons = verification_passes(verification_item)
        item = {
            "research_id": research_id,
            "title": title,
            "verification_status": clean((verification_item.get("verification") or {}).get("final_status")),
            "verification_quality_score": round(verification_quality_score(verification_item), 2),
            "opportunity_score": round(opportunity_score(queue_item), 2),
            "final_selection_score": candidate_score(queue_item, verification_item) if passed else 0.0,
            "source_domains": sorted(source_domains([
                source for key in ("primary_sources", "independent_sources", "other_sources")
                for source in (verification_item.get("evidence", {}).get(key, []) or [])
            ])),
            "independent_source_count": len(verification_item.get("evidence", {}).get("independent_sources", []) or []),
            "passed_gate": passed,
            "gate_reasons": reasons,
            "source_story": title_data,
            "verification": verification_item.get("verification", {}),
            "evidence": verification_item.get("evidence", {})
        }

        if passed:
            candidates.append(item)
        else:
            demo_passed, demo_reasons = demo_verification_passes(verification_item)
            item["demo_passed_gate"] = demo_passed
            item["demo_gate_reasons"] = demo_reasons
            if demo_passed:
                demo_candidates.append(item)
            disqualified.append(item)

    candidates.sort(key=lambda x: (x["final_selection_score"], x["verification_quality_score"], x["opportunity_score"]), reverse=True)
    selected = candidates[0] if candidates else None

    demo_selected = False
    demo_policy = CONFIG["verification"].get("demo_production") or {}
    if selected is None and demo_policy.get("enabled") is True and demo_candidates:
        demo_candidates.sort(
            key=lambda x: (
                len(x.get("evidence", {}).get("verified_facts", []) or []),
                len(x.get("evidence", {}).get("primary_sources", []) or []),
                len(x.get("evidence", {}).get("independent_sources", []) or []),
                x.get("opportunity_score", 0),
            ),
            reverse=True,
        )
        selected = demo_candidates[0]
        demo_selected = True
        selected["selection_mode"] = "DEMO_PREVIEW"
        selected["publish_allowed"] = False
        selected["demo_gate_reasons"] = []

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": "Final Story Selection Engine v4",
        "selection_policy": CONFIG["story_selection"],
        "verification_policy": CONFIG["verification"],
        "total_evaluated": len(queue_items),
        "verified_candidates": len(candidates),
        "demo_candidates": len(demo_candidates),
        "selected_story": selected,
        "runner_ups": candidates[1:5],
        "disqualified_stories": disqualified,
        "production_ready": bool(selected),
        "selection_mode": "DEMO_PREVIEW" if demo_selected else ("VERIFIED" if selected else "NONE"),
        "publish_allowed": False if demo_selected else bool(selected)
    }

    OUTPUT_JSON.write_text(json.dumps(output, indent=4, ensure_ascii=False), encoding="utf-8")

    report = [
        "FINAL STORY SELECTION REPORT",
        "=" * 72,
        f"Generated: {output['generated_at']}",
        f"Stories evaluated: {output['total_evaluated']}",
        f"Verified candidates: {output['verified_candidates']}",
        ""
    ]

    if selected:
        report.extend([
            "SELECTED STORY:",
            f"Research ID: {selected['research_id']}",
            f"Title: {selected['title']}",
            f"Selection mode: {selected.get('selection_mode', 'VERIFIED')}",
            f"Selection score: {selected['final_selection_score']}",
            f"Verification quality: {selected['verification_quality_score']}",
            f"Opportunity score: {selected['opportunity_score']}",
            f"Independent sources: {selected['independent_source_count']}",
            "Domains: " + ", ".join(selected["source_domains"]),
            f"Publish allowed: {output['publish_allowed']}",
            ""
        ])
    else:
        report.extend([
            "NO STORY SELECTED.",
            "Production is blocked because no story passed the verification gate.",
            ""
        ])

    report.append("DISQUALIFIED / BLOCKED STORIES:")
    for item in disqualified:
        report.append(f"- {item.get('research_id', '-')} | {item.get('title', '-')}")
        reasons = item.get("gate_reasons") or [item.get("reason", "blocked")]
        report.append("  Reasons: " + "; ".join(str(x) for x in reasons))

    OUTPUT_TXT.write_text("\n".join(report), encoding="utf-8")

    if selected:
        print(f"SELECTED: {selected['title']}")
        if demo_selected:
            print("Production gate: DEMO PREVIEW")
            print("Publish gate: BLOCKED")
        else:
            print("Production gate: PASS")
            print("Publish gate: PASS")
        return 0

    print("NO STORY SELECTED.")
    print("Production gate: BLOCKED")
    return 2

if __name__ == "__main__":
    raise SystemExit(run_final_selector())