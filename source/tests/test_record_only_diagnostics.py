"""Synthetic, record-only diagnostics. No emulator, game, or process-memory access."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from royale.live_session import LiveSession


class RecordOnlyDiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.session = LiveSession(clock=lambda: 10.0)
        self.session.begin("fixture", "none", "record", [], record_only=True)
        self.image = np.full((32, 16, 3), 127, dtype=np.uint8)

    def capture(self, received=10.0, device="fixture", image=None):
        return self.session.capture(1, received, self.image if image is None else image,
                                    device, "synthetic")

    def test_record_only_never_reports_input_enabled(self):
        self.assertTrue(self.capture())
        self.assertTrue(self.session.snapshot()["record_only"])
        self.assertEqual(self.session.input_reason(), "Just record: input disabled")

    def test_stop_clears_observation(self):
        self.assertTrue(self.capture())
        self.session.stop()
        state = self.session.snapshot()
        self.assertFalse(state["active"])
        self.assertIsNone(state["frame"])
        self.assertEqual(state["memory"]["status"], "stopped")

    def test_invalid_images_are_rejected(self):
        for image in (np.zeros_like(self.image), np.zeros((32, 16), dtype=np.uint8)):
            with self.subTest(shape=image.shape):
                self.assertFalse(self.capture(image=image))
                self.assertIsNone(self.session.snapshot()["frame"])

    def test_stale_and_nonfinite_timestamps_are_rejected(self):
        for timestamp in (8.0, 11.0, float("nan"), float("inf")):
            with self.subTest(timestamp=timestamp):
                self.assertFalse(self.capture(received=timestamp))
                self.assertIsNone(self.session.snapshot()["frame"])

    def test_snapshot_is_not_memory_validation(self):
        self.assertTrue(self.capture())
        state = self.session.snapshot()
        self.assertEqual(state["memory"]["status"], "idle")
        self.assertEqual(state["frame"]["source"], "synthetic")


if __name__ == "__main__":
    unittest.main()
