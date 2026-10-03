from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

try:
    from ddgs import DDGS
    DDGS_PACKAGE = "ddgs"
except ImportError:
    try:
        from duckduckgo_search import DDGS
        DDGS_PACKAGE = "duckduckgo_search"
    except ImportError:
        DDGS = None
        DDGS_PACKAGE = ""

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
VERIFICATION_ENGINE_VERSION = "4.2.0"

OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "240"))

BATCH_SIZE = 5
MAX_SEARCH_QUERIES_PER_STORY = 12
MAX_RESULTS_PER_QUERY = 6
MAX_SOURCES_PER_STORY = 14
TARGETED_INDEPENDENT_DOMAINS = [
    "reuters.com", "apnews.com", "cnbc.com", "techcrunch.com",
    "theverge.com", "wired.com", "forbes.com", "fortune.com"
]
PAGE_TIMEOUT = 15

SEARCH_ENGINE_DOMAINS = {
    "google.com", "google.co.uk", "news.google.com", "bing.com",
    "search.yahoo.com", "yahoo.com", "duckduckgo.com"
}

TRUSTED_INDEPENDENT = {
    "reuters.com", "apnews.com", "bloomberg.com", "cnbc.com",
    "ft.com", "wsj.com", "techcrunch.com", "theverge.com",
    "wired.com", "nytimes.com", "bbc.com", "forbes.com", "fortune.com",
    "fastcompany.com", "businessinsider.com", "venturebeat.com",
    "siliconangle.com", "entrepreneur.com", "inc.com", "axios.com",
    "sifted.eu", "tech.eu", "eu-startups.com", "crunchbase.com",
    "pitchbook.com", "geekwire.com", "technologyreview.com", "zdnet.com",
    "arstechnica.com", "theregister.com"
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


def extract_published_at(soup):
    candidates = []
    selectors = [
        ("meta", {"property": "article:published_time"}),
        ("meta", {"property": "og:published_time"}),
        ("meta", {"name": "date"}),
        ("meta", {"name": "publish_date"}),
        ("meta", {"name": "pubdate"}),
        ("meta", {"itemprop": "datePublished"}),
        ("time", {"itemprop": "datePublished"}),
    ]
    for tag_name, attrs in selectors:
        for node in soup.find_all(tag_name, attrs=attrs):
            value = clean(node.get("content") or node.get("datetime") or node.get_text(" ", strip=True))
            if value:
                candidates.append(value)

    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                for key in ("datePublished", "uploadDate"):
                    value = clean(item.get(key))
                    if value:
                        candidates.append(value)
                for key in ("@graph", "mainEntity", "itemListElement"):
                    value = item.get(key)
                    if value:
                        stack.append(value)

    for value in candidates:
        # Keep only a plausible ISO/RFC-like date token.
        if re.search(r"\\b20\\d{2}[-/]\\d{1,2}[-/]\\d{1,2}\\b", value) or re.search(r"\\b20\\d{2}-\\d{2}-\\d{2}T", value):
            return value
    return candidates[0] if candidates else ""


def source_relevance_score(source, item):
    title = clean((item.get("story") or {}).get("normalized_title"))
    title_tokens = relevant_tokens(title)
    source_tokens = relevant_tokens(source.get("title", "") + " " + source.get("text", "")[:7000])
    overlap = len(title_tokens & source_tokens)
    trusted = 1 if source.get("domain") in TRUSTED_INDEPENDENT else 0
    page = 1 if source.get("access") == "page" else 0
    dated = 1 if source.get("published_at") else 0
    return (trusted * 30) + (page * 15) + (dated * 5) + min(overlap, 12) * 4


def rank_sources(sources, item):
    ranked = sorted(sources, key=lambda s: source_relevance_score(s, item), reverse=True)
    selected = []
    domain_counts = {}
    # Prefer domain diversity; at most 2 pages per domain.
    for source in ranked:
        d = source.get("domain", "")
        if domain_counts.get(d, 0) >= 2:
            continue
        selected.append(source)
        domain_counts[d] = domain_counts.get(d, 0) + 1
        if len(selected) >= MAX_SOURCES_PER_STORY:
            break
    return selected

def relevant_tokens(text):
    stop = {
        "the","and","for","with","from","that","this","are","was","were","has","have",
        "into","about","after","new","how","why","what","you","your","its","will",
        "can","more","than","over","their","they","says","said","business",
        "company","companies","startup","startups"
    }
    return {
        token for token in re.findall(r"[a-z0-9]+", clean(text).lower())
        if len(token) >= 4 and token not in stop
    }

def decode_search_url(url):
    url = unescape(clean(url))
    if url.startswith("//"):
        url = "https:" + url
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        params = parse_qs(parsed.query)
        uddg = params.get("uddg", [""])[0]
        if uddg:
            return unquote(uddg)
    return url

def search_duckduckgo(query):
    results = []

    # Preferred: maintained DuckDuckGo Python client, which returns direct
    # publisher URLs instead of HTML redirect wrappers.
    if DDGS is not None:
        try:
            with DDGS() as ddgs:
                try:
                    rows = ddgs.text(
                        query,
                        region="us-en",
                        safesearch="moderate",
                        max_results=MAX_RESULTS_PER_QUERY,
                    )
                except TypeError:
                    rows = ddgs.text(
                        query,
                        region="us-en",
                        max_results=MAX_RESULTS_PER_QUERY,
                    )
                for row in rows or []:
                    href = clean(row.get("href") or row.get("url"))
                    title = clean(row.get("title"))
                    snippet = clean(row.get("body") or row.get("snippet"))
                    if href and title:
                        results.append({
                            "url": href,
                            "title": title,
                            "snippet": snippet,
                            "search_engine": "DuckDuckGo",
                        })
                if results:
                    return results
        except Exception as exc:
            print(f"  DuckDuckGo client failed: {exc}")

    # Fallback to the HTML endpoint.
    endpoint = "https://html.duckduckgo.com/html/"
    try:
        response = requests.get(
            endpoint,
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=PAGE_TIMEOUT,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for anchor in soup.select("a.result__a")[:MAX_RESULTS_PER_QUERY]:
            href = decode_search_url(anchor.get("href", ""))
            title = clean(anchor.get_text(" ", strip=True))
            parent = anchor.find_parent("div", class_="result")
            snippet_node = parent.select_one(".result__snippet") if parent else None
            snippet = clean(snippet_node.get_text(" ", strip=True)) if snippet_node else ""
            if href and title:
                results.append({
                    "url": href,
                    "title": title,
                    "snippet": snippet,
                    "search_engine": "DuckDuckGo HTML",
                })
        return results
    except Exception as exc:
        print(f"  DuckDuckGo HTML fallback failed: {exc}")
        return []



def google_news_search(query):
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
        results = []
        for entry in feed.entries[:MAX_RESULTS_PER_QUERY]:
            results.append({
                "url": clean(getattr(entry, "link", "")),
                "title": clean(getattr(entry, "title", "")),
                "snippet": clean(getattr(entry, "summary", "")),
                "search_engine": "Google News RSS",
            })
        return results
    except Exception as exc:
        print(f"  Google News search failed: {exc}")
        return []

def resolve_url(url):
    url = decode_search_url(url)
    if not url:
        return ""
    # Direct links returned by DDG are already publisher URLs.
    if domain(url) not in SEARCH_ENGINE_DOMAINS:
        return url.split("#")[0]
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
        )
        final_url = decode_search_url(response.url or url)
        if domain(final_url) in SEARCH_ENGINE_DOMAINS:
            return ""
        return final_url.split("#")[0]
    except Exception:
        return ""

def fetch_page(url, fallback_title="", fallback_snippet=""):
    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/153 Safari/537.36"
                )
            },
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
        )
        final_url = response.url or url
        status = response.status_code

        soup = BeautifulSoup(response.text or "", "html.parser")

        canonical = soup.find("link", rel="canonical")
        canonical_url = clean(canonical.get("href")) if canonical else final_url

        title = ""
        og_title = soup.find("meta", property="og:title")
        if og_title:
            title = clean(og_title.get("content"))
        if not title and soup.title:
            title = clean(soup.title.get_text(" ", strip=True))
        title = title or fallback_title

        description = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            description = clean(meta_desc.get("content"))
        published_at = extract_published_at(soup)

        article = soup.find("article")
        root = article if article else soup
        paragraphs = [
            clean(p.get_text(" ", strip=True))
            for p in root.find_all("p")
        ]
        text_parts = [x for x in paragraphs if len(x) >= 35]
        text = " ".join(text_parts[:100])

        if len(text) < 300:
            text = " ".join(x for x in [description, fallback_snippet] if x)

        if len(text) < 120 and status >= 400:
            return None

        return {
            "url": canonical_url or final_url,
            "domain": domain(canonical_url or final_url),
            "title": title,
            "text": text[:14000],
            "access": "page" if len(text) >= 300 else "search_snippet",
            "status_code": status,
            "published_at": published_at,
        }
    except Exception:
        if fallback_title or fallback_snippet:
            return {
                "url": url,
                "domain": domain(url),
                "title": fallback_title,
                "text": fallback_snippet[:4000],
                "access": "search_snippet",
                "status_code": 0,
                "published_at": "",
            }
        return None

