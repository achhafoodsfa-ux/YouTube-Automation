import unittest

import render_quality_gate


class RenderDurationGateTests(unittest.TestCase):
    def test_rejects_video_shorter_than_minimum(self):
        issues = render_quality_gate.duration_range_issues(183.53, 480, 1200)
        self.assertEqual(len(issues), 1)
        self.assertIn("video_too_short=183.53s", issues[0])

    def test_accepts_duration_within_configured_range(self):
        self.assertEqual(render_quality_gate.duration_range_issues(600, 480, 1200), [])

    def test_rejects_video_longer_than_maximum(self):
        issues = render_quality_gate.duration_range_issues(1300, 480, 1200)
        self.assertEqual(len(issues), 1)
        self.assertIn("video_too_long=1300.00s", issues[0])


if __name__ == "__main__":
    unittest.main()
