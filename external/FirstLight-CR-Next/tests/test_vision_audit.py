import unittest
from integration.vision_audit import audit
from integration.replay_observation import validate_record


class VisionAuditTests(unittest.TestCase):
    def test_structural_state_is_not_policy_ready(self):
        result = audit({"time": 12, "elixir": 5, "cards": [1, 2, 3, 4, 5],
                        "unit_infos": [{"xy": [5.0, 6.0], "cls": 3, "bel": 0}]})
        self.assertTrue(result["structurally_valid"])
        self.assertFalse(result["policy_ready"])
        self.assertFalse(result["live_game_connected"])

    def test_invalid_state(self):
        self.assertFalse(audit({"time": -1, "elixir": -1, "cards": [], "unit_infos": []})["structurally_valid"])

    def test_nonfinite_coordinate(self):
        result = audit({"time": 12, "elixir": 5, "cards": [1, 2, 3, 4, 5],
                        "unit_infos": [{"xy": [float("nan"), 6], "cls": 3, "bel": 0}]})
        self.assertFalse(result["structurally_valid"])

    def test_rejects_missing_annotation(self):
        with self.assertRaises(ValueError):
            validate_record({"source": "katacr-recorded-state"}, lambda x: x)

    def test_rejects_incomplete_contract(self):
        with self.assertRaises(ValueError):
            validate_record({"source": "annotated_offline_replay",
                             "observation": {"tier": "fair", "owner": 0}}, lambda x: x)


if __name__ == "__main__":
    unittest.main()