def clean_search_title(title):
    title = clean(title)
    known_publishers = [
        "Fast Company", "Business Insider", "The Business Times",
        "Yahoo Finance", "CNBC", "TechCrunch", "The Verge",
        "SiliconANGLE", "Fortune", "Forbes", "LinkedIn", "PR Newswire",
        "Business Wire", "Financial Times", "Wall Street Journal",
    ]
    lowered = title.lower()
    for publisher in known_publishers:
        suffix = " - " + publisher.lower()
        if lowered.endswith(suffix):
            title = title[:-(len(suffix))].strip()
            break
    return title

def build_queries(item):
    story_title = clean_search_title(
        (item.get("story") or {}).get("normalized_title")
    )
    entities = item.get("entities") or []
    existing = item.get("search_plan", {}).get("queries") or []
    origin_domain = infer_origin_domain(item)

    candidates = []
    if story_title:
        # Start with the original publisher (when known), entity/official
        # searches, then independent corroboration. This avoids spending the
        # whole query budget on secondary-source searches.
        candidates.append(f'"{story_title}"')

        if origin_domain:
            candidates.append(f'{story_title} site:{origin_domain}')

        for entity in entities[:2]:
            entity = clean(entity)
            if entity:
                candidates.append(f'"{entity}" official announcement')
                candidates.append(f'"{entity}" official funding launch')
        
        candidates.extend([
            f'{story_title} site:reuters.com',
            f'{story_title} site:apnews.com',
            f'{story_title} site:cnbc.com',
            f'{story_title} site:techcrunch.com',
            f'{story_title} site:theverge.com',
        ])

    candidates.extend(existing)

    seen = set()
    queries = []
    for query in candidates:
        query = clean(query)
        if query and query.lower() not in seen:
            seen.add(query.lower())
            queries.append(query)

    return queries[:MAX_SEARCH_QUERIES_PER_STORY]
