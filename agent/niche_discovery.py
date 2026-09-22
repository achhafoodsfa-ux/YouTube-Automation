import os
import json
import re
import requests
from datetime import datetime

# ============================================================
# AUTONOMOUS YOUTUBE AGENT
# NICHE DISCOVERY ENGINE v1.0
# ============================================================

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2"

OUTPUT_DIR = "research/niches"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "niche_opportunities.json"
)


# ============================================================
# ASK LOCAL AI
# ============================================================

def ask_ollama(prompt):

    try:

        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False
            },
            timeout=240
        )

        response.raise_for_status()

        data = response.json()

        return data.get("response", "").strip()

    except Exception as e:

        print("\nOllama Error:")
        print(e)

        return ""


# ============================================================
# CLEAN JSON RESPONSE
# ============================================================

def clean_json(text):

    text = text.strip()

    text = re.sub(
        r"```json",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(
        r"```",
        "",
        text
    )

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:

        raise ValueError(
            "AI did not return valid JSON."
        )

    return text[start:end + 1]


# ============================================================
# START
# ============================================================

print("=" * 70)
print("          AUTONOMOUS NICHE DISCOVERY ENGINE")
print("=" * 70)

print("\nThe agent will discover niches automatically.")
print("You do NOT need to select a niche.")
print("\nAnalyzing potential YouTube business opportunities...")
print("Please wait...\n")


# ============================================================
# AI NICHE DISCOVERY
# ============================================================

prompt = """
You are the strategic intelligence brain of an autonomous
YouTube automation business.

The business owner does NOT know which niche to choose.

Your job is to discover YouTube niches that have strong potential
for building a profitable faceless channel.

The channel should be suitable for:

- Long-form YouTube videos
- Faceless production
- AI-assisted production
- Original research
- Documentary/explainer content
- Repeatable content
- Multiple videos every week
- Strong audience demand
- Strong commercial potential
- Valuable international audiences
- Long-term channel growth

Do NOT simply choose the most popular niches.

Look for a balance between:

1. Audience demand
2. Demand growth
3. Commercial value
4. Audience purchasing power
5. Advertiser attractiveness
6. YouTube suitability
7. Content depth
8. Number of possible future topics
9. Evergreen potential
10. Trending potential
11. Competition
12. Content gaps
13. Faceless production suitability
14. Copyright safety
15. Production difficulty
16. Scalability
17. Channel growth potential

Possible categories include:

AI
Technology
Business
Finance
Economics
Software
Careers
Education
Science
History
Luxury
Consumer products
Productivity
Entrepreneurship
Real estate
Automotive
Personal development
Industry analysis
Space
Engineering
Manufacturing
E-commerce
Cybersecurity
Future technology

But do NOT restrict yourself to this list.

Discover other niches if they appear promising.

IMPORTANT:

We are building a BUSINESS.

The objective is to identify niches where a new faceless
YouTube channel has a realistic opportunity to attract valuable
viewers and generate revenue over time.

Do NOT promise income.

Do NOT invent exact RPM or CPM figures.

Use relative scores from 0 to 100.

Competition score:
Higher = MORE competition.

Opportunity score:
Higher = BETTER opportunity.

Return exactly 15 niche opportunities.

Return ONLY valid JSON.

Required structure:

{
    "analysis_date": "",
    "business_objective": "",
    "niches": [
        {
            "rank": 1,
            "niche": "",
            "description": "",
            "primary_audience": "",
            "best_content_style": "",

            "demand_score": 0,
            "growth_score": 0,
            "commercial_value_score": 0,
            "audience_value_score": 0,
            "content_depth_score": 0,
            "evergreen_score": 0,
            "trend_potential_score": 0,
            "competition_score": 0,
            "content_gap_score": 0,
            "faceless_score": 0,
            "copyright_safety_score": 0,
            "production_difficulty_score": 0,
            "scalability_score": 0,

            "overall_opportunity_score": 0,

            "reason": "",

            "possible_video_angles": [
                "",
                "",
                ""
            ]
        }
    ]
}

SCORING RULES:

All scores must be between 0 and 100.

Do not give every niche similar scores.

Create meaningful differences between opportunities.

Reward:

- High demand
- High growth
- High commercial value
- Valuable audiences
- Strong content depth
- Evergreen potential
- Trend potential
- Content gaps
- Faceless suitability
- Copyright safety
- Scalability

Penalize:

- Extremely high competition
- Very difficult production
- Heavy dependence on copyrighted material

Return ONLY JSON.
"""


# ============================================================
# RUN AI
# ============================================================

result = ask_ollama(prompt)


if not result:

    print("\nNo response received from Ollama.")
    print("Make sure Ollama is running.")

    exit()


# ============================================================
# PARSE RESPONSE
# ============================================================

try:

    data = json.loads(
        clean_json(result)
    )

except Exception as e:

    print("\nJSON processing failed:")
    print(e)

    print("\nAI response:")
    print(result[:5000])

    exit()


# ============================================================
# GET NICHES
# ============================================================

niches = data.get(
    "niches",
    []
)


if not niches:

    print("\nNo niche opportunities found.")

    exit()


# ============================================================
# SORT BY OPPORTUNITY
# ============================================================

niches = sorted(
    niches,
    key=lambda x: x.get(
        "overall_opportunity_score",
        0
    ),
    reverse=True
)


# ============================================================
# RE-RANK
# ============================================================

for index, niche in enumerate(
    niches,
    start=1
):

    niche["rank"] = index


data["niches"] = niches


# ============================================================
# SAVE REPORT
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)

