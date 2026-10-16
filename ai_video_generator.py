from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
PLAN_FILE = ROOT / "visuals" / "enriched_shot_plan.json"
VISUALS_DIR = ROOT / "visuals" / "production"
MANIFEST_FILE = VISUALS_DIR / "source_manifest.json"
OUTPUT_DIR = ROOT / "visuals" / "ai_generated"

API_KEY = os.environ.get("GEMINI_API_KEY", os.environ.get("GOOGLE_API_KEY", "")).strip()
MODEL = os.environ.get("VEO_MODEL", "veo-3.1-fast-generate-preview")
ENABLED = os.environ.get("ENABLE_VEO", "false").lower() in {"1", "true", "yes"}
MAX_SHOTS = int(os.environ.get("VEO_MAX_SHOTS", "8"))
API_BASE = "https://generativelanguage.googleapis.com/v1beta"
SUPPORTED_DURATIONS = (4, 6, 8)


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, timeout=120)


def veo_duration_for(estimated_duration: float) -> int:
    """Choose a supported Veo duration; downstream assembly trims to shot timing."""
    try:
        requested = float(estimated_duration)
    except (TypeError, ValueError):
        requested = 4.0
    return min(SUPPORTED_DURATIONS, key=lambda duration: (abs(duration - requested), duration))


def is_quota_exhausted_error(error: Exception) -> bool:
    message = str(error).lower()
    return "429" in message and any(
        marker in message
        for marker in ("quota", "resource_exhausted", "rate limit", "too many requests")
    )


def record_veo_source(
    shot_number: int,
    duration_seconds: float,
    digest: str,
    manifest_path: Path | None = None,
) -> None:
    path = manifest_path or MANIFEST_FILE
    try:
        manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, json.JSONDecodeError):
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    rows = manifest.get("shots", [])
    if not isinstance(rows, list):
        rows = []

    def row_shot_number(row):
        try:
            return int(row.get("shot_number", -1)) if isinstance(row, dict) else None
        except (TypeError, ValueError):
            return None

    rows = [row for row in rows if row_shot_number(row) != shot_number]
    rows.append({
        "shot_number": shot_number,
        "source": "Google Veo 3.1 Fast",
        "visual_provider": "Google Veo 3.1 Fast",
        "duration_seconds": duration_seconds,
        "sha256": digest,
        "license": "AI-generated footage; review applicable Google service terms.",
    })
    manifest["version"] = manifest.get("version", "6.0")
    manifest["shots"] = rows
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(path)


def choose_shots(shots: list[dict]) -> list[dict]:
    missing_file = VISUALS_DIR / "missing_visuals.json"
    missing_numbers: set[int] = set()
    if missing_file.exists():
        try:
            data = json.loads(missing_file.read_text(encoding="utf-8"))
            missing_numbers = {int(x["shot_number"]) for x in data.get("shots", [])}
        except Exception:
            missing_numbers = set()

    trigger_terms = (
        "robot", "server", "laboratory", "newsroom", "developer",
        "warehouse", "factory", "human machine", "computer", "meeting"
    )

    # Missing Pexels assets are always highest priority. This makes Veo a true
    # fallback rather than merely an optional replacement for selected shots.
    missing = [s for s in shots if int(s.get("shot_number", 0)) in missing_numbers]
    remaining = []
    for shot in shots:
        if int(shot.get("shot_number", 0)) in missing_numbers:
            continue
        blob = f"{shot.get('visual_idea','')} {shot.get('search_query','')}".lower()
        if shot.get("ai_video_candidate") or any(term in blob for term in trigger_terms):
            remaining.append(shot)

    # Always select a small, deterministic Veo batch when the feature is enabled.
    # This guarantees that ENABLE_VEO=true actually exercises the backend even when
    # the LLM's shot metadata does not explicitly mark any candidates.
    if len(missing) + len(remaining) < MAX_SHOTS:
        already = {int(s.get("shot_number", 0)) for s in missing + remaining}
        fallback = [s for s in shots if int(s.get("shot_number", 0)) not in already]
        remaining.extend(fallback[: max(0, MAX_SHOTS - len(missing) - len(remaining))])

    return (missing + remaining)[:MAX_SHOTS]


