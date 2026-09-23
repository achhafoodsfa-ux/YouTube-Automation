import os
import json

try:
    from config_loader import CONFIG
except ImportError:
    from agent.config_loader import CONFIG
from datetime import datetime

# ============================================================
# AUTONOMOUS YOUTUBE AGENT
# CHANNEL MANAGER v2.0
# ============================================================

CHANNEL_DIR = "research/channel"
CHANNEL_FILE = os.path.join(
    CHANNEL_DIR,
    "channel_identity.json"
)

os.makedirs(CHANNEL_DIR, exist_ok=True)


# ============================================================
# CHANNEL 1 IDENTITY
# ============================================================

channel = {
    "channel_id": CONFIG["channel"].get("channel_id", "CHANNEL_001"),
    "channel_name": "AI & Future Technology",
    "channel_status": CONFIG["channel"].get("status", "ACTIVE"),
    "created_at": datetime.now().isoformat(),
    "channel_identity": {
        "primary_niche": CONFIG["channel"]["primary_niche"],
        "sub_niches": CONFIG["channel"]["sub_niches"],
        "target_country": CONFIG["channel"]["primary_market"],
        "target_language": CONFIG["channel"]["language"],
        "target_audience": "Technology and business interested viewers primarily in the United States",
        "content_style": CONFIG["channel"]["style"],
        "content_format": CONFIG["channel"]["format"]
    },
    "strategy": {
        **CONFIG["channel_guardrails"],
        # Backward-compatible aliases used by the display/reporting section.
        "market_locked": CONFIG["channel_guardrails"].get("primary_market_locked", True),
        "style_locked": CONFIG["channel_guardrails"].get("format_locked", True),
        "allow_major_niche_change": False,
        "new_channel_required_for_different_niche": True
    },
    "topic_rules": {
        "minimum_niche_relevance": CONFIG["topic_selection"]["minimum_niche_relevance"],
        "minimum_audience_relevance": CONFIG["topic_selection"]["minimum_us_relevance"],
        "minimum_opportunity_score": CONFIG["topic_selection"]["minimum_opportunity_score_for_research"],
        "minimum_content_depth": CONFIG["topic_selection"]["minimum_story_depth"],
        "maximum_production_difficulty": 80,
        "allow_sub_niche_topics": True,
        "reject_unrelated_topics": True,
        "reject_low_opportunity_topics": True,
        "reject_high_copyright_risk_topics": True
    },
    "market_strategy": {
        "primary_market": CONFIG["channel"]["primary_market"],
        "secondary_markets": CONFIG["channel"]["secondary_markets"],
        "market_selection_mode": "AUTONOMOUS_WITHIN_CHANNEL",
        "market_can_change": True,
        "primary_market_can_change": False
    },
    "content_strategy": {
        "faceless": True,
        "original_research": True,
        "original_script": True,
        "copyright_safe": True,
        "fact_check_required": True,
        "visual_relevance_required": True,
        "short_shots_preferred": True,
        "shot_duration_seconds": CONFIG["content_production"]["shot_duration_seconds"],
        "video_length_minutes": CONFIG["content_production"]["video_length_minutes"]
    },
    "approved_topic_categories": CONFIG["channel"]["sub_niches"],
    "blocked_topic_categories": [
        "Celebrity Gossip","General Entertainment","Sports","Unrelated Politics",
        "General Cooking","Random Gaming","Unrelated Travel","Unrelated News",
        "Adult Content","Copyrighted Reuploads"
    ],
    "performance_learning": {
        "enabled": True,
        "learning_mode": "CONTINUOUS",
        "track": ["views","click_through_rate","average_view_duration","audience_retention",
                  "watch_time","likes","comments","shares","subscribers_gained",
                  "impressions","returning_viewers"],
        "use_performance_for_future_topics": True,
        "use_performance_for_title_strategy": True,
        "use_performance_for_thumbnail_strategy": True,
        "use_performance_for_content_strategy": True
    },
    "channel_history": {
        "videos_published": 0,
        "topics_used": [],
        "successful_topics": [],
        "weak_topics": [],
        "rejected_topics": [],
        "best_performing_topic": None,
        "best_performing_video": None
    },
    "new_channel_opportunities": {
        "enabled": True,
        "detect_other_profitable_niches": True,
        "never_switch_current_channel_automatically": True,
        "create_new_channel_recommendation": True
    }
}


# ============================================================
# SAVE CHANNEL IDENTITY
# ============================================================

with open(
    CHANNEL_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        channel,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# DISPLAY
# ============================================================

print("=" * 70)
print("              CHANNEL MANAGER v2.0")
print("=" * 70)

print()

print("CHANNEL 1 INITIALIZED")
print("-" * 40)

print(
    "Primary Niche:",
    channel["channel_identity"]["primary_niche"]
)

print(
    "Target Market:",
    channel["channel_identity"]["target_country"]
)

print(
    "Language:",
    channel["channel_identity"]["target_language"]
)

print(
    "Content Style:",
    channel["channel_identity"]["content_style"]
)

print()

print("CHANNEL LOCKS")
print("-" * 40)

print(
    "Niche Locked:",
    channel["strategy"]["niche_locked"]
)

print(
    "Market Locked:",
    channel["strategy"]["market_locked"]
)

print(
    "Language Locked:",
    channel["strategy"]["language_locked"]
)

print(
    "Style Locked:",
    channel["strategy"]["style_locked"]
)

print()

print("SUB-NICHES")
print("-" * 40)

for sub_niche in channel[
    "channel_identity"
]["sub_niches"]:

    print("•", sub_niche)

print()

print("NEW CHANNEL RULE")
print("-" * 40)

print(
    "Different niche → New channel required"
)

print()

print("Saved at:")
print(CHANNEL_FILE)

print("=" * 70)