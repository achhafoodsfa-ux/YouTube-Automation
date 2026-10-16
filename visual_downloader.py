from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

INPUT_FILE = PROJECT_ROOT / "visuals" / "enriched_shot_plan.json"
OUTPUT_DIR = PROJECT_ROOT / "visuals" / "production"
MANIFEST_FILE = OUTPUT_DIR / "source_manifest.json"
API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
SEARCH_URL = "https://api.pexels.com/v1/videos/search"
RETRY_PASS = int(os.environ.get("VISUAL_RETRY", "0"))

TIMEOUT_SEARCH = 15
TIMEOUT_DOWNLOAD = 35
PER_PAGE = 32
MAX_PAGES_PER_QUERY = 1
MAX_SEARCHES_PER_SHOT = 2
MAX_CANDIDATES_PER_SHOT = 3
NEAR_DUP_DHASH = 20


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dhash_bytes(blob: bytes, size: int = 16) -> bytes:
    try:
        from io import BytesIO

        img = Image.open(BytesIO(blob)).convert("L")
        img = img.resize((size + 1, size), Image.Resampling.BILINEAR)
        out = bytearray()
        pixels = list(img.getdata())
        width = size + 1
        for y in range(size):
            row = pixels[y * width:(y + 1) * width]
            for x in range(size):
                out.append(1 if row[x + 1] > row[x] else 0)
        return bytes(out)
    except Exception:
        return b""


def hamming(a: bytes, b: bytes) -> int:
    if not a or not b or len(a) != len(b):
        return 10**9
    return sum(x != y for x, y in zip(a, b))


def download_candidate(url: str, target: Path) -> bool:
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT_DOWNLOAD) as r:
            r.raise_for_status()
            with target.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        f.write(chunk)
        return target.stat().st_size > 16_384
    except Exception as exc:
        print(f"    [!] Download failed: {exc}")
        target.unlink(missing_ok=True)
        return False


def ffprobe_duration(path: Path) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
            timeout=15,
        ).strip()
        return float(out)
    except Exception:
        return 0.0


def video_frame_fingerprint(path: Path) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        frame = Path(td) / "frame.jpg"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", "0.8", "-i", str(path),
                    "-frames:v", "1",
                    "-vf", "scale=257:256",
                    str(frame),
                ],
                check=True,
                timeout=20,
            )
            return dhash_bytes(frame.read_bytes())
        except Exception:
            return b""


def normalized_query_parts(shot: dict) -> list[str]:
    query = str(shot.get("search_query", "")).strip()
    idea = str(shot.get("visual_idea", "")).strip()

    candidates = [
        query,
        " ".join(query.split() + ["close up"]),
        " ".join(query.split() + ["wide shot"]),
        " ".join(query.split() + ["cinematic"]),
        " ".join(query.split() + ["documentary"]),
        idea[:80],
    ]

    seen: set[str] = set()
    result: list[str] = []
    for item in candidates:
        item = " ".join(item.replace('"', " ").split())
        if len(item.split()) < 3:
            continue
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def candidate_score(video: dict, requested_duration: float, preview_hash: bytes, used_hashes: list[bytes]) -> float:
    duration = float(video.get("duration") or 0)
    width = max(int(video.get("width") or 0), 1)
    score = 0.0

    if duration >= requested_duration + 0.75:
        score += 4.0
    elif duration >= requested_duration:
        score += 2.0
    else:
        score -= 2.5

    if width >= 1920:
        score += 2.0
    elif width >= 1280:
        score += 1.0

    # Prefer candidates visually far from already selected shots.
    if preview_hash and used_hashes:
        nearest = min(hamming(preview_hash, old) for old in used_hashes if old)
        score += min(5.0, nearest / 32.0)
        if nearest < NEAR_DUP_DHASH:
            score -= 12.0

    # A small retry-pass rotation prevents a second QC pass from always selecting
    # the same top-ranked Pexels result.
    seed = hashlib.sha256(
        f"{video.get('id')}|{RETRY_PASS}|{video.get('url')}".encode("utf-8")
    ).hexdigest()
    score += int(seed[:4], 16) / 65535.0 * (0.6 + RETRY_PASS * 0.7)

    return score


