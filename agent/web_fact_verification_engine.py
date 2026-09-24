from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from pathlib import Path
from urllib.parse import urlparse

try:
    from .config_loader import CONFIG
except ImportError:
    from config_loader import CONFIG

INPUT_FILE = Path(CONFIG["paths"]["verification_queue"])
OUTPUT_DIR = Path("research/web_fact_verification")
OUTPUT_JSON = OUTPUT_DIR / "web_fact_verification_database.json"
OUTPUT_REPORT = OUTPUT_DIR / "web_fact_verification_report.txt"

TRUSTED_INDEPENDENT = {
    "reuters.com", "apnews.com", "bloomberg.com", "cnbc.com",
    "ft.com", "wsj.com", "techcrunch.com", "theverge.com",
    "wired.com", "nytimes.com", "bbc.com", "forbes.com", "fortune.com"
}

SEARCH_DOMAINS = {
    "google.com", "google.co.uk", "news.google.com", "bing.com",
    "search.yahoo.com", "yahoo.com", "duckduckgo.com"
}

def clean(value):
    return str(value or "").strip()

def normalize_url(url):
    return clean(url).rstrip("/")

def domain(url):
    try:
        host = urlparse(clean(url)).netloc.lower().split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""

def field(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)

def extract_citations(interaction):
    rows = []
    steps = field(interaction, "steps", []) or []
    for step in steps:
        if field(step, "type", "") != "model_output":
            continue
        for block in field(step, "content", []) or []:
            annotations = field(block, "annotations", []) or []
            for ann in annotations:
                if field(ann, "type", "") != "url_citation":
                    continue
                url = normalize_url(field(ann, "url", ""))
                title = clean(field(ann, "title", ""))
                if url and not any(x["url"] == url for x in rows):
                    rows.append({"url": url, "title": title})
    return rows

def get_output_text(interaction):
    return clean(field(interaction, "output_text", ""))

def parse_json_response(raw):
    text = clean(raw)
    fence = chr(96) * 3
    if text.startswith(fence):
        text = text[len(fence):]
        if text.lower().startswith("json"):
            text = text[4:]
        if text.endswith(fence):
            text = text[:-len(fence)]
    return json.loads(text.strip())

def source_lookup(citations):
    return {normalize_url(x["url"]): x for x in citations}

def classify_sources(citations, claimed_roles):
    citation_map = source_lookup(citations)
    role_map = {
        normalize_url(x.get("url")): clean(x.get("role")).upper()
        for x in (claimed_roles or [])
        if isinstance(x, dict) and x.get("url")
    }

    sources = []
    for url, citation in citation_map.items():
        d = domain(url)
        if d in SEARCH_DOMAINS:
            continue
        role = role_map.get(url, "OTHER")
        if role not in {"PRIMARY", "INDEPENDENT", "OTHER"}:
            role = "OTHER"
        if d in TRUSTED_INDEPENDENT:
            role = "INDEPENDENT"
        sources.append({
            "url": url,
            "title": citation["title"],
            "source_domain": d,
            "role": role,
            "source_type": role
        })
    return sources

def build_prompt(item):
    story = item.get("story") or {}
    title = clean(story.get("normalized_title") or story.get("news_title"))
    entities = item.get("entities") or []
    events = item.get("event_types") or []
    queries = item.get("search_queries") or []
    requirements = item.get("evidence_requirements") or []

    return f"""You are a strict factual verification agent for a US-focused AI & Future Technology YouTube channel.

Use CURRENT Google Search results. Do not rely on memory. Verify the underlying event, not just whether the headline exists.

CANDIDATE:
{title}

ENTITIES:
{", ".join(map(str, entities))}

EVENT TYPES:
{", ".join(map(str, events))}

SEARCH PLAN:
{json.dumps(queries, ensure_ascii=False)}

REQUIRED CHECKS:
{json.dumps(requirements, ensure_ascii=False)}

VERIFICATION RULES:
1. Search for an official or primary source whenever one should reasonably exist.
2. Also find at least two genuinely independent credible sources.
3. Do not count search engines, syndicated copies, press-release mirrors, or multiple pages repeating the same wire story as independent.
4. Verify the event date, entity identity, central claim, headline accuracy, and financial numbers when present.
5. State contradictions explicitly.
6. A PASS is allowed only when the evidence supports the central claim.
7. Source URLs in source_roles MUST be URLs actually returned by Google Search. Never invent a URL.
8. Be conservative. Missing evidence means FAIL.
9. Return JSON only.

Return exactly this structure:
{{
  "verdict": "PASS" or "FAIL",
  "central_claim_verified": true,
  "entity_verified": true,
  "dates_verified": true,
  "headline_accuracy_checked": true,
  "source_independence_checked": true,
  "contradictions_checked": true,
  "financial_claims_verified": true,
  "verified_facts": ["fact 1", "fact 2"],
  "financial_facts": [],
  "date_facts": [],
  "contradictions": [],
  "headline_accuracy_notes": [],
  "source_roles": [
    {{"url": "actual cited URL", "role": "PRIMARY", "reason": "why this is primary"}},
    {{"url": "actual cited URL", "role": "INDEPENDENT", "reason": "why this is independent"}}
  ],
  "recommended_angle": "one sentence",
  "confidence": 0
}}
"""

