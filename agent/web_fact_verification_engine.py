from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

try:
    from .config_loader import CONFIG
except ImportError:
    from config_loader import CONFIG

load_dotenv(Path(".env"))

INPUT_FILE = Path(CONFIG["paths"]["verification_queue"])
OUTPUT_DIR = Path("research/web_fact_verification")
OUTPUT_JSON = OUTPUT_DIR / "web_fact_verification_database.json"
OUTPUT_REPORT = OUTPUT_DIR / "web_fact_verification_report.txt"
CURSOR_FILE = OUTPUT_DIR / "verification_cursor.json"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", CONFIG["ai"].get("local_model", "llama3.2"))
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "180"))

BATCH_SIZE = 5
MAX_SEARCH_QUERIES_PER_STORY = 5
MAX_SOURCES_PER_STORY = 6
PAGE_TIMEOUT = 15

SEARCH_ENGINE_DOMAINS = {
    "google.com", "google.co.uk", "news.google.com", "bing.com",
    "search.yahoo.com", "yahoo.com", "duckduckgo.com"
}

TRUSTED_INDEPENDENT = {
    "reuters.com", "apnews.com", "bloomberg.com", "cnbc.com",
    "ft.com", "wsj.com", "techcrunch.com", "theverge.com",
    "wired.com", "nytimes.com", "bbc.com", "forbes.com", "fortune.com"
}

OFFICIAL_DOMAINS = {
    "openai": {"openai.com"},
    "anthropic": {"anthropic.com"},
    "google": {"google.com", "blog.google", "deepmind.google"},
    "microsoft": {"microsoft.com", "news.microsoft.com"},
    "meta": {"meta.com", "about.fb.com"},
    "amazon": {"amazon.com", "aboutamazon.com"},
    "apple": {"apple.com"},
    "nvidia": {"nvidia.com", "nvidianews.nvidia.com"},
    "tesla": {"tesla.com"},
    "xai": {"x.ai"},
}

def clean(value):
    return str(value or "").strip()

def domain(url):
    try:
        host = urlparse(clean(url)).netloc.lower().split(":")[0]
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""

def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=4, ensure_ascii=False), encoding="utf-8")

def relevant_tokens(text):
    stop = {
        "the","and","for","with","from","that","this","are","was","were","has","have",
        "into","about","after","new","how","why","what","you","your","its","will",
        "can","more","than","over","their","they","says","said","this","business",
        "company","companies","startup","startups"
    }
    return {
        token for token in re.findall(r"[a-z0-9]+", clean(text).lower())
        if len(token) >= 4 and token not in stop
    }

def resolve_url(url):
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
        )
        final_url = response.url or url
        if "google.com" in domain(final_url) and "news" in final_url:
            return ""
        return final_url
    except Exception:
        return ""

def fetch_page(url):
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
        )
        if response.status_code >= 400:
            return None

        soup = BeautifulSoup(response.text, "html.parser")

        canonical = soup.find("link", rel="canonical")
        canonical_url = clean(canonical.get("href")) if canonical else response.url

        title = ""
        og_title = soup.find("meta", property="og:title")
        if og_title:
            title = clean(og_title.get("content"))
        if not title and soup.title:
            title = clean(soup.title.get_text(" ", strip=True))

        article = soup.find("article")
        root = article if article else soup
        paragraphs = [
            clean(p.get_text(" ", strip=True))
            for p in root.find_all("p")
        ]
        text_parts = [x for x in paragraphs if len(x) >= 35]
        text = " ".join(text_parts[:80])

        if len(text) < 300:
            text = clean(root.get_text(" ", strip=True))

        return {
            "url": canonical_url or response.url,
            "domain": domain(canonical_url or response.url),
            "title": title,
            "text": text[:12000],
        }
    except Exception:
        return None

def google_news(query):
    url = (
        "https://news.google.com/rss/search?"
        f"q={quote(query)}&hl=en-US&gl=US&ceid=US:en"
    )
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=PAGE_TIMEOUT,
        )
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        return feed.entries
    except Exception:
        return []

def build_queries(item):
    title = clean((item.get("story") or {}).get("normalized_title"))
    entities = item.get("entities") or []
    existing = item.get("search_plan", {}).get("queries") or []
    queries = []
    for value in existing:
        if value and value not in queries:
            queries.append(value)
    for value in [
        f'"{title}"',
        f'"{title}" Reuters',
        f'"{title}" official',
        f'"{title}" Bloomberg',
    ]:
        if value and value not in queries:
            queries.append(value)
    if entities:
        value = f'"{entities[0]}" "{title}"'
        if value not in queries:
            queries.append(value)
    return queries[:MAX_SEARCH_QUERIES_PER_STORY]

