import os
import tempfile
import unittest
from unittest.mock import patch

import script_generator


class ScriptLengthTests(unittest.TestCase):
    def test_long_form_preflight_rejects_too_few_verified_facts(self):
        with patch.object(script_generator, "MIN_VERIFIED_FACTS", 5):
            self.assertFalse(
                script_generator.has_sufficient_verified_facts(
                    {"evidence": {"verified_facts": ["one verified fact"]}}
                )
            )
            self.assertTrue(
                script_generator.has_sufficient_verified_facts(
                    {"evidence": {"verified_facts": ["fact one", "fact two", "fact three", "fact four", "fact five"]}}
                )
            )

    def test_stale_script_is_removed_before_regeneration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "generated_script.txt")
            with open(path, "w", encoding="utf-8") as file:
                file.write("stale script from a previous run")
            with patch.object(script_generator, "OUTPUT_FILE", path):
                script_generator.remove_stale_output()
            self.assertFalse(os.path.exists(path))

    def test_short_draft_is_expanded_and_validated(self):
        draft = "one two three"
        full_script = "one two three four five"
        with patch.multiple(
            script_generator,
            MIN_WORDS=5,
            MAX_WORDS=6,
            GENERATION_ATTEMPTS=3,
        ):
            with patch.object(
                script_generator,
                "call_ollama",
                side_effect=[draft, full_script],
            ) as call_ollama:
                result = script_generator.generate_valid_script("Test story", "Verified evidence")

        self.assertEqual(result, full_script)
        self.assertEqual(call_ollama.call_count, 2)
        self.assertIn(draft, call_ollama.call_args_list[1].args[0])

    def test_repeated_short_drafts_are_rejected(self):
        with patch.multiple(
            script_generator,
            MIN_WORDS=5,
            MAX_WORDS=6,
            GENERATION_ATTEMPTS=2,
        ):
            with patch.object(script_generator, "call_ollama", return_value="one two") as call_ollama:
                result = script_generator.generate_valid_script("Test story", "Verified evidence")

        self.assertIsNone(result)
        self.assertEqual(call_ollama.call_count, 2)

    def test_insufficient_evidence_response_is_rejected(self):
        with patch.object(
            script_generator,
            "call_ollama",
            return_value="INSUFFICIENT_EVIDENCE",
        ):
            self.assertIsNone(
                script_generator.generate_valid_script("Test story", "Verified evidence")
            )


if __name__ == "__main__":
    unittest.main()
