import unittest
from integration.evaluate_vision import evaluate, match_units


def unit(x=1, cls=2, bel=0):
    return {"xy": [x, 2], "cls": cls, "bel": bel}


def state(units=None, cards=None, elixir=5):
    return {"unit_infos": [unit()] if units is None else units,
            "cards": [1, 2, 3, 4, 5] if cards is None else cards,
            "elixir": elixir}


class VisionEvaluationTests(unittest.TestCase):
    def test_exact(self):
        result = evaluate({0: state()}, {0: state()})
        self.assertEqual(result["unit_f1"], 1)
        self.assertEqual(result["card_slot_accuracy_all"], 1)
        self.assertEqual(result["elixir_mae_observed"], 0)

    def test_missing_frame_counts_as_miss(self):
        result = evaluate({}, {0: state()})
        self.assertEqual(result["unit_fn"], 1)
        self.assertEqual(result["card_slot_accuracy_all"], 0)
        self.assertEqual(result["elixir_coverage"], 0)
        self.assertIsNone(result["elixir_mae_observed"])

    def test_wrong_side_and_duplicate(self):
        result = evaluate({0: state([unit(), unit(), unit(bel=1)])}, {0: state()})
        self.assertEqual((result["unit_tp"], result["unit_fp"]), (1, 2))

    def test_maximum_matching(self):
        self.assertEqual(len(match_units([unit(1.4), unit(1)], [unit(1), unit(2)], .7)), 2)

    def test_elixir_and_card_error(self):
        result = evaluate({0: state(cards=[1, 2, 3, 4, 0], elixir=7)}, {0: state()})
        self.assertEqual(result["card_slot_accuracy_all"], .8)
        self.assertEqual(result["elixir_mae_observed"], 2)

    def test_invalid_truth_rejected(self):
        with self.assertRaises(ValueError):
            evaluate({}, {0: state([{"cls": 2}])})

    def test_empty_annotation_rejected(self):
        with self.assertRaises(ValueError):
            evaluate({}, {})


if __name__ == "__main__":
    unittest.main()
