import unittest
from pathlib import Path
from unittest.mock import patch

import video_assembler


class FFprobeDurationTests(unittest.TestCase):
    @patch("video_assembler.subprocess.check_output", return_value="42.125\n")
    def test_returns_parsed_duration(self, check_output):
        media = Path("voiceover.mp3")

        self.assertEqual(video_assembler.ffprobe_duration(media), 42.125)
        self.assertEqual(check_output.call_args.args[0][-1], str(media))

    @patch("video_assembler.subprocess.check_output", return_value="not-a-duration\n")
    def test_rejects_invalid_duration_output(self, _check_output):
        with self.assertRaisesRegex(ValueError, "invalid duration"):
            video_assembler.ffprobe_duration(Path("voiceover.mp3"))

    @patch("video_assembler.subprocess.check_output", return_value="nan\n")
    def test_rejects_non_finite_duration(self, _check_output):
        with self.assertRaisesRegex(ValueError, "non-positive or non-finite"):
            video_assembler.ffprobe_duration(Path("voiceover.mp3"))


if __name__ == "__main__":
    unittest.main()