def generate_video(prompt: str, duration_seconds: int, outfile: Path) -> None:
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {
            "aspectRatio": "16:9",
            "resolution": "720p",
            "durationSeconds": duration_seconds,
        },
    }
    headers = {
        "x-goog-api-key": API_KEY,
        "Content-Type": "application/json",
    }
    start_url = f"{API_BASE}/models/{MODEL}:predictLongRunning"
    response = requests.post(start_url, headers=headers, json=payload, timeout=60)
    if not response.ok:
        detail = response.text[:2000].replace("\n", " ")
        raise RuntimeError(
            f"Veo API start failed ({response.status_code}): {detail}"
        )
    operation = response.json()
    name = operation.get("name")
    if not name:
        raise RuntimeError(f"Veo operation name missing: {operation}")

    operation_timeout = max(60, int(os.environ.get("VEO_OPERATION_TIMEOUT_SECONDS", "600")))
    deadline = time.time() + operation_timeout
    while time.time() < deadline:
        status = requests.get(f"{API_BASE}/{name}", headers=headers, timeout=30)
        status.raise_for_status()
        data = status.json()
        if data.get("done"):
            if "error" in data:
                raise RuntimeError(data["error"])
            samples = (
                data.get("response", {})
                .get("generateVideoResponse", {})
                .get("generatedSamples", [])
            )
            if not samples:
                raise RuntimeError("Veo completed without a generated video.")
            uri = samples[0].get("video", {}).get("uri")
            if not uri:
                raise RuntimeError("Veo response did not include a video URI.")

            with requests.get(
                uri,
                headers={"x-goog-api-key": API_KEY},
                stream=True,
                timeout=120,
            ) as download:
                download.raise_for_status()
                with outfile.open("wb") as f:
                    for chunk in download.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)
            return
        time.sleep(10)

    raise TimeoutError("Veo generation timed out after 15 minutes.")


def normalize_and_mute(source: Path, target: Path, duration_seconds: float) -> None:
    duration = max(2.5, min(8.0, duration_seconds))
    run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source),
            "-t", f"{duration:.3f}",
            "-vf",
            "scale=1920:1080:force_original_aspect_ratio=increase,"
            "crop=1920:1080,setsar=1,fps=30,format=yuv420p",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "21",
            "-pix_fmt", "yuv420p",
            str(target),
        ]
    )


def main() -> int:
    print("=" * 82)
    print("GOOGLE VEO 3.1 FAST VIDEO BACKEND")
    print("Optional cinematic inserts; Pexels remains the primary stock source.")
    print("=" * 82)

    if not ENABLED:
        print("Veo disabled. Set ENABLE_VEO=true to enable.")
        return 0

    if not API_KEY:
        print("Veo enabled but GEMINI_API_KEY/GOOGLE_API_KEY is missing.")
        return 2

    if not PLAN_FILE.exists():
        print(f"ERROR: Missing {PLAN_FILE}")
        return 1

    data = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    shots = data.get("shots", [])
    selected = choose_shots(shots)
    if not selected:
        print("No AI-video candidate shots selected.")
        return 0

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Veo priority shots: {len(selected)}")

    for shot in selected:
        n = int(shot["shot_number"])
        final_path = VISUALS_DIR / f"shot_{n:03d}.mp4"
        raw_path = OUTPUT_DIR / f"shot_{n:03d}_veo_raw.mp4"
        temp_path = OUTPUT_DIR / f"shot_{n:03d}_veo_normalized.mp4"

        target_duration = veo_duration_for(shot.get("estimated_duration", 4.0))
        prompt = (
            "Create a photorealistic cinematic documentary b-roll shot. "
            "No text overlays, no fake news headlines, no watermarks, no logos, "
            "no UI captions. Natural lighting, realistic motion, believable camera work, "
            "professional technology/business documentary style. "
            f"Scene: {shot.get('visual_idea', '')}. "
            f"Search concept: {shot.get('search_query', '')}. "
            "The shot must be visually distinct from generic futuristic CGI."
        )

        try:
            print(f"[Veo] Generating shot {n:03d} ({target_duration}s)...")
            generate_video(prompt, target_duration, raw_path)
            normalize_and_mute(raw_path, temp_path, target_duration)
            digest = hashlib.sha256(temp_path.read_bytes()).hexdigest()

            # Never replace a real stock shot with an empty or suspiciously tiny file.
            if temp_path.stat().st_size < 50_000:
                raise RuntimeError("Generated video is unexpectedly small.")
            temp_path.replace(final_path)
            try:
                record_veo_source(n, target_duration, digest)
            except OSError as manifest_error:
                print(f"[!] Could not update visual source manifest for shot {n:03d}: {manifest_error}")
            shot["visual_provider"] = "Google Veo 3.1 Fast"
            shot["visual_sha256"] = digest
            print(f"    -> Replaced shot {n:03d} with Veo visual {digest[:12]}")
        except Exception as exc:
            print(f"[!] Veo failed for shot {n:03d}: {exc}")
            raw_path.unlink(missing_ok=True)
            temp_path.unlink(missing_ok=True)
            if is_quota_exhausted_error(exc):
                print("[!] Veo quota exhausted; skipping remaining API calls. Local fallback will fill missing shots.")
                break
            continue

    # Persist provider decisions for debugging.
    PLAN_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("Veo stage complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
