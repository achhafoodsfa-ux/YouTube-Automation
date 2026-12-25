from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import publish_dispatcher
from publishers.base import PublishGateError, PublishLedger, PublishResult


class PublishersTests(unittest.TestCase):
    def _package(self, *, publish_ready: bool = True, selection_mode: str = "VERIFIED") -> dict:
        return {
            "publish_ready": publish_ready,
            "selection_mode": selection_mode,
            "research_id": "VR-200",
            "master_video": "output/shorts/short_master_9x16.mp4",
            "platforms": {
                "youtube_shorts": {"title": "New AI Tool #Shorts", "description": "Desc", "tags": ["AI"]},
                "instagram_reels": {"caption": "IG caption"},
                "tiktok": {"title": "TikTok title", "description": "TT desc"},
                "facebook_reels": {"description": "FB desc"},
            },
        }

    def test_blocks_unverified_and_failed_qc(self):
        with self.assertRaises(PublishGateError):
            publish_dispatcher.dispatch_package(
                self._package(publish_ready=False), platforms=["youtube_shorts"], dry_run=True
            )
        with self.assertRaises(PublishGateError):
            publish_dispatcher.dispatch_package(
                self._package(selection_mode="DEMO_PREVIEW"), platforms=["youtube_shorts"], dry_run=True
            )
        with self.assertRaises(PublishGateError):
            publish_dispatcher.dispatch_package(
                self._package(), platforms=["youtube_shorts"], qc_report={"pass": False}, dry_run=True
            )

    def test_dry_run_dispatches_all_platforms_and_records_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = PublishLedger(Path(td) / "ledger.json")
            results = publish_dispatcher.dispatch_package(
                self._package(),
                platforms=["youtube_shorts", "instagram_reels", "tiktok", "facebook_reels"],
                dry_run=True,
                qc_report={"pass": True},
                ledger=ledger,
            )
            self.assertEqual(len(results), 4)
            self.assertTrue(all(r.status == "DRY_RUN" and r.dry_run for r in results))
            self.assertTrue((Path(td) / "ledger.json").exists())

    def test_duplicate_live_upload_is_skipped(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = PublishLedger(Path(td) / "ledger.json")
            ledger.record(
                PublishResult(
                    platform="youtube_shorts",
                    research_id="VR-200",
                    status="UPLOADED_DRAFT",
                    dry_run=False,
                )
            )
            results = publish_dispatcher.dispatch_package(
                self._package(),
                platforms=["youtube_shorts"],
                dry_run=False,
                qc_report={"pass": True},
                ledger=ledger,
            )
            self.assertEqual(results[0].status, "SKIPPED_DUPLICATE")


if __name__ == "__main__":
    unittest.main()
