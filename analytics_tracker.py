"""Cross-platform performance analytics ledger and editorial learning summary.

Tracks metrics across YouTube Long, YouTube Shorts, Instagram Reels, TikTok,
and Facebook Reels. Performance insights influence future editorial hooks/angles
only — they NEVER weaken or bypass factual verification gates.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "analytics" / "studio_metrics.db"


class AnalyticsTracker:
    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS video_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    research_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    angle TEXT DEFAULT '',
                    views INTEGER DEFAULT 0,
                    impressions INTEGER DEFAULT 0,
                    ctr REAL DEFAULT 0.0,
                    avg_view_duration_sec REAL DEFAULT 0.0,
                    retention_pct REAL DEFAULT 0.0,
                    likes INTEGER DEFAULT 0,
                    comments INTEGER DEFAULT 0,
                    shares INTEGER DEFAULT 0,
                    saves INTEGER DEFAULT 0
                )
                """
            )
            conn.commit()

    def record_metrics(
        self,
        *,
        platform: str,
        research_id: str,
        title: str,
        angle: str = "",
        views: int = 0,
        impressions: int = 0,
        ctr: float = 0.0,
        avg_view_duration_sec: float = 0.0,
        retention_pct: float = 0.0,
        likes: int = 0,
        comments: int = 0,
        shares: int = 0,
        saves: int = 0,
    ) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                INSERT INTO video_metrics (
                    recorded_at, platform, research_id, title, angle,
                    views, impressions, ctr, avg_view_duration_sec, retention_pct,
                    likes, comments, shares, saves
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    platform,
                    research_id,
                    title,
                    angle,
                    int(views),
                    int(impressions),
                    float(ctr),
                    float(avg_view_duration_sec),
                    float(retention_pct),
                    int(likes),
                    int(comments),
                    int(shares),
                    int(saves),
                ),
            )
            conn.commit()

    def platform_summary(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT
                    platform,
                    COUNT(*) AS entries,
                    SUM(views) AS total_views,
                    AVG(ctr) AS avg_ctr,
                    AVG(retention_pct) AS avg_retention,
                    SUM(likes + comments + shares + saves) AS total_engagement
                FROM video_metrics
                GROUP BY platform
                ORDER BY total_views DESC
                """
            ).fetchall()
        return [
            {
                "platform": r[0],
                "entries": r[1],
                "total_views": r[2] or 0,
                "avg_ctr": round(float(r[3] or 0.0), 2),
                "avg_retention_pct": round(float(r[4] or 0.0), 2),
                "total_engagement": r[5] or 0,
            }
            for r in rows
        ]

    def export_report(self, output_path: Path | None = None) -> dict[str, Any]:
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "policy": "Performance data informs future topic/hook strategy only; never overrides factual verification.",
            "platforms": self.platform_summary(),
        }
        if output_path is not None:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report


if __name__ == "__main__":
    tracker = AnalyticsTracker()
    print(json.dumps(tracker.export_report(), indent=2))
