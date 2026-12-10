"""Central independent test runner for a pinned, clean integrated checkout.

No installer execution, actual emulator, game, update, or release publication.
A green result means only the automated checks ran successfully.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, help="exact integrated commit")
    parser.add_argument("--report", required=True, type=Path, help="new report file outside checkout")
    parser.add_argument("--installed", type=Path)
    parser.add_argument("--expected-manifest", type=Path)
    parser.add_argument("--version", default="8.1.0")
    args = parser.parse_args()
    report = args.report.resolve()
    if report.is_relative_to(ROOT.resolve()) or report.exists() or not report.parent.is_dir():
        parser.error("report must be a new file in an existing directory outside checkout")
    if not re.fullmatch(r"[a-f0-9]{40}", args.commit) or git("rev-parse", "HEAD") != args.commit:
        parser.error("checkout does not match exact expected commit")
    if git("status", "--porcelain", "--untracked-files=normal"):
        parser.error("checkout must be clean (ignored dependency folders permitted)")
    if bool(args.installed) != bool(args.expected_manifest):
        parser.error("installed and expected-manifest must be provided together")
    rows = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

    def record(name, command=None, timeout=180, reason=None):
        started = time.monotonic()
        if command is None:
            row = {"name": name, "status": "BLOCKED", "reason": reason}
        else:
            try:
                proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                                      text=True, errors="replace", timeout=timeout)
                row = {"name": name, "status": "PASS" if proc.returncode == 0 else "FAIL",
                       "exit_code": proc.returncode}
                # Independent suites use only synthetic data. Retain only bounded output,
                # with checkout path redacted. Do not feed real settings/logs to this runner.
                row["output"] = (proc.stdout + proc.stderr).replace(str(ROOT), "<checkout>")[-24000:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                row = {"name": name, "status": "BLOCKED", "reason": type(exc).__name__}
        row["elapsed_seconds"] = round(time.monotonic() - started, 3)
        rows.append(row)
        print(row["status"], name, flush=True)

    for name in ("test_candidate_verifier.py", "test_baseline_regressions.py", "test_phase2_core.py", "test_signed_acceptance_edges.py"):
        record(name, [sys.executable, "-m", "unittest", "discover", "-s",
                      "source/tests/qa_independent", "-p", name, "-v"])
    node = shutil.which("node")
    for name, flags in (("bridge-regression.cjs", []),
                        ("deck-storage-regression.mjs", ["--experimental-strip-types", "--test"]),
                        ("job-polling-regression.mjs", ["--experimental-strip-types", "--test"])):
        record(name, [node, *flags, "source/scripts/qa/"+name] if node else None,
               reason="Node unavailable")
    ps = shutil.which("powershell.exe") or shutil.which("pwsh")
    deployment = ROOT / "source/scripts/deployment"
    record("deployment contracts",
           [ps, "-NoProfile", "-NonInteractive", "-File", "source/scripts/qa/deployment-contract.ps1"]
           if os.name == "nt" and ps and deployment.is_dir() else None,
           reason="Requires Windows PowerShell and integrated deployment scripts")
    if args.installed:
        # Avoid retaining path-bearing verifier errors or inventory of real user data.
        started = time.monotonic()
        try:
            p = subprocess.run([sys.executable, "source/scripts/qa/verify_candidate.py",
                                "--root", str(args.installed), "--expected", str(args.expected_manifest),
                                "--commit", args.commit, "--version", args.version],
                               cwd=ROOT, env=env, capture_output=True, timeout=600)
            rows.append({"name": "installed integrity", "status": "PASS" if p.returncode == 0 else "FAIL",
                         "exit_code": p.returncode, "elapsed_seconds": round(time.monotonic()-started, 3)})
        except (OSError, subprocess.TimeoutExpired):
            rows.append({"name": "installed integrity", "status": "BLOCKED"})
    else:
        record("installed integrity", reason="No candidate and separately trusted manifest supplied")
    manual = ["Windows launch/close and supervisor", "signed installer authenticity",
              "real MuMu Android 12/15", "authenticated update and rollback",
              "settings preservation on actual update", "runtime performance/stress"]
    result = {"commit": args.commit, "platform": platform.system(), "checks": rows,
              "automated_checks": "PASS" if all(x["status"]=="PASS" for x in rows) else "BLOCKED_OR_FAIL",
              "release_readiness": "BLOCKED", "manual_gates_not_tested": manual}
    with report.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    return 0 if result["automated_checks"]=="PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
