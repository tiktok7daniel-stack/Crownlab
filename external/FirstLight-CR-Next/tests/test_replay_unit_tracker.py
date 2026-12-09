"""Port the five tracker tests from royale-selfplay-lab (offline synthetic detections)."""
import unittest

try:
    import numpy
except ImportError:
    raise unittest.SkipTest('NumPy is required for replay tracking')

from integration.replay_unit_tracker import Det, UnitTracker

class TrackerTest(unittest.TestCase):
    def test_walking_unit_keeps_its_id_and_speed(self):
        tr = UnitTracker()
        ids = []
        for i in range(6):
            out = tr.update([Det("knight", 5.0, 3.0 + 0.2 * i, 0.8, "own")], t=i * 0.2)
            ids.append(out[0].id)
        self.assertEqual(len(set(ids)), 1)
        snap = tr.snapshot(1.0)
        self.assertAlmostEqual(snap[0]["vy"], 1.0, delta=0.3)
        self.assertEqual(snap[0]["side"], "own")

    def test_two_knights_side_by_side_stay_apart(self):
        tr = UnitTracker()
        for i in range(4):
            out = tr.update([Det("knight", 4.0, 10.0 - 0.1 * i, 0.9, "enemy"),
                             Det("knight", 6.0, 10.0 - 0.1 * i, 0.9, "enemy")], t=i * 0.2)
        self.assertNotEqual(out[0].id, out[1].id)
        self.assertEqual(len(tr.tracks), 2)

    def test_doubtful_box_does_not_open_a_track(self):
        tr = UnitTracker()
        self.assertEqual(tr.update([Det("archer", 5, 5, 0.3, "own")], t=0.0), [None])
        self.assertEqual(tr.tracks, [])

    def test_track_dropped_after_keep(self):
        tr = UnitTracker()
        tr.update([Det("giant", 9, 20, 0.9, "enemy")], t=0.0)
        tr.update([], t=1.5)
        self.assertEqual(tr.tracks, [])

    def test_side_from_birth_half(self):
        tr = UnitTracker()
        tr.update([Det("musketeer", 9, 25, 0.9, None)], t=0.0)
        self.assertEqual(tr.tracks[0].side, "enemy")
