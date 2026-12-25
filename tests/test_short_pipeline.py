from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import short_metadata_generator
import short_quality_gate
import short_script_generator
import short_video_assembler


class ShortPipelineTests(unittest.TestCase):
    def _verified_selection(self) -> dict:
        return {
            "production_ready": True,
            "selection_mode": "VERIFIED",
            "selected_story": {
                "research_id": "VR-100",
                "title": "New AI Coding Agent Released",
                "evidence": {
                    "verified_facts": [
                        "The tool automates multi-file edits inside local terminals.",
                        "It supports unit test verification before applying changes.",
                        "Users can review every diff before accepting updates.",
                    ]
                },
            },
        }

    def test_validate_selection_blocks_demo_and_unready(self):
        demo = self._verified_selection()
        demo["selection_mode"] = "DEMO_PREVIEW"
        ok, _ = short_script_generator.validate_selection_for_short(demo, allow_demo=False)
        self.assertFalse(ok)
        ok_demo, _ = short_script_generator.validate_selection_for_short(demo, allow_demo=True)
        self.assertTrue(ok_demo)

        unready = self._verified_selection()
        unready["production_ready"] = False
        ok_unready, _ = short_script_generator.validate_selection_for_short(unready)
        self.assertFalse(ok_unready)

    def test_grounded_fallback_script_uses_verified_facts(self):
        sel = self._verified_selection()
        facts = sel["selected_story"]["evidence"]["verified_facts"]
        text = short_script_generator.build_deterministic_short_script(
            sel["selected_story"]["title"], facts
        )
        self.assertIn("New AI Coding Agent Released", text)
        self.assertIn("multi-file edits", text)
        self.assertGreater(short_script_generator.word_count(text), 40)

    def test_vertical_captions_and_ffmpeg_command(self):
        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "short_captions.ass"
            short_video_assembler.generate_vertical_ass_captions(
                "One two three four five six seven eight nine.", 9.0, ass_path
            )
            content = ass_path.read_text(encoding="utf-8")
            self.assertIn("PlayResX: 1080", content)
            self.assertIn("PlayResY: 1920", content)
            self.assertIn("Dialogue: 0,", content)

            cmd = short_video_assembler.build_ffmpeg_vertical_cmd(
                input_video=Path(td) / "in.mp4",
                input_audio=Path(td) / "in.mp3",
                captions_ass=ass_path,
                output_video=Path(td) / "out.mp4",
            )
            self.assertIn("ffmpeg", cmd[0])
            self.assertTrue(any("loudnorm=I=-14.0" in part for part in cmd))
            self.assertTrue(any("1080:1920" in part for part in cmd))

    def test_short_quality_gate_validates_vertical_specs(self):
        issues = short_quality_gate.evaluate_short_metadata(
            width=1080,
            height=1920,
            duration=45.0,
            streams=["video", "audio"],
            captions_exists=True,
            captions_size=600,
        )
        self.assertEqual(issues, [])

        bad = short_quality_gate.evaluate_short_metadata(
            width=1920,
            height=1080,
            duration=90.0,
            streams=["video"],
            captions_exists=False,
            captions_size=0,
        )
        self.assertEqual(len(bad), 4)

    def test_multiplatform_metadata_package_gates_demo(self):
        sel = self._verified_selection()
        pkg = short_metadata_generator.build_multiplatform_package(sel, "Sample script.")
        self.assertTrue(pkg["publish_ready"])
        self.assertEqual(
            set(pkg["platforms"].keys()),
            {"youtube_shorts", "instagram_reels", "tiktok", "facebook_reels"},
        )
        sel["selection_mode"] = "DEMO_PREVIEW"
        demo_pkg = short_metadata_generator.build_multiplatform_package(sel, "Sample script.")
        self.assertFalse(demo_pkg["publish_ready"])


if __name__ == "__main__":
    unittest.main()
