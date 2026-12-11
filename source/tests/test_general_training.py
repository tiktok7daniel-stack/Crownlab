"""Saved CRForge training runs remain understandable and resumable."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from royale import general_training as training


class GeneralTrainingRunsTest(unittest.TestCase):
    def test_lists_checkpoint_with_last_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(training, "RUNS", Path(tmp)):
            run = Path(tmp) / "model_one"
            run.mkdir()
            (run / "policy.pt").write_bytes(b"checkpoint")
            (run / "run.json").write_text(json.dumps({"decks": ["starter", "hog"], "opponent": "self", "eval_opponent": "random", "device": "cuda"}))
            (run / "curve.csv").write_text("update,deck,decisions,seconds,episodes,wins,losses,draws,truncated,win_rate\n"
                                             "10,starter,1000,5,8,2,6,0,0,.25\n"
                                             "10,hog,1000,5,8,3,5,0,0,.375\n")
            rows = training.list_runs()
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0]["name"], rows[0]["last_update"], rows[0]["opponent"]),
                             ("model_one", 10, "self"))
            self.assertEqual(rows[0]["evaluations"]["hog"]["wins"], 3)
            self.assertEqual(rows[0]["evaluations"]["hog"]["opponent"], "random")
            self.assertEqual(rows[0]["history"]["starter"][0]["update"], 10)

    def test_resume_rejects_changed_selfplay_settings(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(training, "RUNS", Path(tmp)), \
             patch.object(training, "_paths", return_value=(Path("python"), Path("install"), Path("17.456.tables"))):
            run = Path(tmp) / "model_one"
            run.mkdir()
            (run / "policy.pt").write_bytes(b"checkpoint")
            (run / "run.json").write_text(json.dumps({"decks": ["starter", "hog"], "opponent": "self", "device": "cuda"}))
            with self.assertRaisesRegex(ValueError, "original decks, opponent and device"):
                training.start("cuda", "model_one", resume=True, decks="starter,hog", opponent="scripted")

    def test_new_run_cannot_overwrite_its_source_checkpoint(self):
        with self.assertRaisesRegex(ValueError, "different name"):
            training.start("cuda", "model_one", init_from="model_one")


if __name__ == "__main__":
    unittest.main()