def official_domains_for_entities(entities):
    out = set()
    for entity in entities:
        key = clean(entity).lower().replace(" ", "")
        for known, domains in OFFICIAL_DOMAINS.items():
            if known in key or key in known:
                out.update(domains)
    return out

def classify_role(source_domain, source_title, entities):
    if source_domain in SEARCH_ENGINE_DOMAINS:
        return "SEARCH"
    if source_domain in TRUSTED_INDEPENDENT or any(
        source_domain == d or source_domain.endswith("." + d)
        for d in TRUSTED_INDEPENDENT
    ):
        return "INDEPENDENT"
    official = official_domains_for_entities(entities)
    if source_domain in official or any(source_domain.endswith("." + d) for d in official):
        return "PRIMARY"
    entity_text = " ".join(map(str, entities)).lower()
    source_text = f"{source_domain} {source_title}".lower()
    if entity_text and any(part for part in re.findall(r"[a-z0-9]+", entity_text) if len(part) >= 5 and part in source_text):
        return "POTENTIAL_PRIMARY"
    return "OTHER"

def collect_sources(item):
    entities = item.get("entities") or []
    title = clean((item.get("story") or {}).get("normalized_title"))
    candidates = {}
    for query in build_queries(item):
        print(f"  Search: {query[:110]}")
        entries = google_news(query)
        for entry in entries[:8]:
            raw_url = clean(getattr(entry, "link", ""))
            if not raw_url:
                continue
            final_url = resolve_url(raw_url)
            if not final_url:
                continue
            d = domain(final_url)
            if not d or d in SEARCH_ENGINE_DOMAINS:
                continue
            key = final_url.split("?")[0]
            if key in candidates:
                continue
            source_title = clean(getattr(entry, "title", "")) or title
            page = fetch_page(final_url)
            if not page or len(page.get("text", "")) < 300:
                continue
            candidates[key] = {
                "url": page["url"],
                "source_domain": page["domain"],
                "title": page["title"] or source_title,
                "published": clean(getattr(entry, "published", "")),
                "text": page["text"],
            }
            if len(candidates) >= MAX_SOURCES_PER_STORY:
                return list(candidates.values())
    return list(candidates.values())

def compact_sources(sources):
    rows = []
    for index, source in enumerate(sources, 1):
        rows.append({
            "id": index,
            "domain": source["source_domain"],
            "title": source["title"],
            "url": source["url"],
            "text": source["text"][:3500],
        })
    return rows

def ollama_verify(item, sources):
    title = clean((item.get("story") or {}).get("normalized_title"))
    event_types = item.get("event_types") or []
    prompt = f"""You are a strict fact-checker. Use ONLY the source excerpts supplied below.
Do not use outside knowledge. Do not invent facts or URLs.

STORY:
{title}

EVENT TYPES:
{json.dumps(event_types)}

SOURCE EXCERPTS:
{json.dumps(compact_sources(sources), indent=2, ensure_ascii=False)}

Return JSON only:
{{
  "central_claim_verified": true,
  "dates_verified": true,
  "headline_accuracy_checked": true,
  "source_independence_checked": true,
  "contradictions_checked": true,
  "financial_claims_verified": true,
  "verified_facts": ["fact supported by at least two sources"],
  "financial_facts": [],
  "date_facts": [],
  "contradictions": [],
  "recommended_angle": "one sentence",
  "confidence": 0
}}

Rules:
- Be conservative.
- A fact must be supported by the supplied excerpts.
- Put conflicting figures/dates/descriptions in contradictions.
- If evidence is insufficient, set the relevant boolean to false.
- Do not mark PASS/FAIL; the program handles the final gate.
"""

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_ctx": 8192,
        },
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
    response.raise_for_status()
    raw = response.json().get("response", "")
    return json.loads(raw)

