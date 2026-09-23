import os
import json
import subprocess
import re
import statistics
import sys
from datetime import datetime, timezone

# ============================================================
# YOUTUBE AUTOMATION AGENT
# YOUTUBE COMPETITION ENGINE v2.0
# ============================================================

INPUT_FILE = (
    "research/topic_memory/"
    "topic_memory_filtered_candidates.json"
)

OUTPUT_DIR = "research/youtube_competition"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "youtube_competition_results_v2.json"
)

REPORT_FILE = os.path.join(
    OUTPUT_DIR,
    "youtube_competition_report_v2.txt"
)

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# SETTINGS
# ============================================================

MAX_TOPICS = 40

RESULTS_PER_TOPIC = 15

SEARCH_TIMEOUT = 90

# Always run yt-dlp through the exact Python interpreter executing this script.
# This avoids PATH/venv differences on Windows.
YTDLP_COMMAND = [sys.executable, "-m", "yt_dlp"]


# ============================================================
# LOAD TOPIC SIGNALS
# ============================================================

if not os.path.exists(INPUT_FILE):

    print("=" * 70)
    print("ERROR")
    print("=" * 70)

    print()
    print("Input file not found:")
    print(INPUT_FILE)

    print()
    print(
        "Run first:"
    )

    print(
        "python agent\\topic_memory_engine.py"
    )

    raise SystemExit


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as file:

    data = json.load(file)


topics = data.get(
    "topics",
    []
)


topics = topics[:MAX_TOPICS]


# ============================================================
# DISPLAY
# ============================================================

print("=" * 70)
print("        YOUTUBE COMPETITION ENGINE v2.0")
print("=" * 70)

print()

print(
    "Candidate topics:",
    len(topics)
)

print(
    "YouTube results/topic:",
    RESULTS_PER_TOPIC
)

print()

print(
    "This version uses measurable YouTube signals."
)

print()


# ============================================================
# NUMBER HELPERS
# ============================================================

def safe_int(value):

    try:

        if value is None:
            return 0

        return int(value)

    except Exception:

        return 0


def percentile(values, percentage):

    if not values:

        return 0

    sorted_values = sorted(
        values
    )

    index = int(
        (len(sorted_values) - 1)
        * percentage
    )

    return sorted_values[
        index
    ]


# ============================================================
# YOUTUBE SEARCH
# ============================================================

def youtube_search(query):

    search_term = (
        f"ytsearch{RESULTS_PER_TOPIC}:{query}"
    )

    command = [
        *YTDLP_COMMAND,
        "--flat-playlist",

        "--dump-single-json",

        "--skip-download",

        "--no-warnings",

        search_term

    ]

    try:

        result = subprocess.run(

            command,

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="replace",

            timeout=SEARCH_TIMEOUT

        )

        if result.returncode != 0:

            return []

        output = result.stdout.strip()

        if not output:

            return []

        parsed = json.loads(
            output
        )

        entries = parsed.get(
            "entries",
            []
        )

        return [
            entry
            for entry in entries
            if entry
        ]

    except subprocess.TimeoutExpired:

        print(
            "    Search timed out."
        )

        return []

    except json.JSONDecodeError:

        print(
            "    Could not read YouTube response."
        )

        return []

    except FileNotFoundError:
        print()
        print("ERROR: Python could not start yt-dlp module.")
        print("Install with: python -m pip install yt-dlp")
        raise SystemExit(1)

    except Exception as error:

        print(
            "    Search error:",
            error
        )

        return []


# ============================================================
# FETCH VIDEO DETAILS
# ============================================================

def get_video_details(video_id):

    if not video_id:

        return None

    url = (
        "https://www.youtube.com/watch?v="
        + video_id
    )

    command = [
        *YTDLP_COMMAND,
        "--dump-json",

        "--skip-download",

        "--no-warnings",

        url

    ]

    try:

        result = subprocess.run(

            command,

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="replace",

            timeout=45

        )

        if result.returncode != 0:

            return None

        output = result.stdout.strip()

        if not output:

            return None

        return json.loads(
            output
        )

    except FileNotFoundError:
        print()
        print("ERROR: Python could not start yt-dlp module.")
        print("Install with: python -m pip install yt-dlp")
        raise SystemExit(1)

    except Exception:
        return None


# ============================================================
# SEARCH RESULT METADATA
# ============================================================

