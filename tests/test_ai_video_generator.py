import unittest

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


if __name__ == "__main__":
    unittest.main()
