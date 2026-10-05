import unittest

import youtube_metadata_generator


class MetadataPublicationGateTests(unittest.TestCase):
    def test_verified_story_can_be_publish_ready(self):
        selection = {
            "selection_mode": "VERIFIED",
            "publish_allowed": True,
            "selected_story": {"selection_mode": "VERIFIED"},
        }
        self.assertTrue(youtube_metadata_generator.selection_is_publishable(selection))
        self.assertIn("PUBLISH-READY", youtube_metadata_generator.package_status(selection))

    def test_demo_preview_cannot_be_publish_ready(self):
        selection = {
            "selection_mode": "DEMO_PREVIEW",
            "publish_allowed": False,
            "selected_story": {"selection_mode": "DEMO_PREVIEW", "publish_allowed": False},
        }
        self.assertFalse(youtube_metadata_generator.selection_is_publishable(selection))
        status = youtube_metadata_generator.package_status(selection)
        self.assertIn("DEMO PREVIEW ONLY", status)
        self.assertIn("NOT APPROVED FOR PUBLICATION OR UPLOAD", status)

    def test_missing_publication_approval_defaults_to_preview(self):
        self.assertFalse(youtube_metadata_generator.selection_is_publishable({"selected_story": {}}))

    def test_visual_credits_name_only_sources_present_in_manifest(self):
        credits = youtube_metadata_generator.visual_credit_text({
            "shots": [
                {"shot_number": 1, "source": "Pexels", "photographer": "A Photographer"},
                {"shot_number": 2, "source": "Google Veo 3.1 Fast"},
                {"shot_number": 3, "source": "Original local motion graphic"},
            ]
        })

        self.assertIn("Pexels API", credits)
        self.assertIn("A Photographer", credits)
        self.assertIn("Google Veo 3.1 Fast", credits)
        self.assertIn("original locally generated motion graphics", credits)

    def test_visual_credits_do_not_claim_pexels_when_no_stock_is_used(self):
        credits = youtube_metadata_generator.visual_credit_text({
            "shots": [{"shot_number": 49, "source": "Original local motion graphic"}]
        })

        self.assertNotIn("Pexels API", credits)
        self.assertIn("original locally generated motion graphics", credits)


if __name__ == "__main__":
    unittest.main()