def enrich_results(entries):

    enriched = []

    seen_ids = set()

    for entry in entries:

        video_id = (
            entry.get("id")
            or entry.get("url")
            or ""
        )

        if not video_id:
            continue

        if video_id in seen_ids:
            continue

        seen_ids.add(
            video_id
        )

        # Flat-playlist often has limited
        # metadata. Try full metadata.
        details = get_video_details(
            video_id
        )

        if details:

            item = {

                "video_id":
                    video_id,

                "title":
                    details.get(
                        "title",
                        ""
                    ),

                "channel":
                    details.get(
                        "channel",
                        ""
                    ),

                "uploader":
                    details.get(
                        "uploader",
                        ""
                    ),

                "view_count":
                    safe_int(
                        details.get(
                            "view_count"
                        )
                    ),

                "like_count":
                    safe_int(
                        details.get(
                            "like_count"
                        )
                    ),

                "upload_date":
                    details.get(
                        "upload_date",
                        ""
                    ),

                "duration":
                    safe_int(
                        details.get(
                            "duration"
                        )
                    ),

                "webpage_url":
                    details.get(
                        "webpage_url",
                        url_from_id(
                            video_id
                        )
                    )

            }

        else:

            item = {

                "video_id":
                    video_id,

                "title":
                    entry.get(
                        "title",
                        ""
                    ),

                "channel":
                    entry.get(
                        "channel",
                        ""
                    ),

                "uploader":
                    entry.get(
                        "uploader",
                        ""
                    ),

                "view_count":
                    safe_int(
                        entry.get(
                            "view_count"
                        )
                    ),

                "like_count":
                    safe_int(
                        entry.get(
                            "like_count"
                        )
                    ),

                "upload_date":
                    entry.get(
                        "upload_date",
                        ""
                    ),

                "duration":
                    safe_int(
                        entry.get(
                            "duration"
                        )
                    ),

                "webpage_url":
                    url_from_id(
                        video_id
                    )

            }

        enriched.append(
            item
        )

    return enriched


def url_from_id(video_id):

    if str(video_id).startswith(
        "http"
    ):

        return video_id

    return (
        "https://www.youtube.com/watch?v="
        + str(video_id)
    )


# ============================================================
# RECENCY
# ============================================================

def is_recent(
    upload_date
):

    if not upload_date:
        return False

    try:

        date = datetime.strptime(
            upload_date,
            "%Y%m%d"
        )

        now = datetime.now()

        days = (
            now - date
        ).days

        return days <= 90

    except Exception:

        return False


# ============================================================
# COMPETITION ANALYSIS
# ============================================================

