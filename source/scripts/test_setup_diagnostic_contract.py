"""Read-only setup diagnostics contracts; synthetic records only."""
import ast
import re
from pathlib import Path
import unittest

SOURCE=Path(__file__).resolve().parents[1]
def extract():
    p=SOURCE/"src/royale/setup_check.py"
    tree=ast.parse(p.read_text(encoding="utf-8"))
    names={"display_ok","display_profile_ok","parse_last_exit"}
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    env={"re":re,"GAME":"com.supercell.clashroyale"}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(p),"exec"),env)
    return env
class SetupDiagnosticContracts(unittest.TestCase):
    def test_profile_matches_display_apply_ranges(self):
        f=extract()["display_profile_ok"]
        for vals in ((720,1280,240),(1080,1920,270),(540,960,120)):
            self.assertTrue(f(*vals))
        for vals in ((1920,1080,270),(720,1280,None),(720,1280,641),(720,1280,True),(539,958,240),(2169,3856,240)):
            self.assertFalse(f(*vals))
    def test_latest_exact_package_exit_only(self):
        f=extract()["parse_last_exit"]
        fixture="""ApplicationExitInfo #0:
 timestamp=2026-12-10 10:00:00.100 pid=12 process=com.supercell.clashroyale reason=10 (USER REQUESTED) description=private
 ApplicationExitInfo #1:
 timestamp=2026-12-10 09:00:00.100 pid=11 process=com.supercell.clashroyale reason=4 (APP CRASH)
 ApplicationExitInfo #0:
 timestamp=2026-12-10 11:00:00.100 pid=13 process=other.app reason=5 (APP CRASH)
"""
        self.assertEqual(f(fixture),{"reason":"User requested","time":"2026-12-10 10:00:00.100","code":10})
        self.assertIsNone(f("permission denied"))
        self.assertIsNone(f("ApplicationExitInfo #0: timestamp=2026-12-10 10:00:00.100 process=com.supercell.clashroyale:worker reason=4"))
        self.assertEqual(f("ApplicationExitInfo #0: timestamp=2026-12-10 10:00:00.100 process=com.supercell.clashroyale reason=6")["reason"],"Not responding (ANR)")
