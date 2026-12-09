import unittest
from integration.export_recorded_video import compact_state, plain, summarize, percentile


class RecordedVideoTests(unittest.TestCase):
    def test_removes_image_crops(self):
        state = compact_state({"time": 12, "elixir": 5, "cards": [1, 2, 3, 4, 5],
                               "unit_infos": [{"xy": (2, 3), "cls": 4, "bel": 0, "body": "image"}]})
        self.assertEqual(state["unit_infos"], [{"xy": [2, 3], "cls": 4, "bel": 0}])

    def test_missing_values_remain_missing(self):
        self.assertIsNone(compact_state({})["unit_infos"])
        self.assertIsNone(plain(float("nan")))

    def test_numpy_like_value(self):
        class Array:
            def tolist(self):
                return [1, 2]
        self.assertEqual(plain(Array()), [1, 2])

    def test_summary(self):
        rows = [{"processing_ms": 10, "audit": {"structurally_valid": True}},
                {"processing_ms": 30, "audit": {"structurally_valid": False}}]
        result = summarize(rows, 1)
        self.assertEqual(result["mean_processing_ms"], 20)
        self.assertEqual(result["p95_processing_ms"], 30)
        self.assertEqual(result["frames_structurally_valid"], 1)
        self.assertEqual(result["frames_skipped_by_upstream"], 1)
        self.assertFalse(result["policy_ready"])

    def test_empty_summary(self):
        self.assertIsNone(percentile([], 0.95))
        self.assertEqual(summarize([], 0)["frames_exported"], 0)


if __name__ == "__main__":
    unittest.main()