def infer_origin_domain(item):
    news_title = clean((item.get("story") or {}).get("news_title"))
    publishers = {
        "Crunchbase News": "crunchbase.com",
        "Crunch": "crunchbase.com",
        "Yahoo Finance": "finance.yahoo.com",
        "TechCrunch": "techcrunch.com",
        "The Verge": "theverge.com",
        "CNBC": "cnbc.com",
        "Reuters": "reuters.com",
        "Business Insider": "businessinsider.com",
        "Forbes": "forbes.com",
        "Fortune": "fortune.com",
        "Fast Company": "fastcompany.com",
        "Wired": "wired.com",
        "McKinsey & Company": "mckinsey.com",
        "Tech In Africa": "techinafrica.com",
        "BusinessWire": "businesswire.com",
        "businesswire.com": "businesswire.com",
        "Bloomberg.com": "bloomberg.com",
        "Bloomberg": "bloomberg.com",
        "Financial Times": "ft.com",
        "Wall Street Journal": "wsj.com",
        "Associated Press": "apnews.com",
        "Tech Funding News": "techfundingnews.com",
        "Gadget Review": "gadgetreview.com",
        "LinkedIn": "linkedin.com",
        "Harvard Business Review": "hbr.org",
        "AGBI": "agbi.com",
        "Arabian Gulf Business Insight": "agbi.com",
        "Mexico Business News": "mexicobusiness.news",
        "SiliconANGLE": "siliconangle.com",
        "Silicon Angle": "siliconangle.com",
    }
    lowered = news_title.lower()
    for publisher, publisher_domain in publishers.items():
        if publisher.lower() in lowered:
            return publisher_domain
    return ""
def official_domains_for_entities(entities):
    out = set()
    for entity in entities:
        key = clean(entity).lower().replace(" ", "")
        for known, domains in OFFICIAL_DOMAINS.items():
            if known in key or key in known:
                out.update(domains)
    return out

