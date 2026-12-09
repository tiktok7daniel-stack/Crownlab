"""Verify the repository's Python sources and run its offline unit tests."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = ("integration", "scripts", "tests")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-upstream", action="store_true",
                        help="Also validate localization against the checked-out upstream")
    args = parser.parse_args()
    files = sorted(path for directory in SOURCE_DIRS
                   for path in (ROOT / directory).rglob("*.py"))
    for path in files:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"python_files_parsed": len(files), "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "skipped": len(result.skipped), "upstream_localization_checked": False,
              "live_game_connected": False}
    if not result.wasSuccessful():
        print(json.dumps(report, indent=2))
        return 1
    if args.check_upstream:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "apply_english.py"),
                        "--check"], cwd=ROOT, check=True)
        report["upstream_localization_checked"] = True
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
