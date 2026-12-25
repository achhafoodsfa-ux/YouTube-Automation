from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import analytics_tracker
import studio_monitor


class AutomationAndAnalyticsTests(unittest.TestCase):
    def test_studio_lock_prevents_overlap_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as td:
            lock_path = Path(td) / "studio.lock"
            with studio_monitor.studio_lock(lock_path):
                self.assertTrue(lock_path.exists())
                with self.assertRaises(studio_monitor.RunLockError):
                    with studio_monitor.studio_lock(lock_path):
                        pass
            self.assertFalse(lock_path.exists())

    def test_log_studio_run_and_alert_format(self):
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "runs.jsonl"
            studio_monitor.log_studio_run(
                run_id="run-001",
                status="VERIFICATION_BLOCKED",
                stage="verification",
                details={"candidates": 15},
                log_path=log_path,
            )
            line = log_path.read_text(encoding="utf-8").strip()
            record = json.loads(line)
            self.assertEqual(record["run_id"], "run-001")
            self.assertEqual(record["status"], "VERIFICATION_BLOCKED")
            msg = studio_monitor.format_alert_message("run-001", "BLOCKED", "verification", "no verified story")
            self.assertIn("run-001", msg)
            self.assertFalse(studio_monitor.send_webhook_alert(msg, webhook_url=""))

    def test_analytics_tracker_aggregates_multiplatform_metrics(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "metrics.db"
            out_json = Path(td) / "report.json"
            tracker = analytics_tracker.AnalyticsTracker(db_path)
            tracker.record_metrics(
                platform="youtube_shorts",
                research_id="VR-1",
                title="AI Release",
                views=1200,
                ctr=6.5,
                retention_pct=78.0,
                likes=100,
                comments=12,
                shares=25,
                saves=40,
            )
            tracker.record_metrics(
                platform="tiktok",
                research_id="VR-1",
                title="AI Release",
                views=2500,
                retention_pct=65.0,
                likes=220,
                comments=18,
                shares=40,
            )
            report = tracker.export_report(out_json)
            self.assertTrue(out_json.exists())
            self.assertEqual(report["platforms"][0]["platform"], "tiktok")
            self.assertEqual(report["platforms"][0]["total_views"], 2500)
            self.assertIn("never overrides factual verification", report["policy"])


if __name__ == "__main__":
    unittest.main()
