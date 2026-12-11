"""Offline arithmetic contract; extracts the actual producer function without loading ONNX."""
import ast
import math
from pathlib import Path
import unittest

path=Path(__file__).resolve().parents[1]/"src/royale/policy_preview.py"
tree=ast.parse(path.read_text(encoding="utf-8"))
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="replay_scores")
env={"math":math}
exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),"exec"),env)
scores=env["replay_scores"]

class FakeArray:
    def __init__(self,row): self.row=row
    def __getitem__(self,key): return self.row[key[1]]

class ScoresTest(unittest.TestCase):
    def test_normalized_and_deduplicated(self):
        result=scores([0],FakeArray([0,1,2]),[1,2,2],{1:"A",2:"B"})
        self.assertAlmostEqual(result["play_probability"],.5)
        self.assertAlmostEqual(sum(x["probability"] for x in result["cards"]),1)
        self.assertEqual(len(result["cards"]),2)
        self.assertGreater(result["cards"][1]["probability"],result["cards"][0]["probability"])
    def test_extreme_scores_stable(self):
        for logit in (-1000,1000):
            r=scores([logit],FakeArray([0,1000,-1000]),[1,2],{1:"A",2:"B"})
            self.assertTrue(math.isfinite(r["play_probability"]))
            self.assertEqual(r["cards"][0]["probability"],1)
    def test_invalid_fails_closed(self):
        with self.assertRaises(ValueError): scores([float("nan")],FakeArray([0]),[],{})
        with self.assertRaises(ValueError): scores([0],FakeArray([float("inf")]),[0],{0:"A"})
    def test_empty_hand_not_invented(self):
        self.assertEqual(scores([0],FakeArray([]),[],{})["cards"],[])
if __name__=="__main__":unittest.main()