def search_videos(query: str, headers: dict[str, str]) -> list[dict]:
    results: list[dict] = []
    for page in range(1 + RETRY_PASS, 1 + RETRY_PASS + MAX_PAGES_PER_QUERY):
        try:
            resp = requests.get(
                SEARCH_URL,
                headers=headers,
                params={
                    "query": query,
                    "per_page": PER_PAGE,
                    "page": page,
                    "orientation": "landscape",
                    "size": "medium",
                    "locale": "en-US",
                },
                timeout=TIMEOUT_SEARCH,
            )
            if resp.status_code == 429:
                print(f"    [!] Pexels rate limit (429) for '{query}'; moving to next query.")
                return results
            if resp.status_code != 200:
                print(f"    [!] Pexels search {resp.status_code} for '{query}'")
                continue
            data = resp.json()
            results.extend(data.get("videos", []))
        except Exception as exc:
            print(f"    [!] Search error: {exc}")
    return results


def pick_video(videos: list[dict], requested_duration: float, used_ids: set[str], used_hashes: set[str], used_preview_hashes: list[bytes]):
    ranked = []
    for video in videos:
        video_id = str(video.get("id") or "")
        if not video_id or video_id in used_ids:
            continue

        duration = float(video.get("duration") or 0)
        if duration < max(2.5, requested_duration - 0.25):
            continue

        files = video.get("video_files") or []
        target_files = [
            vf for vf in files
            if int(vf.get("width") or 0) >= 1280
            and vf.get("link")
        ]
        target_file = next(
            (vf for vf in target_files if vf.get("quality") == "hd"),
            target_files[0] if target_files else (files[0] if files else None),
        )
        link = target_file.get("link") if target_file else None
        if not link:
            continue

        # Do not fetch preview images for every candidate. That created a major
        # network bottleneck (dozens of extra HTTP requests per shot). The definitive
        # uniqueness test already runs on an actual downloaded video frame below.
        preview_hash = b""
        score = candidate_score(video, requested_duration, preview_hash, used_preview_hashes)
        ranked.append((score, video, link, preview_hash))

    if not ranked:
        return None

    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked[:12]