def analyze_topic(
    topic,
    videos
):

    views = [

        safe_int(
            video.get(
                "view_count"
            )
        )

        for video in videos

    ]

    views = [
        value
        for value in views
        if value > 0
    ]

    channels = set()

    for video in videos:

        channel = (
            video.get(
                "channel"
            )
            or video.get(
                "uploader"
            )
            or ""
        )

        if channel:

            channels.add(
                channel
            )


    total_videos = len(
        videos
    )

    videos_with_views = len(
        views
    )

    recent_videos = sum(

        1
        for video in videos
        if is_recent(
            video.get(
                "upload_date",
                ""
            )
        )

    )


    # --------------------------------------------------------
    # VIEW METRICS
    # --------------------------------------------------------

    if views:

        average_views = round(
            statistics.mean(
                views
            )
        )

        median_views = round(
            statistics.median(
                views
            )
        )

        highest_views = max(
            views
        )

        top_25_views = round(
            percentile(
                views,
                0.75
            )
        )

    else:

        average_views = 0

        median_views = 0

        highest_views = 0

        top_25_views = 0


    # --------------------------------------------------------
    # RECENCY
    # --------------------------------------------------------

    if total_videos:

        recent_ratio = (
            recent_videos
            /
            total_videos
        )

    else:

        recent_ratio = 0


    # --------------------------------------------------------
    # VIEW DISTRIBUTION
    # --------------------------------------------------------

    high_view_videos = sum(

        1
        for value in views
        if value >= 100_000

    )

    million_view_videos = sum(

        1
        for value in views
        if value >= 1_000_000

    )


    if videos_with_views:

        high_view_ratio = (
            high_view_videos
            /
            videos_with_views
        )

        million_view_ratio = (
            million_view_videos
            /
            videos_with_views
        )

    else:

        high_view_ratio = 0

        million_view_ratio = 0


    # --------------------------------------------------------
    # COMPETITION DENSITY
    # --------------------------------------------------------

    # Number of distinct channels covering
    # the exact topic in the sampled results.

    unique_channels = len(
        channels
    )

    if total_videos:

        channel_density = (
            unique_channels
            /
            total_videos
        )

    else:

        channel_density = 0


    # --------------------------------------------------------
    # DEMAND SIGNAL
    # --------------------------------------------------------

    demand_score = 0

    if highest_views >= 1_000_000:

        demand_score += 35

    elif highest_views >= 500_000:

        demand_score += 30

    elif highest_views >= 100_000:

        demand_score += 24

    elif highest_views >= 10_000:

        demand_score += 16

    elif highest_views > 0:

        demand_score += 8


    if median_views >= 100_000:

        demand_score += 30

    elif median_views >= 50_000:

        demand_score += 25

    elif median_views >= 10_000:

        demand_score += 18

    elif median_views >= 1_000:

        demand_score += 10


    demand_score += round(
        recent_ratio * 25
    )


    demand_score = min(
        demand_score,
        100
    )


    # --------------------------------------------------------
    # COMPETITION SCORE
    # --------------------------------------------------------

    competition_score = 0

    if total_videos >= 15:

        competition_score += 20

    elif total_videos >= 10:

        competition_score += 15

    elif total_videos >= 5:

        competition_score += 10


    competition_score += round(
        high_view_ratio * 45
    )

    competition_score += round(
        recent_ratio * 20
    )

    competition_score += round(
        channel_density * 15
    )

    competition_score = min(
        competition_score,
        100
    )


    # --------------------------------------------------------
    # CONTENT GAP
    # --------------------------------------------------------

    # Strong demand + lower competition
    # creates a stronger opportunity.

    content_gap = (

        demand_score * 0.60

        +

        (100 - competition_score)
        * 0.40

    )

    content_gap = round(
        max(
            0,
            min(
                100,
                content_gap
            )
        ),
        2
    )


    # --------------------------------------------------------
    # ORIGINALITY OPPORTUNITY
    # --------------------------------------------------------

    if median_views > 0:

        view_spread = (
            highest_views
            /
            median_views
        )

    else:

        view_spread = 0


    if (
        highest_views >= 500_000
        and
        median_views < 50_000
    ):

        originality_opportunity = 85

    elif (
        highest_views >= 100_000
        and
        median_views < 20_000
    ):

        originality_opportunity = 75

    elif view_spread > 20:

        originality_opportunity = 70

    else:

        originality_opportunity = 50


    # --------------------------------------------------------
    # FINAL OPPORTUNITY
    # --------------------------------------------------------

    news_signal = safe_int(
        topic.get(
            "signal_score",
            0
        )
    )

    final_score = (

        news_signal * 0.20

        +

        demand_score * 0.30

        +

        content_gap * 0.30

        +

        originality_opportunity
        * 0.20

    )

    return {

        "topic_title":
            topic.get(
                "topic_title",
                ""
            ),

        "topic_type":
            topic.get(
                "topic_type",
                ""
            ),

        "news_signal":
            news_signal,

        "videos_sampled":
            total_videos,

        "videos_with_views":
            videos_with_views,

        "unique_competing_channels":
            unique_channels,

        "recent_videos_90_days":
            recent_videos,

        "recent_video_ratio":
            round(
                recent_ratio,
                3
            ),

        "highest_views":
            highest_views,

        "average_views":
            average_views,

        "median_views":
            median_views,

        "top_25_percent_views":
            top_25_views,

        "100k_plus_videos":
            high_view_videos,

        "1m_plus_videos":
            million_view_videos,

        "demand_score":
            demand_score,

        "competition_score":
            competition_score,

        "content_gap_score":
            content_gap,

        "originality_opportunity":
            originality_opportunity,

        "final_opportunity_score":
            round(
                final_score,
                2
            ),

        "videos":
            videos

    }


# ============================================================
# MAIN
# ============================================================

results = []