def classify_role(source_domain, source_title, entities, origin_domain=""):
    if source_domain in SEARCH_ENGINE_DOMAINS:
        return "SEARCH"

    if origin_domain and source_domain == origin_domain:
        return "PRIMARY"

    official = official_domains_for_entities(entities)
    if source_domain in official or any(source_domain.endswith("." + d) for d in official):
        return "PRIMARY"

    # Any distinct, successfully fetched publisher page can serve as an
    # independent corroborating source. Trusted publishers remain preferred,
    # but the gate should not fail solely because DDG returned another credible
    # technology/business publication.
    if source_domain != origin_domain and source_domain not in SEARCH_ENGINE_DOMAINS:
        return "INDEPENDENT"

    return "OTHER"
def collect_sources(item):
    entities = item.get("entities") or {}
    if not isinstance(entities, list):
        entities = []

    queries = build_queries(item)
    candidates = {}
    title = clean((item.get("story") or {}).get("normalized_title"))

    # Prefer direct web-search results because Google News RSS commonly
    # returns news.google.com wrapper URLs that cannot always be resolved
    # from a local HTTP client.
    for query in queries:
        print(f"  Search: {query[:110]}")
        results = search_duckduckgo(query)

        # Supplement with Google News RSS, but never depend on it alone.
        if len(results) < 3:
            results.extend(google_news_search(query)[:3])

        for result in results:
            raw_url = clean(result.get("url"))
            resolved = resolve_url(raw_url)
            if not resolved:
                continue

            d = domain(resolved)
            if not d or d in SEARCH_ENGINE_DOMAINS:
                continue

            key = resolved.split("?")[0].rstrip("/")
            if key in candidates:
                continue

            page = fetch_page(
                resolved,
                fallback_title=clean(result.get("title")) or title,
                fallback_snippet=clean(result.get("snippet")),
            )
            if not page:
                continue

            page["search_query"] = query
            candidates[key] = page

        time.sleep(0.4)

    return rank_sources(list(candidates.values()), item)

def compact_sources(sources):
    # Give the local verifier a larger, diverse evidence window.
    selected = sources[:6]
    return [
        {
            "id": index,
            "domain": source["domain"],
            "title": source["title"],
            "url": source["url"],
            "access": source.get("access", "page"),
            "published_at": source.get("published_at", ""),
            "role": source.get("role", ""),
            "text": source["text"][:1100],
        }
        for index, source in enumerate(selected, 1)
    ]
def ollama_verify(item, sources):
    title = clean((item.get("story") or {}).get("normalized_title"))
    event_types = item.get("event_types") or []

    prompt = f"""You are a strict fact-checker for a US-focused AI & Future Technology channel.

Use ONLY the source excerpts supplied below. Do not use outside knowledge. Do not invent URLs.

STORY:
{title}

EVENT TYPES:
{json.dumps(event_types)}

SOURCE EXCERPTS:
{json.dumps(compact_sources(sources), indent=2, ensure_ascii=False)}

Return JSON only:
{{
  "central_claim_verified": true,
  "entity_verified": true,
  "dates_verified": true,
  "headline_accuracy_checked": true,
  "source_independence_checked": true,
  "contradictions_checked": true,
  "financial_claims_verified": true,
  "verified_facts": ["short, specific fact supported directly by the provided evidence"],
  "financial_facts": [],
  "date_facts": [],
  "contradictions": [],
  "recommended_angle": "one sentence",
  "confidence": 0
}}

Rules:
- Be conservative.
- A fact must be directly supported by the supplied excerpts.
- Prefer facts confirmed by multiple independent domains; a fact may also be supported by a strong primary source when it is not independently repeated.
- Return as many distinct supported facts as the evidence clearly permits (normally 5-10 for a substantial story).
- Put conflicting figures, dates, or descriptions in contradictions.
- For dates, distinguish event date from article publication date. Publication dates are context only unless the excerpt clearly states the event date.
- For entity verification, confirm the named company/person/organization matches the evidence.
- If evidence is insufficient, set the relevant boolean to false.
- Search-result snippets are weaker than full article text.
- Do not mark PASS/FAIL; the program applies the gate.
"""

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_ctx": 3072,
            "num_predict": 450,
        },
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=OLLAMA_TIMEOUT,
    )
    response.raise_for_status()
    raw = response.json().get("response", "")
    return json.loads(raw)

def deterministic_review(item, sources):
    title_tokens = relevant_tokens((item.get("story") or {}).get("normalized_title", ""))
    scored = []

    for source in sources:
        source_tokens = relevant_tokens(
            source.get("title", "") + " " + source.get("text", "")[:5000]
        )
        overlap = len(title_tokens & source_tokens)
        if overlap >= 3:
            scored.append(source)

    domains = {s["domain"] for s in scored}
    return {
        "central_claim_verified": False,
        "dates_verified": False,
        "headline_accuracy_checked": False,
        "source_independence_checked": len(domains) >= 2,
        "contradictions_checked": True,
        "financial_claims_verified": False,
        "verified_facts": [],
        "financial_facts": [],
        "date_facts": [],
        "contradictions": [],
        "recommended_angle": "",
        "confidence": 10 if len(scored) >= 2 else 0,
    }