def run_story(item, client, model):
    interaction = client.interactions.create(
        model=model,
        input=build_prompt(item),
        tools=[{"type": "google_search"}],
    )
    result = parse_json_response(get_output_text(interaction))
    citations = extract_citations(interaction)
    result["classified_sources"] = classify_sources(citations, result.get("source_roles"))
    result["citation_count"] = len(citations)
    return result

def build_dossier(item, result):
    sources = result.get("classified_sources", [])
    primary = [s for s in sources if s["role"] == "PRIMARY"]
    independent = [s for s in sources if s["role"] == "INDEPENDENT"]
    other = [s for s in sources if s["role"] == "OTHER"]
    domains = {s["source_domain"] for s in sources if s["source_domain"]}

    facts = [clean(x) for x in (result.get("verified_facts") or []) if clean(x)]
    contradictions = [clean(x) for x in (result.get("contradictions") or []) if clean(x)]

    gate_ok = (
        result.get("verdict") == "PASS"
        and result.get("central_claim_verified") is True
        and result.get("entity_verified") is True
        and result.get("dates_verified") is True
        and result.get("headline_accuracy_checked") is True
        and result.get("source_independence_checked") is True
        and result.get("contradictions_checked") is True
        and len(primary) >= int(CONFIG["verification"]["minimum_primary_sources"])
        and len(independent) >= int(CONFIG["verification"]["minimum_independent_sources"])
        and len(domains) >= int(CONFIG["verification"]["minimum_unique_independent_domains"])
        and len(facts) >= 2
        and not contradictions
    )

    story = item.get("story") or {}
    return {
        "research_id": clean(item.get("research_id")),
        "verification_rank": item.get("verification_rank"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "story": {
            "news_title": story.get("news_title"),
            "normalized_title": story.get("normalized_title"),
            "original_opportunity_score": story.get("original_opportunity_score"),
            "verification_priority": story.get("verification_priority"),
        },
        "entities": item.get("entities") or [],
        "event_types": item.get("event_types") or [],
        "financial_signals": item.get("money_signals") or [],
        "verification_objective": "Determine whether the story is factually supportable as the basis of an original YouTube documentary.",
        "evidence": {
            "primary_sources": primary,
            "independent_sources": independent,
            "other_sources": other,
            "verified_facts": facts,
            "financial_facts": result.get("financial_facts") or [],
            "date_facts": result.get("date_facts") or [],
            "contradictions": contradictions,
            "headline_accuracy_notes": result.get("headline_accuracy_notes") or [],
            "source_relationship_notes": []
        },
        "verification": {
            "primary_source_found": len(primary) >= 1,
            "independent_source_1_found": len(independent) >= 1,
            "independent_source_2_found": len(independent) >= 2,
            "central_claim_verified": bool(result.get("central_claim_verified")),
            "financial_claims_verified": bool(result.get("financial_claims_verified")),
            "dates_verified": bool(result.get("dates_verified")),
            "contradictions_checked": bool(result.get("contradictions_checked")),
            "headline_accuracy_checked": bool(result.get("headline_accuracy_checked")),
            "source_independence_checked": bool(result.get("source_independence_checked")),
            "entity_verified": bool(result.get("entity_verified")),
            "entities_verified": bool(result.get("entity_verified")),
            "final_confidence": result.get("confidence"),
            "final_status": "VERIFIED" if gate_ok else "FAILED_WEB_VERIFICATION",
            "verification_angle": result.get("recommended_angle", ""),
            "citation_count": result.get("citation_count", 0)
        },
        "production_gate": {
            "allowed": gate_ok,
            "reason": "All factual verification gates passed." if gate_ok else "Web verification requirements not satisfied."
        }
    }

def main():
    load_dotenv(Path(".env"))
    try:
        from google import genai
    except ImportError:
        print("ERROR: google-genai is not installed in this project virtual environment.")
        print(r'Install once with: .\\.venv\\Scripts\\python.exe -m pip install -U google-genai')
        return 1

    print("=" * 72)
    print("WEB FACT VERIFICATION ENGINE v2.0 — LIVE GOOGLE SEARCH")
    print("=" * 72)

    if not INPUT_FILE.exists():
        print("ERROR: Verification queue missing:", INPUT_FILE)
        return 1

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY is missing.")
        return 1

    queue = json.loads(INPUT_FILE.read_text(encoding="utf-8")).get("research_queue", [])
    if not queue:
        print("ERROR: No research dossiers available.")
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    models = CONFIG["ai"]["preferred_models"]
    client = genai.Client(
        api_key=api_key,
        http_options={"api_version": CONFIG["ai"].get("api_version", "v1")}
    )

    records = []
    for index, item in enumerate(queue, 1):
        title = clean((item.get("story") or {}).get("normalized_title"))
        print(f"[{index:02d}/{len(queue)}] Verifying: {title[:90]}")
        result = None
        last_error = ""
        for model in models:
            try:
                result = run_story(item, client, model)
                break
            except Exception as exc:
                last_error = str(exc)
                print(f"  {model} failed: {exc}")
        if result is None:
            result = {
                "verdict": "FAIL",
                "central_claim_verified": False,
                "entity_verified": False,
                "dates_verified": False,
                "headline_accuracy_checked": False,
                "source_independence_checked": False,
                "contradictions_checked": False,
                "financial_claims_verified": False,
                "verified_facts": [],
                "financial_facts": [],
                "date_facts": [],
                "contradictions": [f"Verifier error: {last_error}"],
                "headline_accuracy_notes": [],
                "source_roles": [],
                "classified_sources": [],
                "citation_count": 0
            }
        records.append(build_dossier(item, result))

    database = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": "Web Fact Verification Engine v2.0",
        "channel": {
            "name": CONFIG["channel"]["primary_niche"],
            "target_market": CONFIG["channel"]["primary_market"],
            "language": CONFIG["channel"]["language"],
            "style": CONFIG["channel"]["style"],
            "format": CONFIG["channel"]["format"]
        },
        "verification_policy": CONFIG["verification"],
        "total_stories": len(records),
        "verified_stories": sum(1 for r in records if r["verification"]["final_status"] == "VERIFIED"),
        "stories": records
    }
    OUTPUT_JSON.write_text(json.dumps(database, indent=4, ensure_ascii=False), encoding="utf-8")

    lines = [
        "WEB FACT VERIFICATION REPORT",
        "=" * 72,
        f"Stories checked: {len(records)}",
        f"Verified: {database['verified_stories']}",
        ""
    ]
    for r in records:
        v = r["verification"]
        src = r["evidence"]["primary_sources"] + r["evidence"]["independent_sources"]
        domains = len({s["source_domain"] for s in src if s.get("source_domain")})
        lines.append(f"{r['research_id']} | {v['final_status']} | {r['story']['normalized_title']}")
        lines.append(f"  Sources: primary={len(r['evidence']['primary_sources'])}, independent={len(r['evidence']['independent_sources'])}, domains={domains}, citations={v.get('citation_count', 0)}")
        if v.get("verification_angle"):
            lines.append(f"  Angle: {v['verification_angle']}")
        if r["evidence"]["contradictions"]:
            lines.append("  Contradictions: " + " | ".join(r["evidence"]["contradictions"][:3]))
    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("Verified stories:", database["verified_stories"])
    print("Saved:", OUTPUT_JSON)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
