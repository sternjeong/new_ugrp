import unittest

from backend.app.core.pvq import score_pvq


class ScoringTests(unittest.TestCase):
    def test_centering_preserves_negative_relative_priorities(self):
        responses = [1] * 57
        for item_id in (1, 23, 39):
            responses[item_id - 1] = 6
        result = score_pvq(responses, form_id="pvq-rr-ko-male-2014")
        self.assertEqual(result["status"], "complete")
        self.assertAlmostEqual(result["mrat"], 24 / 19)
        self.assertEqual(len(result["values"]), 19)
        thought = result["values"]["self_direction_thought"]
        self.assertEqual(thought["raw"], 6)
        self.assertAlmostEqual(thought["centered"], 90 / 19)
        for name, value in result["values"].items():
            if name != "self_direction_thought":
                self.assertEqual(value["raw"], 1)
                self.assertAlmostEqual(value["centered"], -5 / 19)
        self.assertEqual(result["responses"], responses)
        responses[0] = 2
        self.assertEqual(result["responses"][0], 6)
        self.assertEqual(result["form_id"], "pvq-rr-ko-male-2014")
        self.assertEqual(len(result["source_sha256"]), 64)
        self.assertIn("scoring_version", result)

    def test_every_item_contributes_to_its_documented_value(self):
        # Schwartz PVQ-RR 19가치 채점 키를 독립적으로 대조한다.
        expected = [
            "self_direction_thought", "security_societal", "hedonism",
            "conformity_interpersonal", "universalism_concern", "power_dominance",
            "humility", "universalism_nature", "face", "stimulation",
            "benevolence_caring", "power_resources", "security_personal",
            "universalism_tolerance", "conformity_rules", "self_direction_action",
            "achievement", "tradition", "benevolence_dependability",
            "power_resources", "universalism_nature", "conformity_interpersonal",
            "self_direction_thought", "face", "benevolence_caring",
            "security_personal", "benevolence_dependability", "stimulation",
            "power_dominance", "self_direction_action", "conformity_rules",
            "achievement", "tradition", "universalism_tolerance", "security_societal",
            "hedonism", "universalism_concern", "humility", "self_direction_thought",
            "tradition", "power_dominance", "conformity_rules", "stimulation",
            "power_resources", "universalism_nature", "hedonism", "benevolence_caring",
            "achievement", "face", "security_societal", "conformity_interpersonal",
            "universalism_concern", "security_personal", "humility",
            "benevolence_dependability", "self_direction_action", "universalism_tolerance",
        ]
        for index, dimension in enumerate(expected):
            with self.subTest(item_id=index + 1):
                responses = [1] * 57
                responses[index] = 4
                values = score_pvq(responses, form_id="pvq-rr-en-female")["values"]
                self.assertEqual(values[dimension]["raw"], 2)
                self.assertEqual(sum(v["raw"] for v in values.values()), 20)

    def test_uniform_responses_flag_review_without_inventing_a_type(self):
        result = score_pvq([4] * 57, form_id="pvq-rr-ko-female-2014")
        self.assertEqual(result["mrat"], 4)
        self.assertEqual(result["quality_flags"], ["uniform_responses"])
        self.assertTrue(all(v["centered"] == 0 for v in result["values"].values()))

    def test_missing_responses_are_not_imputed_or_scored(self):
        responses = [3] * 57
        responses[0] = responses[56] = None
        result = score_pvq(responses, form_id="pvq-rr-en-male")
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["missing_item_ids"], [1, 57])
        self.assertIsNone(result["mrat"])
        self.assertIsNone(result["values"])
        self.assertEqual(result["answered_count"], 55)

    def test_invalid_responses_are_not_silently_coerced(self):
        for invalid in (True, False, 0, 7, -1, 2.0, "3", {}, []):
            with self.subTest(invalid=invalid):
                responses = [3] * 57
                responses[12] = invalid
                with self.assertRaises(ValueError):
                    score_pvq(responses, form_id="pvq-rr-en-male")

    def test_wrong_length_or_unknown_form_is_rejected(self):
        for responses in ([], [3] * 56, [3] * 58, "3" * 57):
            with self.assertRaises(ValueError):
                score_pvq(responses, form_id="pvq-rr-en-male")
        with self.assertRaises(ValueError):
            score_pvq([3] * 57, form_id="unregistered-form")


if __name__ == "__main__":
    unittest.main()