data["analysis_date"] = datetime.now().isoformat()

data["engine"] = (
    "Autonomous Niche Discovery Engine v1.0"
)


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        data,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# DISPLAY RESULTS
# ============================================================

print("=" * 70)
print("                 NICHE OPPORTUNITIES")
print("=" * 70)


for niche in niches:

    print(
        f"\n{niche['rank']:02d}. "
        f"{niche['niche']}"
    )

    print(
        f"    Opportunity     : "
        f"{niche['overall_opportunity_score']}/100"
    )

    print(
        f"    Demand          : "
        f"{niche['demand_score']}/100"
    )

    print(
        f"    Growth          : "
        f"{niche['growth_score']}/100"
    )

    print(
        f"    Commercial Value: "
        f"{niche['commercial_value_score']}/100"
    )

    print(
        f"    Audience Value  : "
        f"{niche['audience_value_score']}/100"
    )

    print(
        f"    Competition     : "
        f"{niche['competition_score']}/100"
    )

    print(
        f"    Content Gap     : "
        f"{niche['content_gap_score']}/100"
    )

    print(
        f"    Faceless Fit    : "
        f"{niche['faceless_score']}/100"
    )

    print(
        f"    Scalability     : "
        f"{niche['scalability_score']}/100"
    )


# ============================================================
# BEST NICHE
# ============================================================

best = niches[0]


print("\n")
print("=" * 70)
print("                  AGENT RECOMMENDATION")
print("=" * 70)

print("\nBEST NICHE:")
print(
    best["niche"]
)

print("\nOPPORTUNITY SCORE:")
print(
    f"{best['overall_opportunity_score']}/100"
)

print("\nPRIMARY AUDIENCE:")
print(
    best["primary_audience"]
)

print("\nCONTENT STYLE:")
print(
    best["best_content_style"]
)

print("\nWHY:")
print(
    best["reason"]
)

print("\nPOSSIBLE VIDEO ANGLES:")

for angle in best.get(
    "possible_video_angles",
    []
):

    print(
        f"  • {angle}"
    )


print("\n")
print("=" * 70)
print("NICHE DISCOVERY COMPLETE")
print("=" * 70)

print("\nReport saved at:")
print(
    OUTPUT_FILE
)

print("\nNOTE:")
print(
    "This is the preliminary AI discovery layer."
)

print(
    "Live Google Trends, YouTube demand, market data and"
)

print(
    "competition signals will be connected in later modules."
)

print("=" * 70)