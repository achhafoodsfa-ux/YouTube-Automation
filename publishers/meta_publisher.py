"""Official Meta Graph API publishers for Instagram Reels and Facebook Reels."""

from __future__ import annotations

import os
from urllib.parse import urlparse

import requests

from publishers.base import PublishRequest, PublishResult


def _is_https_url(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and bool(parsed.netloc)


def publish_instagram_reel(req: PublishRequest) -> PublishResult:
    if req.dry_run:
        return PublishResult(
            platform="instagram_reels",
            research_id=req.research_id,
            status="DRY_RUN",
            dry_run=True,
            privacy=req.privacy,
            message=f"Would create IG Reel container and publish via Graph API (requires public HTTPS video URL).",
        )

    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    access_token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not (ig_user_id and access_token):
        return PublishResult(
            platform="instagram_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message="Missing IG_USER_ID or META_ACCESS_TOKEN.",
        )
    if not _is_https_url(req.public_media_url):
        return PublishResult(
            platform="instagram_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message="Instagram Graph API requires a valid public HTTPS video_url.",
        )

    try:
        base = f"https://graph.facebook.com/v21.0/{ig_user_id}"
        create = requests.post(
            f"{base}/media",
            data={
                "media_type": "REELS",
                "video_url": req.public_media_url,
                "caption": req.description,
                "share_to_feed": "true",
                "access_token": access_token,
            },
            timeout=30,
        )
        create.raise_for_status()
        creation_id = create.json().get("id", "")
        publish = requests.post(
            f"{base}/media_publish",
            data={"creation_id": creation_id, "access_token": access_token},
            timeout=30,
        )
        publish.raise_for_status()
        return PublishResult(
            platform="instagram_reels",
            research_id=req.research_id,
            status="PUBLISHED",
            dry_run=False,
            remote_id=str(publish.json().get("id", creation_id)),
            privacy="public",
            message="Published Instagram Reel via Graph API.",
        )
    except Exception as exc:
        return PublishResult(
            platform="instagram_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message=f"Instagram Reels error: {exc}",
        )


def publish_facebook_reel(req: PublishRequest) -> PublishResult:
    if req.dry_run:
        return PublishResult(
            platform="facebook_reels",
            research_id=req.research_id,
            status="DRY_RUN",
            dry_run=True,
            privacy=req.privacy,
            message="Would initialize, upload, and finish Facebook Reel via Graph API.",
        )

    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
    if not (page_id and page_token):
        return PublishResult(
            platform="facebook_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message="Missing FB_PAGE_ID or FB_PAGE_ACCESS_TOKEN.",
        )
    if not _is_https_url(req.public_media_url):
        return PublishResult(
            platform="facebook_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message="Facebook Reels remote upload requires a valid public HTTPS video URL.",
        )

    try:
        base = f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
        start = requests.post(
            base,
            data={"upload_phase": "start", "access_token": page_token},
            timeout=30,
        )
        start.raise_for_status()
        video_id = start.json().get("video_id", "")
        finish = requests.post(
            base,
            data={
                "upload_phase": "finish",
                "video_id": video_id,
                "file_url": req.public_media_url,
                "description": req.description,
                "video_state": "DRAFT" if req.privacy != "public" else "PUBLISHED",
                "access_token": page_token,
            },
            timeout=30,
        )
        finish.raise_for_status()
        return PublishResult(
            platform="facebook_reels",
            research_id=req.research_id,
            status="UPLOADED_DRAFT" if req.privacy != "public" else "PUBLISHED",
            dry_run=False,
            remote_id=str(video_id),
            privacy=req.privacy,
            message="Submitted Facebook Reel via Graph API.",
        )
    except Exception as exc:
        return PublishResult(
            platform="facebook_reels",
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            message=f"Facebook Reels error: {exc}",
        )