# Preflight: fail before processing 30 topics if yt-dlp itself is unavailable.
try:
    check = subprocess.run(
        [*YTDLP_COMMAND, "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
except FileNotFoundError:
    print("ERROR: yt-dlp module is not installed for this Python interpreter.")
    print("Install with: python -m pip install yt-dlp")
    raise SystemExit(1)

if check.returncode != 0:
    print("ERROR: yt-dlp preflight failed.")
    print(check.stderr.strip() or check.stdout.strip())
    raise SystemExit(1)

print("yt-dlp version:", check.stdout.strip())

for index, topic in enumerate(
    topics,
    start=1
):

    topic_title = topic.get(
        "topic_title",
        ""
    )

    print(
        f"[{index}/{len(topics)}]"
    )

    print(
        "    ",
        topic_title
    )

    search_results = youtube_search(
        topic_title
    )

    print(
        "    Search results:",
        len(search_results)
    )

    videos = enrich_results(
        search_results
    )

    print(
        "    Detailed videos:",
        len(videos)
    )

    analysis = analyze_topic(
        topic,
        videos
    )

    results.append(
        analysis
    )

    print(
        "    Highest views:",
        f"{analysis['highest_views']:,}"
    )

    print(
        "    Median views:",
        f"{analysis['median_views']:,}"
    )

    print(
        "    Competition:",
        analysis[
            "competition_score"
        ]
    )

    print(
        "    Opportunity:",
        analysis[
            "final_opportunity_score"
        ]
    )

    print()


# ============================================================
# VALIDATION BEFORE SORT/SAVE
# ============================================================

total_sampled_videos = sum(item.get("videos_sampled", 0) for item in results)

if not results or total_sampled_videos == 0:
    print()
    print("=" * 70)
    print("ERROR: YouTube research produced no usable video metadata.")
    print("Refusing to overwrite the previous competition database.")
    print("=" * 70)
    raise SystemExit(2)

# ============================================================
# SORT
# ============================================================

results.sort(

    key=lambda item:
        item[
            "final_opportunity_score"
        ],

    reverse=True
)


# ============================================================
# SAVE JSON
# ============================================================

output = {

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "engine":
        "YouTube Competition Engine v2.0",

    "channel":
        "AI & Future Technology",

    "topics_analyzed":
        len(results),

    "results":
        results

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
# SAVE REPORT
# ============================================================

with open(
    REPORT_FILE,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "YOUTUBE COMPETITION ENGINE v2.0\n"
    )

    file.write(
        "=" * 70
        + "\n\n"
    )

    for index, item in enumerate(
        results,
        start=1
    ):

        file.write(
            f"{index}. "
            f"{item['topic_title']}\n"
        )

        file.write(
            f"Opportunity: "
            f"{item['final_opportunity_score']}/100\n"
        )

        file.write(
            f"Demand: "
            f"{item['demand_score']}/100\n"
        )

        file.write(
            f"Competition: "
            f"{item['competition_score']}/100\n"
        )

        file.write(
            f"Content Gap: "
            f"{item['content_gap_score']}/100\n"
        )

        file.write(
            f"Originality Opportunity: "
            f"{item['originality_opportunity']}/100\n"
        )

        file.write(
            f"Highest Views: "
            f"{item['highest_views']:,}\n"
        )

        file.write(
            f"Median Views: "
            f"{item['median_views']:,}\n"
        )

        file.write(
            f"Unique Channels: "
            f"{item['unique_competing_channels']}\n"
        )

        file.write(
            f"Recent Videos: "
            f"{item['recent_videos_90_days']}\n"
        )

        file.write(
            "\n"
        )


# ============================================================
# DISPLAY TOP 15
# ============================================================

print()
print("=" * 70)
print("             TOP YOUTUBE OPPORTUNITIES")
print("=" * 70)

for index, item in enumerate(
    results[:15],
    start=1
):

    print()

    print(
        f"{index:02d}. "
        f"{item['topic_title']}"
    )

    print(
        f"    Opportunity: "
        f"{item['final_opportunity_score']}/100"
    )

    print(
        f"    Demand: "
        f"{item['demand_score']}/100"
    )

    print(
        f"    Competition: "
        f"{item['competition_score']}/100"
    )

    print(
        f"    Content Gap: "
        f"{item['content_gap_score']}/100"
    )

    print(
        f"    Highest Views: "
        f"{item['highest_views']:,}"
    )

    print(
        f"    Median Views: "
        f"{item['median_views']:,}"
    )

    print(
        f"    Recent Videos: "
        f"{item['recent_videos_90_days']}"
    )


# ============================================================
# FINAL
# ============================================================

print()
print("=" * 70)
print("YOUTUBE COMPETITION ENGINE v2.0 COMPLETE")
print("=" * 70)

print()

print(
    "Topics analyzed:",
    len(results)
)

print()

print(
    "JSON:"
)

print(
    OUTPUT_FILE
)

print()

print(
    "Report:"
)

print(
    REPORT_FILE
)

print()

print(
    "No videos were downloaded."
)

print(
    "Only YouTube metadata was analyzed."
)

print("=" * 70)