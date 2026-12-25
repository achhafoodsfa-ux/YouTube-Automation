"""Official YouTube Data API v3 publisher (Long-Form & Shorts, draft/private first)."""

from __future__ import annotations

import os
from pathlib import Path

from publishers.base import PublishRequest, PublishResult

PLATFORM = "youtube"


def validate_youtube_request(req: PublishRequest) -> list[str]:
    issues: list[str] = []
    if not req.title.strip():
        issues.append("missing_title")
    if len(req.title) > 100:
        issues.append("title_exceeds_100_chars")
    if not Path(req.video_path).exists() and not req.dry_run:
        issues.append("video_file_missing")
    if req.privacy not in {"private", "unlisted", "public"}:
        issues.append(f"invalid_privacy={req.privacy}")
    return issues


def publish_youtube(req: PublishRequest) -> PublishResult:
    issues = validate_youtube_request(req)
    if issues:
        return PublishResult(
            platform=req.platform or PLATFORM,
            research_id=req.research_id,
            status="FAILED",
            dry_run=req.dry_run,
            privacy=req.privacy,
            message="Validation failed: " + ", ".join(issues),
        )

    if req.dry_run:
        return PublishResult(
            platform=req.platform or PLATFORM,
            research_id=req.research_id,
            status="DRY_RUN",
            dry_run=True,
            privacy=req.privacy,
            message=f"Would upload '{req.title}' via YouTube Data API v3 as privacy={req.privacy}.",
        )

    token = os.environ.get("YOUTUBE_OAUTH_REFRESH_TOKEN", "").strip()
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    if not (token and client_id and client_secret):
        return PublishResult(
            platform=req.platform or PLATFORM,
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            privacy=req.privacy,
            message="Missing YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_OAUTH_REFRESH_TOKEN.",
        )

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = Credentials(
            token=None,
            refresh_token=token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        youtube = build("youtube", "v3", credentials=creds)
        body = {
            "snippet": {
                "title": req.title[:100],
                "description": req.description,
                "tags": req.tags,
                "categoryId": "28",  # Science & Technology
            },
            "status": {
                "privacyStatus": req.privacy,
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(req.video_path, chunksize=-1, resumable=True)
        response = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
        remote_id = str(response.get("id", ""))
        status = "UPLOADED_DRAFT" if req.privacy != "public" else "PUBLISHED"
        return PublishResult(
            platform=req.platform or PLATFORM,
            research_id=req.research_id,
            status=status,
            dry_run=False,
            remote_id=remote_id,
            privacy=req.privacy,
            message="Uploaded via YouTube Data API v3.",
        )
    except Exception as exc:
        return PublishResult(
            platform=req.platform or PLATFORM,
            research_id=req.research_id,
            status="FAILED",
            dry_run=False,
            privacy=req.privacy,
            message=f"YouTube upload error: {exc}",
        )