def verify_story(item, sources):
    entities = item.get("entities") or []
    origin_domain = infer_origin_domain(item)
    roles = [
        {**source, "role": classify_role(
            source["domain"], source["title"], entities, origin_domain
        )}
        for source in sources
    ]

    primary = [s for s in roles if s["role"] == "PRIMARY"]
    independent = [s for s in roles if s["role"] == "INDEPENDENT"]
    usable_independent_domains = {s["domain"] for s in independent}

    minimum_primary = int(CONFIG["verification"]["minimum_primary_sources"])
    minimum_independent = int(CONFIG["verification"]["minimum_independent_sources"])
    minimum_long_form_facts = int(CONFIG["content_production"].get("minimum_verified_facts_for_long_form", 5))

    # Trend/list stories may not have a single official announcement.
    entities = item.get("entities") or []
    event_types = {clean(x).lower() for x in (item.get("event_types") or [])}
    primary_required = bool(entities) or bool(
        event_types & {
            "funding", "acquisition", "launch", "product_launch",
            "partnership", "earnings", "revenue", "investment",
            "layoffs", "merger", "announcement"
        }
    )

    source_gate_ready = (
        len(independent) >= minimum_independent
        and len(usable_independent_domains) >= int(
            CONFIG["verification"]["minimum_unique_independent_domains"]
        )
        and (not primary_required or len(primary) >= minimum_primary)
    )

    if source_gate_ready:
        prioritized = primary[:1] + independent[:5]
        try:
            review = ollama_verify(item, prioritized)
            verifier_error = ""
        except Exception as exc:
            print(f"  Local Ollama verification unavailable: {exc}")
            review = deterministic_review(item, prioritized)
            verifier_error = str(exc)
    else:
        review = deterministic_review(item, roles)
        verifier_error = "Source gate not met; local LLM skipped."

    facts = [clean(x) for x in review.get("verified_facts", []) if clean(x)]
    contradictions = [clean(x) for x in review.get("contradictions", []) if clean(x)]

    gate_ok = (
        (not primary_required or len(primary) >= int(CONFIG["verification"]["minimum_primary_sources"]))
        and len(independent) >= int(CONFIG["verification"]["minimum_independent_sources"])
        and len(usable_independent_domains) >= int(CONFIG["verification"]["minimum_unique_independent_domains"])
        and len(facts) >= minimum_long_form_facts
        and review.get("central_claim_verified") is True
        and (not entities or review.get("entity_verified") is True)
        and review.get("dates_verified") is True
        and review.get("headline_accuracy_checked") is True
        and review.get("source_independence_checked") is True
        and review.get("contradictions_checked") is True
        and (not (event_types & {"funding", "valuation", "investment", "earnings", "revenue", "business_strategy"}) or review.get("financial_claims_verified") is True)
        and not contradictions
    )

    return roles, review, gate_ok, verifier_error

def load_or_create_database():
    if OUTPUT_JSON.exists():
        data = load_json(OUTPUT_JSON, {})
        if isinstance(data, dict) and isinstance(data.get("stories"), list):
            return data

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": f"Free Web Fact Verification Engine {VERIFICATION_ENGINE_VERSION}",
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
        "engine_version": VERIFICATION_ENGINE_VERSION,
    }

def ollama_is_online():
    try:
        response = requests.get(
            OLLAMA_URL.replace("/api/generate", "/api/tags"),
            timeout=10,
        )
        return response.ok
    except Exception:
        return False

