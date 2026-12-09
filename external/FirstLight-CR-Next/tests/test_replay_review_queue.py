import unittest
from scripts.replay_review_queue import build_queue


class ReplayReviewQueueTest(unittest.TestCase):
    def frame(self):
        return {"frame": 30, "time_seconds": 1.0,
                "hand": [{"card_id": 26000000}] * 4,
                "next_card": {"card_id": 26000001},
                "tower_hp_candidates": {"own_left": 1000},
                "manual_reference": None}

    def report(self, *frames):
        return {"live_game_connected": False, "frames": list(frames)}

    def test_complete_frame_not_queued(self):
        result = build_queue(self.report(self.frame()), "test")
        self.assertEqual(result["frames_queued"], 0)
        self.assertFalse(result["policy_ready"])

    def test_missing_values_queued_without_guessing(self):
        f = self.frame()
        f["hand"][1] = None
        f["next_card"] = None
        f["tower_hp_candidates"]["own_left"] = None
        result = build_queue(self.report(f), "test")
        self.assertEqual(result["items"][0]["missing_hand_slots"], [2])
        self.assertEqual(len(result["items"][0]["reasons"]), 3)
        self.assertFalse(result["items"][0]["verified"])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            build_queue(self.report(self.frame(), self.frame()), "test")

    def test_live_rejected(self):
        with self.assertRaises(ValueError):
            build_queue({"live_game_connected": True, "frames": [self.frame()]}, "test")

    def test_manual_reference_flagged(self):
        f = self.frame()
        f["manual_reference"] = {"hand": []}
        result = build_queue(self.report(f), "test")
        self.assertEqual(result["items"][0]["reasons"], ["manual_reference_available"])
