from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

import visual_quality_gate

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "agent" / "system_config.json"
COLLECTOR_PATH = ROOT / "agent" / "topic_signal_collector.py"


def _load_build_search_topics():
    """Extract build_search_topics without running module-level I/O in collector."""
    source = COLLECTOR_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(COLLECTOR_PATH))
    func_node = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_search_topics"
    )
    module_ast = ast.Module(body=[func_node], type_ignores=[])
    namespace = {"re": __import__("re")}
    exec(compile(module_ast, str(COLLECTOR_PATH), "exec"), namespace)
    return namespace["build_search_topics"]


class Phase1ConfigAndAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    def test_editorial_mission_and_platforms_configured(self):
        channel = self.config["channel"]
        self.assertIn("what is new", channel["editorial_mission"].lower())
        self.assertIn("what does it do", channel["editorial_mission"].lower())
        self.assertIn("actually use it for", channel["editorial_mission"].lower())
        self.assertEqual(
            set(channel["target_platforms"]),
            {"youtube_long", "youtube_shorts", "instagram_reels", "tiktok", "facebook_reels"},
        )

    def test_guardrails_and_verification_gates_preserved(self):
        guardrails = self.config["channel_guardrails"]
        self.assertTrue(guardrails["niche_locked"])
        self.assertTrue(guardrails["never_auto_switch_channel_niche"])

        verification = self.config["verification"]
        self.assertGreaterEqual(verification["minimum_primary_sources"], 1)
        self.assertGreaterEqual(verification["minimum_independent_sources"], 2)
        self.assertGreaterEqual(verification["minimum_unique_independent_domains"], 2)
        self.assertFalse(verification["unverified_claims_allowed"])
        self.assertTrue(self.config["runtime"]["stop_on_quality_gate_failure"])

    def test_visual_qc_defaults_match_system_config(self):
        policy = self.config["visual_policy"]
        threshold, max_rate = visual_quality_gate._load_visual_qc_defaults()
        self.assertEqual(threshold, policy["near_duplicate_dhash_threshold"])
        self.assertEqual(max_rate, policy["near_duplicate_max_rate"])
        self.assertEqual(threshold, 10)
        self.assertEqual(max_rate, 0.05)

    def test_veo_cap_synced_with_ci(self):
        self.assertEqual(self.config["ai"]["video_generation"]["max_shots_per_video"], 3)

    def test_short_form_config_scaffolded_safely(self):
        short_form = self.config["short_form"]
        self.assertTrue(short_form["enabled"])
        self.assertTrue(short_form["require_verified_story"])
        self.assertEqual(short_form["resolution"], "1080x1920")
        self.assertEqual(short_form["aspect_ratio"], "9:16")

    def test_build_search_topics_prioritizes_practical_ai_developments(self):
        build_search_topics = _load_build_search_topics()
        queries = build_search_topics(["AI Tools", "AI Agents", "  "])
        self.assertTrue(queries)
        self.assertLessEqual(len(queries), 60)
        self.assertEqual(len(queries), len({q.lower() for q in queries}))

        joined = " | ".join(queries).lower()
        self.assertIn("what it does", joined)
        self.assertIn("how to use", joined)
        self.assertIn("use cases", joined)
        self.assertNotIn("funding business revenue", joined)


if __name__ == "__main__":
    unittest.main()
