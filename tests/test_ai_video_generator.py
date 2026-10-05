import json
import tempfile
import unittest
from pathlib import Path

import ai_video_generator


class VeoDurationTests(unittest.TestCase):
    def test_selects_only_supported_discrete_durations(self):
        self.assertEqual(ai_video_generator.veo_duration_for(2.5), 4)
        self.assertEqual(ai_video_generator.veo_duration_for(4.0), 4)
        self.assertEqual(ai_video_generator.veo_duration_for(5.0), 4)
        self.assertEqual(ai_video_generator.veo_duration_for(5.5), 6)
        self.assertEqual(ai_video_generator.veo_duration_for(6.0), 6)
        self.assertEqual(ai_video_generator.veo_duration_for(8.0), 8)

    def test_invalid_duration_defaults_to_four_seconds(self):
        self.assertEqual(ai_video_generator.veo_duration_for("invalid"), 4)

    def test_veo_replacement_updates_only_that_shots_source_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest_path = Path(directory) / "source_manifest.json"
            manifest_path.write_text(json.dumps({
                "version": "6.0",
                "shots": [
                    {"shot_number": 49, "source": "Pexels", "pexels_id": "old"},
                    {"shot_number": 50, "source": "Pexels", "pexels_id": "keep"},
                ],
            }), encoding="utf-8")

            ai_video_generator.record_veo_source(49, 4, "abc123", manifest_path)

            rows = json.loads(manifest_path.read_text(encoding="utf-8"))["shots"]

        self.assertEqual(len(rows), 2)
        shot49 = next(row for row in rows if row["shot_number"] == 49)
        shot50 = next(row for row in rows if row["shot_number"] == 50)
        self.assertEqual(shot49["source"], "Google Veo 3.1 Fast")
        self.assertEqual(shot49["sha256"], "abc123")
        self.assertEqual(shot50["source"], "Pexels")


if __name__ == "__main__":
    unittest.main()
