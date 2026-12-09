import unittest
from types import SimpleNamespace
from integration.benchmark_policy import latency_stats, validate_schedule


def observation(tick, owner=0, episode="a", ended=False):
    return SimpleNamespace(tick=tick, owner=owner, ruleset_id="test",
                           episode_id=episode, truncated=False,
                           terminal=SimpleNamespace(ended=ended))


class PolicyBenchmarkTests(unittest.TestCase):
    def test_stats(self):
        result = latency_stats([10, 20, 30, 40])
        self.assertEqual(result["mean_ms"], 25)
        self.assertEqual(result["median_ms"], 25)
        self.assertEqual(result["p95_ms"], 40)

    def test_empty_stats(self):
        self.assertIsNone(latency_stats([])["p95_ms"])

    def test_invalid_latency(self):
        with self.assertRaises(ValueError):
            latency_stats([float("nan")])

    def test_schedule(self):
        self.assertEqual(validate_schedule([observation(t) for t in (0, 5, 85, 90, 95, 100)]), 3)

    def test_gap(self):
        with self.assertRaises(ValueError):
            validate_schedule([observation(t) for t in (0, 90, 100)])

    def test_episode_switch(self):
        with self.assertRaises(ValueError):
            validate_schedule([observation(0), observation(90, episode="b")])

    def test_terminal(self):
        with self.assertRaises(ValueError):
            validate_schedule([observation(0), observation(90, ended=True)])


if __name__ == "__main__":
    unittest.main()
