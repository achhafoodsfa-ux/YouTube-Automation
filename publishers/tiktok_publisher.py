"""Official TikTok Content Posting API publisher (draft / SELF_ONLY by default)."""

from __future__ import annotations

import os
from urllib.parse import urlparse

import requests

from publishers.base import PublishRequest, PublishResult


def publish_tiktok(req: PublishRequest) -> PublishResult:
    privacy_level = "SELF_ONLY" if req.privacy != "public" else "PUBLIC_TO_EVERYONE"
    if req.dry_run:
        return PublishResult(
            platform="tiktok",
            research_id=req.research_id,
            status="DRY_RUN",
            dry_run=True,
            privacy=privacy_level,
            message=f"Would submit '{req.title}' via TikTok Content Posting API with privacy_level={privacy_level}.",
        )

    access_token = os.environ.get("TIKTOK_ACCESS_TOKEN", "").strip()
    if not access_token:
        return PublishResult(
            platform="tiktok",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            privacy=privacy_level,
            message="Missing TIKTOK_ACCESS_TOKEN.",
        )

    parsed = urlparse(req.public_media_url or "")
    if parsed.scheme != "https" or not parsed.netloc:
        return PublishResult(
            platform="tiktok",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            privacy=privacy_level,
            message="TikTok PULL_FROM_URL requires a verified public HTTPS video URL.",
        )

    try:
        resp = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/video/init/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            json={
                "post_info": {
                    "title": req.title[:150],
                    "privacy_level": privacy_level,
                    "disable_duet": False,
                    "disable_comment": False,
                    "disable_stitch": False,
                },
                "source_info": {
                    "source": "PULL_FROM_URL",
                    "video_url": req.public_media_url,
                },
            },
            timeout=30,
        )
        resp.raise_for_status()
        publish_id = str((resp.json().get("data") or {}).get("publish_id", ""))
        return PublishResult(
            platform="tiktok",
            research_id=req.research_id,
            status="UPLOADED_DRAFT" if privacy_level == "SELF_ONLY" else "PUBLISHED",
            dry_run=False,
            remote_id=publish_id,
            privacy=privacy_level,
            message="Submitted video via TikTok Content Posting API.",
        )
    except Exception as exc:
        return PublishResult(
            platform="tiktok",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            privacy=privacy_level,
            message=f"TikTok upload error: {exc}",
        )
