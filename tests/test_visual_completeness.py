import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ai_video_generator
import fallback_visual_generator
import production_pipeline
import visual_quality_gate
from fallback_visual_generator import shots_needing_fallback
from visual_quality_gate import compare_shot_coverage, duplicate_rate_acceptable


class ShotCoverageTests(unittest.TestCase):
    def test_visual_qc_allows_small_near_duplicate_rate_but_rejects_repetitive_output(self):
        self.assertTrue(duplicate_rate_acceptable(112, 170))
        self.assertFalse(duplicate_rate_acceptable(20, 100))
        self.assertFalse(duplicate_rate_acceptable(1, 1))

    def test_quality_gate_detects_missing_shot_49(self):
        expected = list(range(1, 113))
        actual = [number for number in expected if number != 49]

        coverage = compare_shot_coverage(expected, actual)

        self.assertEqual(coverage["missing_shots"], [49])
        self.assertEqual(coverage["expected_shot_count"], 112)
        self.assertEqual(coverage["actual_shot_count"], 111)

    def test_quality_gate_detects_duplicate_plan_numbers_and_extra_clips(self):
        coverage = compare_shot_coverage([1, 2, 2], [1, 2, 3])

        self.assertEqual(coverage["duplicate_plan_shots"], [2])
        self.assertEqual(coverage["extra_shots"], [3])
        self.assertEqual(coverage["missing_shots"], [])

    def test_visual_quality_gate_main_fails_and_reports_missing_planned_clip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = root / "plan.json"
            visuals = root / "production"
            report = visuals / "visual_quality_report.json"
            visuals.mkdir()
            plan.write_text(json.dumps({
                "shots": [{"shot_number": 1}, {"shot_number": 49}],
            }), encoding="utf-8")
            (visuals / "shot_001.mp4").write_bytes(b"x" * 20_000)

            with (
                patch.multiple(visual_quality_gate, PLAN=plan, VISUALS=visuals, REPORT=report),
                patch.object(visual_quality_gate, "duration", return_value=4.0),
                patch.object(visual_quality_gate, "frame_hash", return_value=b"distinct-frame-hash"),
            ):
                result = visual_quality_gate.main()

            qc_report = json.loads(report.read_text(encoding="utf-8"))

        self.assertEqual(result, 2)
        self.assertFalse(qc_report["pass"])
        self.assertEqual(qc_report["missing_shots"], [49])
        self.assertFalse(qc_report["coverage_complete"])

    def test_fallback_preserves_valid_stock_and_targets_missing_or_tiny_files(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "shot_001.mp4").write_bytes(b"x" * 20_000)
            (output / "shot_002.mp4").write_bytes(b"x" * 100)
            shots = [
                {"shot_number": 1},
                {"shot_number": 2},
                {"shot_number": 3},
            ]

            missing = shots_needing_fallback(shots, output)

        self.assertEqual([shot["shot_number"] for shot in missing], [2, 3])

    def test_fallback_rejects_invalid_shot_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                shots_needing_fallback([{"shot_number": 0}], Path(directory))

    def test_fallback_fills_only_missing_shots_and_updates_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = root / "plan.json"
            output = root / "production"
            temp_png = output / "_generated_png"
            manifest = output / "source_manifest.json"
            missing_file = output / "missing_visuals.json"
            fallback_report = output / "fallback_visual_report.json"
            output.mkdir()
            real_clip = output / "shot_001.mp4"
            original_bytes = b"p" * 20_000
            real_clip.write_bytes(original_bytes)
            plan.write_text(json.dumps({
                "shots": [
                    {"shot_number": 1, "estimated_duration": 4.0},
                    {"shot_number": 2, "estimated_duration": 3.5},
                ]
            }), encoding="utf-8")
            manifest.write_text(json.dumps({
                "version": "6.0",
                "shots": [{"shot_number": 1, "source": "Pexels", "pexels_id": "123"}],
            }), encoding="utf-8")
            missing_file.write_text(json.dumps({
                "count": 1,
                "shots": [{"shot_number": 2}],
                "requires_ai_fallback": True,
            }), encoding="utf-8")

            def fake_render(_png, outfile, _duration, _shot_number):
                outfile.write_bytes(b"f" * 20_000)

            with (
                patch.multiple(
                    fallback_visual_generator,
                    PLAN=plan,
                    OUT=output,
                    TMP=temp_png,
                    MANIFEST=manifest,
                    MISSING_FILE=missing_file,
                    FALLBACK_REPORT=fallback_report,
                ),
                patch.object(fallback_visual_generator, "make_png", return_value=root / "unused.png"),
                patch.object(fallback_visual_generator, "render_video", side_effect=fake_render),
            ):
                result = fallback_visual_generator.main()

            recorded = json.loads(manifest.read_text(encoding="utf-8"))["shots"]
            missing_after = json.loads(missing_file.read_text(encoding="utf-8"))
            self.assertEqual(result, 0)
            self.assertEqual(real_clip.read_bytes(), original_bytes)
            self.assertTrue((output / "shot_002.mp4").is_file())
            self.assertEqual([row["source"] for row in recorded], ["Pexels", "Original local motion graphic"])
            self.assertEqual(missing_after["count"], 0)
            self.assertEqual(missing_after["shots"], [])
            self.assertTrue(fallback_report.is_file())


class ProductionFallbackOrderTests(unittest.TestCase):
    def test_local_fallback_runs_after_veo_and_before_visual_qc(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = root / "research" / "final_story_selection" / "final_story_selection.json"
            selection.parent.mkdir(parents=True)
            selection.write_text(json.dumps({
                "selection_mode": "VERIFIED",
                "production_ready": True,
            }), encoding="utf-8")
            called = []

            def fake_run(script, **kwargs):
                called.append(script)
                return True

            with (
                patch.object(production_pipeline, "ROOT", root),
                patch.object(production_pipeline, "MAX_VISUAL_RETRIES", 0),
                patch.object(production_pipeline, "run", side_effect=fake_run),
                patch.dict("os.environ", {"PEXELS_API_KEY": "test-key"}),
            ):
                result = production_pipeline.main()

        self.assertEqual(result, 0)
        self.assertLess(called.index("ai_video_generator.py"), called.index("fallback_visual_generator.py"))
        self.assertLess(called.index("fallback_visual_generator.py"), called.index("visual_quality_gate.py"))

    def test_veo_quota_failure_is_detected_for_circuit_breaking(self):
        self.assertTrue(ai_video_generator.is_quota_exhausted_error(
            RuntimeError("Veo API failed (429): RESOURCE_EXHAUSTED quota exceeded")
        ))
        self.assertFalse(ai_video_generator.is_quota_exhausted_error(
            RuntimeError("Veo API failed (503): backend unavailable")
        ))


if __name__ == "__main__":
    unittest.main()
