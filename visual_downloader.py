from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

INPUT_FILE = PROJECT_ROOT / "visuals" / "enriched_shot_plan.json"
OUTPUT_DIR = PROJECT_ROOT / "visuals" / "production"
API_KEY = os.environ.get("PEXELS_API_KEY")
SEARCH_URL = "https://api.pexels.com/videos/search"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_candidate(url: str, target: Path) -> bool:
    try:
        r = requests.get(url, stream=True, timeout=30)
        r.raise_for_status()
        with target.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 128):
                if chunk:
                    f.write(chunk)
        return target.stat().st_size > 4096
    except Exception as exc:
        print(f"    [!] Download failed: {exc}")
        target.unlink(missing_ok=True)
        return False


def download_visuals() -> int:
    print("=" * 80)
    print("VISUAL DOWNLOADER V5 (STRICT CLIP-ID + BINARY HASH UNIQUENESS)")
    print("=" * 80)

    if not API_KEY or API_KEY == "YOUR_KEY_HERE":
        print("ERROR: Invalid PEXELS_API_KEY.")
        return 1
    if not INPUT_FILE.exists():
        print(f"ERROR: Missing {INPUT_FILE}")
        return 1

    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    shots = manifest.get("shots", [])
    headers = {"Authorization": API_KEY}

    used_ids: set[str] = set()
    used_hashes: set[str] = set()
    fallback_queries = [
        "abstract technology", "data stream", "futuristic tech",
        "digital network", "AI matrix", "business technology"
    ]
    success_count = 0

    for shot in shots:
        shot_num = int(shot["shot_number"])
        original_query = str(shot.get("search_query", "technology")).replace('"', "")
        file_path = OUTPUT_DIR / f"shot_{shot_num:03d}.mp4"
        part_path = file_path.with_suffix(".part")
        found = False

        for query in [original_query] + fallback_queries:
            if found:
                break
            print(f"[Shot {shot_num:03d}] Searching: '{query}'...")
            try:
                resp = requests.get(
                    SEARCH_URL,
                    headers=headers,
                    params={"query": query, "per_page": 20, "orientation": "landscape"},
                    timeout=15,
                )
                if resp.status_code != 200:
                    continue

                for video in resp.json().get("videos", []):
                    video_id = str(video.get("id", ""))
                    if not video_id or video_id in used_ids:
                        continue

                    files = video.get("video_files", [])
                    target_file = next(
                        (vf for vf in files if vf.get("quality") == "hd" and vf.get("width", 0) >= 1280),
                        None,
                    )
                    target_file = target_file or (files[0] if files else None)
                    link = target_file.get("link") if target_file else None
                    if not link:
                        continue

                    part_path.unlink(missing_ok=True)
                    if not download_candidate(link, part_path):
                        continue

                    digest = sha256_file(part_path)
                    if digest in used_hashes:
                        print(f"    [!] Same binary clip already used; rejecting Pexels ID {video_id}.")
                        part_path.unlink(missing_ok=True)
                        continue

                    part_path.replace(file_path)
                    used_ids.add(video_id)
                    used_hashes.add(digest)
                    success_count += 1
                    found = True
                    print(f"    -> Accepted unique visual: ID={video_id}, hash={digest[:12]}")
                    break

                time.sleep(0.5)
            except Exception as exc:
                print(f"    [!] Search error: {exc}")

        if not found:
            print(f"ERROR: No unique visual found for shot {shot_num}.")
            print("Production will stop rather than reuse a shot.")
            return 1

    print("=" * 80)
    print(f"DOWNLOAD COMPLETE. {success_count}/{len(shots)} UNIQUE SHOTS ACQUIRED.")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    raise SystemExit(download_visuals())