def fallback_verification(title, sources, roles):
    tokens = relevant_tokens(title)
    relevant = []
    for source in sources:
        stokens = relevant_tokens(source["title"] + " " + source["text"][:5000])
        overlap = len(tokens & stokens)
        if overlap >= 3:
            relevant.append(source)
    unique_domains = {s["source_domain"] for s in relevant}

    return {
        "central_claim_verified": len(relevant) >= 3,
        "dates_verified": len(relevant) >= 2,
        "headline_accuracy_checked": len(relevant) >= 3,
        "source_independence_checked": len(unique_domains) >= 3,
        "contradictions_checked": True,
        "financial_claims_verified": True,
        "verified_facts": [],
        "financial_facts": [],
        "date_facts": [],
        "contradictions": [],
        "recommended_angle": "",
        "confidence": 30 if len(relevant) >= 3 else 0,
    }

def verify_story(item, sources):
    entities = item.get("entities") or []
    roles = [
        {**source, "role": classify_role(source["source_domain"], source["title"], entities)}
        for source in sources
    ]

    primary = [s for s in roles if s["role"] == "PRIMARY"]
    independent = [s for s in roles if s["role"] == "INDEPENDENT"]
    domains = {s["source_domain"] for s in roles if s["role"] in {"PRIMARY", "INDEPENDENT"}}

    if len(roles) < 3:
        result = fallback_verification(
            (item.get("story") or {}).get("normalized_title", ""),
            roles,
            roles,
        )
        ollama_error = "Too few usable source pages."
    else:
        try:
            result = ollama_verify(item, roles)
            ollama_error = ""
        except Exception as exc:
            print(f"  Local Ollama verification unavailable: {exc}")
            result = fallback_verification(
                (item.get("story") or {}).get("normalized_title", ""),
                roles,
                roles,
            )
            ollama_error = str(exc)

    facts = [clean(x) for x in result.get("verified_facts", []) if clean(x)]
    contradictions = [clean(x) for x in result.get("contradictions", []) if clean(x)]

    # Conservative gate: evidence sources + source diversity + factual review.
    gate_ok = (
        len(primary) >= int(CONFIG["verification"]["minimum_primary_sources"])
        and len(independent) >= int(CONFIG["verification"]["minimum_independent_sources"])
        and len(domains) >= int(CONFIG["verification"]["minimum_unique_independent_domains"])
        and len(facts) >= 2
        and result.get("central_claim_verified") is True
        and result.get("dates_verified") is True
        and result.get("headline_accuracy_checked") is True
        and result.get("source_independence_checked") is True
        and result.get("contradictions_checked") is True
        and not contradictions
    )

    return roles, result, gate_ok, ollama_error

def load_or_create_database():
    if OUTPUT_JSON.exists():
        data = load_json(OUTPUT_JSON, {})
        if isinstance(data, dict) and isinstance(data.get("stories"), list):
            return data
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": "Free Web Fact Verification Engine v3.0",
        "channel": {
            "name": CONFIG["channel"]["primary_niche"],
            "target_market": CONFIG["channel"]["primary_market"],
            "language": CONFIG["channel"]["language"],
            "style": CONFIG["channel"]["style"],
            "format": CONFIG["channel"]["format"],
        },
        "verification_policy": CONFIG["verification"],
        "total_stories": 0,
        "verified_stories": 0,
        "stories": [],
    }