def main():
    print("=" * 72)
    print("WEB FACT VERIFICATION ENGINE v4.0 — FREE WEB + LOCAL OLLAMA")
    print("=" * 72)

    if not INPUT_FILE.exists():
        print("ERROR: Verification queue missing:", INPUT_FILE)
        return 1

    if not ollama_is_online():
        print("WARNING: Ollama is not reachable. Stories will remain unverified.")

    if DDGS is None:
        print("ERROR: No DuckDuckGo search client is installed.")
        print("Install once with: .\\.venv\\Scripts\\python.exe -m pip install -U ddgs")
        return 1

    try:
        test_results = search_duckduckgo("OpenAI AI technology")
        if not test_results:
            test_results = google_news_search("OpenAI AI technology")
    except Exception as exc:
        print("ERROR: web search preflight failed:", exc)
        return 1

    print("Web search client:", DDGS_PACKAGE or "none")
    print("Web search preflight results:", len(test_results))
    if not test_results:
        print("ERROR: Free web search returned no usable results from DuckDuckGo or Google News.")
        print("The verifier will not consume a verification batch until web search works.")
        return 1

    queue = load_json(INPUT_FILE, {}).get("research_queue", [])
    if not queue:
        print("ERROR: No research dossiers available.")
        return 1

    database = load_or_create_database()
    cursor_data = load_json(CURSOR_FILE, {"next_rank": 1})

    # Verification rules are code, so a verifier upgrade must re-check the
    # existing batch instead of silently inheriting old failures.
    if cursor_data.get("engine_version") != VERIFICATION_ENGINE_VERSION:
        print(
            "Verification engine changed "
            f"({cursor_data.get('engine_version', 'unknown')} -> {VERIFICATION_ENGINE_VERSION}); "
            "resetting cursor to rank 1."
        )
        next_rank = 1
    else:
        try:
            next_rank = int(cursor_data.get("next_rank", 1))
        except (TypeError, ValueError):
            next_rank = 1

    ordered = sorted(
        queue,
        key=lambda x: int(x.get("verification_rank", 9999))
    )
    pending = [
        x for x in ordered
        if int(x.get("verification_rank", 9999)) >= next_rank
    ]
    batch = pending[:BATCH_SIZE]

    if not batch:
        print("All queued stories have already been checked.")
        print("Delete verification_cursor.json only if you intentionally want to restart verification.")
        return 0

    for item in batch:
        rank = int(item.get("verification_rank", next_rank))
        title = clean((item.get("story") or {}).get("normalized_title"))
        print(f"[{rank:02d}] Verifying: {title[:95]}")

        sources = collect_sources(item)
        print(f"  Usable source pages: {len(sources)}")

        entities = item.get("entities") or []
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
                "entity_verified": bool(review.get("entity_verified")) if entities else bool(review.get("central_claim_verified")),
                "entities_verified": bool(review.get("entity_verified")) if entities else bool(review.get("central_claim_verified")),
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

        database["stories"] = [
            x for x in database["stories"]
            if x.get("research_id") != record["research_id"]
        ]
        database["stories"].append(record)

        print("  Result:", record["verification"]["final_status"])
        print(
            "  Primary:", len(record["evidence"]["primary_sources"]),
            "| Independent:", len(record["evidence"]["independent_sources"]),
        )
        if verifier_error:
            print("  Note:", verifier_error[:220])

    database["stories"].sort(key=lambda x: int(x.get("verification_rank", 9999)))
    database["generated_at"] = datetime.now(timezone.utc).isoformat()
    database["engine"] = f"Free Web Fact Verification Engine {VERIFICATION_ENGINE_VERSION}"
    database["engine_version"] = VERIFICATION_ENGINE_VERSION
    database["total_stories"] = len(database["stories"])
    database["verified_stories"] = sum(
        1 for x in database["stories"]
        if x.get("verification", {}).get("final_status") == "VERIFIED"
    )
    save_json(OUTPUT_JSON, database)

    last_rank = int(batch[-1].get("verification_rank", next_rank))
    save_json(CURSOR_FILE, {
        "engine_version": VERIFICATION_ENGINE_VERSION,
        "next_rank": last_rank + 1,
        "batch_size": BATCH_SIZE,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "note": "Delete this file to intentionally restart verification from rank 1."
    })

    report_lines = [
        "WEB FACT VERIFICATION REPORT",
        "=" * 72,
        f"Stories checked this run: {len(batch)}",
        f"Minimum verified facts for long-form: {int(CONFIG['content_production'].get('minimum_verified_facts_for_long_form', 5))}",
        f"Total stored stories: {database['total_stories']}",
        f"Verified stored stories: {database['verified_stories']}",
        f"Next rank: {last_rank + 1}",
        "",
    ]
    for record in database["stories"]:
        v = record.get("verification", {})
        report_lines.append(
            f"{record.get('verification_rank')} | {v.get('final_status')} | "
            f"{record.get('story', {}).get('normalized_title', '')}"
        )

    OUTPUT_REPORT.write_text(
        "\n".join(report_lines) + "\n",
        encoding="utf-8",
    )

    print("Saved:", OUTPUT_JSON)
    print("Next verification rank:", last_rank + 1)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
