"""Unified draft-first multi-platform publish dispatcher.

Defaults strictly to --dry-run. Live uploads require explicit --live flag
AND verified + QC-passed publish packages.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from publishers.base import PublishGateError, PublishLedger, PublishRequest, PublishResult, assert_publishable
from publishers.meta_publisher import publish_facebook_reel, publish_instagram_reel
from publishers.tiktok_publisher import publish_tiktok
from publishers.youtube_publisher import publish_youtube

ROOT = Path(__file__).resolve().parent
DISPATCH_MAP = {
    "youtube_long": publish_youtube,
    "youtube_shorts": publish_youtube,
    "instagram_reels": publish_instagram_reel,
    "facebook_reels": publish_facebook_reel,
    "tiktok": publish_tiktok,
}


def dispatch_package(
    package: dict,
    *,
    platforms: list[str],
    dry_run: bool = True,
    privacy: str = "private",
    qc_report: dict | None = None,
    ledger: PublishLedger | None = None,
    public_media_url: str = "",
) -> list[PublishResult]:
    assert_publishable(package, qc_report=qc_report)
    active_ledger = ledger or PublishLedger()
    research_id = str(package.get("research_id") or "")
    master_video = str(package.get("master_video") or "")
    platform_data = package.get("platforms") or {}
    results: list[PublishResult] = []

    for platform in platforms:
        if platform not in DISPATCH_MAP:
            results.append(PublishResult(platform=platform, research_id=research_id, status="FAILED", dry_run=dry_run, message=f"Unsupported platform: {platform}"))
            continue
        if not dry_run and active_ledger.has_uploaded(platform, research_id):
            results.append(PublishResult(platform=platform, research_id=research_id, status="SKIPPED_DUPLICATE", dry_run=dry_run, message="Already uploaded according to publish ledger."))
            continue
        meta = platform_data.get(platform) or {}
        req = PublishRequest(
            platform=platform,
            research_id=research_id,
            video_path=master_video,
            title=str(meta.get("title") or package.get("title") or "AI Update"),
            description=str(meta.get("description") or meta.get("caption") or ""),
            tags=list(meta.get("tags") or []),
            privacy=privacy,
            public_media_url=public_media_url,
            dry_run=dry_run,
            metadata=meta,
        )
        res = DISPATCH_MAP[platform](req)
        active_ledger.record(res)
        results.append(res)

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft-first multi-platform publish dispatcher")
    parser.add_argument("--package", required=True, help="Path to publish_package.json")
    parser.add_argument("--qc-report", default="", help="Optional path to quality report JSON")
    parser.add_argument("--platforms", nargs="+", default=["youtube_shorts", "instagram_reels", "tiktok", "facebook_reels"])
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--public-media-url", default="", help="Public HTTPS video URL (required for live IG/FB/TikTok)")
    parser.add_argument("--live", action="store_true", help="Explicitly disable dry-run and call official APIs")
    args = parser.parse_args()

    package = json.loads(Path(args.package).read_text(encoding="utf-8"))
    qc_report = json.loads(Path(args.qc_report).read_text(encoding="utf-8")) if args.qc_report else None
    try:
        results = dispatch_package(
            package,
            platforms=args.platforms,
            dry_run=not args.live,
            privacy=args.privacy,
            qc_report=qc_report,
            public_media_url=args.public_media_url,
        )
    except PublishGateError as exc:
        print(f"PUBLISH BLOCKED: {exc}")
        return 2

    print(json.dumps([r.to_dict() for r in results], indent=2))
    return 0 if all(r.status != "FAILED" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