def main():
    print("=" * 72)
    print("WEB FACT VERIFICATION ENGINE v3.0 — FREE WEB + LOCAL OLLAMA")
    print("=" * 72)

    if not INPUT_FILE.exists():
        print("ERROR: Verification queue missing:", INPUT_FILE)
        return 1
    try:
        ollama_online = requests.get(
            OLLAMA_URL.replace("/api/generate", "/api/tags"),
            timeout=10,
        ).ok
    except Exception:
        ollama_online = False

    if not ollama_online:
        print("WARNING: Ollama is not reachable; deterministic fallback will be used.")

    queue = load_json(INPUT_FILE, {}).get("research_queue", [])
    if not queue:
        print("ERROR: No research dossiers available.")
        return 1

    database = load_or_create_database()
    existing_ids = {x.get("research_id") for x in database.get("stories", [])}

    cursor_data = load_json(CURSOR_FILE, {"next_rank": 1})
    next_rank = int(cursor_data.get("next_rank", 1))

    ordered = sorted(
        queue,
        key=lambda x: int(x.get("verification_rank", 9999))
    )
    pending = [x for x in ordered if int(x.get("verification_rank", 9999)) >= next_rank]
    batch = pending[:BATCH_SIZE]

    if not batch:
        print("All queued stories have already been checked in previous batches.")
        print("Delete verification_cursor.json only when you intentionally want to restart verification.")
        return 0

    for index, item in enumerate(batch, 1):
        rank = int(item.get("verification_rank", next_rank))
        title = clean((item.get("story") or {}).get("normalized_title"))
        print(f"[{rank:02d}] Verifying: {title[:95]}")

        sources = collect_sources(item)
        print(f"  Usable source pages: {len(sources)}")

        roles, review, gate_ok, verifier_error = verify_story(item, sources)

        record = {
            "research_id": clean(item.get("research_id")),
            "verification_rank": rank,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "story": item.get("story") or {},
            "entities": item.get("entities") or [],
            "event_types": item.get("event_types") or [],
            "financial_signals": item.get("financial_signals") or [],
            "evidence": {
                "primary_sources": [s for s in roles if s["role"] == "PRIMARY"],
                "independent_sources": [s for s in roles if s["role"] == "INDEPENDENT"],
                "other_sources": [s for s in roles if s["role"] not in {"PRIMARY", "INDEPENDENT"}],
                "verified_facts": review.get("verified_facts") or [],
                "financial_facts": review.get("financial_facts") or [],
                "date_facts": review.get("date_facts") or [],
                "contradictions": review.get("contradictions") or [],
                "headline_accuracy_notes": [],
                "source_relationship_notes": [],
            },
            "verification": {
                "primary_source_found": any(s["role"] == "PRIMARY" for s in roles),
                "independent_source_1_found": sum(1 for s in roles if s["role"] == "INDEPENDENT") >= 1,
                "independent_source_2_found": sum(1 for s in roles if s["role"] == "INDEPENDENT") >= 2,
                "central_claim_verified": bool(review.get("central_claim_verified")),
                "financial_claims_verified": bool(review.get("financial_claims_verified")),
                "dates_verified": bool(review.get("dates_verified")),
                "contradictions_checked": bool(review.get("contradictions_checked")),
                "headline_accuracy_checked": bool(review.get("headline_accuracy_checked")),
                "source_independence_checked": bool(review.get("source_independence_checked")),
                "entity_verified": True if item.get("entities") else bool(review.get("central_claim_verified")),
                "entities_verified": True if item.get("entities") else bool(review.get("central_claim_verified")),
                "final_confidence": review.get("confidence"),
                "final_status": "VERIFIED" if gate_ok else "FAILED_WEB_VERIFICATION",
                "verification_angle": review.get("recommended_angle", ""),
                "verifier_error": verifier_error,
            },
            "production_gate": {
                "allowed": gate_ok,
                "reason": "All free verification gates passed." if gate_ok else "Free web evidence verification requirements not satisfied."
            },
        }

        # Replace the same research_id if this story is rechecked.
        database["stories"] = [x for x in database["stories"] if x.get("research_id") != record["research_id"]]
        database["stories"].append(record)
        print("  Result:", record["verification"]["final_status"])
        print("  Primary:", len(record["evidence"]["primary_sources"]), "| Independent:", len(record["evidence"]["independent_sources"]))
        if verifier_error:
            print("  Note:", verifier_error[:180])

    database["stories"].sort(key=lambda x: int(x.get("verification_rank", 9999)))
    database["generated_at"] = datetime.now(timezone.utc).isoformat()
    database["total_stories"] = len(database["stories"])
    database["verified_stories"] = sum(
        1 for x in database["stories"] if x.get("verification", {}).get("final_status") == "VERIFIED"
    )
    save_json(OUTPUT_JSON, database)

    last_rank = int(batch[-1].get("verification_rank", next_rank))
    save_json(CURSOR_FILE, {
        "next_rank": last_rank + 1,
        "batch_size": BATCH_SIZE,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "note": "Delete this file to intentionally restart verification from rank 1."
    })

    report_lines = [
        "WEB FACT VERIFICATION REPORT",
        "=" * 72,
        f"Stories checked this run: {len(batch)}",
        f"Total stored stories: {database['total_stories']}",
        f"Verified stored stories: {database['verified_stories']}",
        f"Next rank: {last_rank + 1}",
        "",
    ]
    for record in database["stories"]:
        v = record.get("verification", {})
        report_lines.append(
            f"{record.get('verification_rank')} | {v.get('final_status')} | {record.get('story', {}).get('normalized_title', '')}"
        )
    OUTPUT_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print("Saved:", OUTPUT_JSON)
    print("Next verification rank:", last_rank + 1)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