def main() -> int:
    print("=" * 82)
    print("VISUAL DOWNLOADER V6 (REAL PEXELS STOCK + SEMANTIC DIVERSITY GATE)")
    print("=" * 82)

    if not API_KEY:
        print("ERROR: PEXELS_API_KEY is missing.")
        print("Production is intentionally blocked instead of generating generic placeholder scenes.")
        return 2

    if not INPUT_FILE.exists():
        print(f"ERROR: Missing {INPUT_FILE}")
        return 1

    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    shots = manifest.get("shots", [])
    if not shots:
        print("ERROR: No shots found.")
        return 1

    headers = {"Authorization": API_KEY}
    used_ids: set[str] = set()
    used_hashes: set[str] = set()
    used_preview_hashes: list[bytes] = []
    source_rows: list[dict] = []

    missing_shots: list[dict] = []
    for shot in shots:
        shot_num = int(shot["shot_number"])
        requested_duration = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        queries = normalized_query_parts(shot)

        # Build a pool of ranked candidates across all query variants. Do not commit
        # to the first result: the first downloaded clip may fail the final frame
        # fingerprint test even when another Pexels candidate would be unique.
        candidate_pool: list[tuple[float, dict, str, bytes, str]] = []
        seen_candidate_ids: set[str] = set()

        searches_done = 0
        for query in queries:
            if searches_done >= MAX_SEARCHES_PER_SHOT:
                break
            print(f"[Shot {shot_num:03d}] Searching real footage: '{query}'")
            videos = search_videos(query, headers)
            searches_done += 1
            picked = pick_video(
                videos,
                requested_duration,
                used_ids,
                used_hashes,
                used_preview_hashes,
            )
            for score, video, link, preview_hash in (picked or []):
                video_id = str(video.get("id") or "")
                if not video_id or video_id in seen_candidate_ids:
                    continue
                # The definitive uniqueness check happens after download on a
                # real video frame.
                seen_candidate_ids.add(video_id)
                candidate_pool.append((score, video, link, preview_hash, query))
            # One good search normally provides enough candidates. Stop early to
            # avoid hammering the free Pexels search endpoint and triggering 429s.
            if len(candidate_pool) >= 12:
                break
            time.sleep(0.35)

        if not candidate_pool:
            print(f"[Pexels] No sufficiently different candidate for shot {shot_num}; deferring to AI/local visual fallback.")
            missing_shots.append({
                "shot_number": shot_num,
                "reason": "no_unique_pexels_candidate",
                "search_queries": queries,
            })
            continue

        candidate_pool.sort(key=lambda x: x[0], reverse=True)
        # Keep worst-case runtime bounded: downloading and probing a long list of
        # candidates for every shot can stall a complete production run for hours.
        candidate_pool = candidate_pool[:MAX_CANDIDATES_PER_SHOT]
        print(f"    Candidate attempts capped at {len(candidate_pool)} for shot {shot_num}.")
        accepted = False

        # Try multiple real Pexels candidates until one passes the actual downloaded
        # frame fingerprint test. This fixes false failures where the top-ranked
        # candidate is too similar but a lower-ranked candidate is usable.
        for score, video, link, preview_hash, query in candidate_pool:
            target = OUTPUT_DIR / f"shot_{shot_num:03d}.mp4"
            part = target.with_suffix(".part")

            print(
                f"    -> Trying Pexels ID={video.get('id')} "
                f"score={score:.2f} from query '{query}'"
            )

            if not download_candidate(link, part):
                continue

            digest = sha256_file(part)
            actual_duration = ffprobe_duration(part)

            if digest in used_hashes:
                print(f"    [!] Binary duplicate detected for Pexels ID {video.get('id')}; trying next candidate.")
                part.unlink(missing_ok=True)
                continue

            source_hash = video_frame_fingerprint(part)
            if source_hash and used_preview_hashes:
                nearest = min(
                    hamming(source_hash, old)
                    for old in used_preview_hashes
                    if old
                )
                if nearest < NEAR_DUP_DHASH:
                    print(
                        f"    [!] Near-duplicate visual for shot {shot_num} "
                        f"(dHash distance {nearest}); trying next candidate."
                    )
                    part.unlink(missing_ok=True)
                    continue

            part.replace(target)
            video_id = str(video.get("id"))
            used_ids.add(video_id)
            used_hashes.add(digest)
            if source_hash:
                used_preview_hashes.append(source_hash)

            source_rows.append(
                {
                    "shot_number": shot_num,
                    "source": "Pexels",
                    "pexels_id": video_id,
                    "pexels_url": video.get("url"),
                    "photographer": video.get("user", {}).get("name"),
                    "query": query,
                    "requested_duration": requested_duration,
                    "source_duration": actual_duration,
                    "width": video.get("width"),
                    "height": video.get("height"),
                    "license": "Pexels license; attribution included in publish package",
                    "sha256": digest,
                }
            )
            print(
                f"    -> ACCEPTED Pexels ID={video_id}; score={score:.2f}; "
                f"duration={actual_duration:.2f}s"
            )
            accepted = True
            break

        if not accepted:
            print(f"[Pexels] All candidates failed uniqueness/download checks for shot {shot_num}; deferring to AI/local visual fallback.")
            missing_shots.append({
                "shot_number": shot_num,
                "reason": "all_candidates_failed_uniqueness_or_download",
                "search_queries": queries,
            })
            continue

        time.sleep(0.35)

    (OUTPUT_DIR / "missing_visuals.json").write_text(
        json.dumps(
            {
                "version": "1.0",
                "count": len(missing_shots),
                "shots": missing_shots,
                "requires_ai_fallback": bool(missing_shots),
                "requires_local_fallback": bool(missing_shots),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    MANIFEST_FILE.write_text(
        json.dumps(
            {
                "version": "6.0",
                "retry_pass": RETRY_PASS,
                "shots": source_rows,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("=" * 82)
    print(f"DOWNLOAD COMPLETE: {len(source_rows)}/{len(shots)} Pexels shots")
    print(f"AI FALLBACK REQUIRED: {len(missing_shots)} shots")
    print(f"Source manifest: {MANIFEST_FILE}")
    print("=" * 82)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
