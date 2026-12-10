"""Central independent test runner for a pinned, clean integrated checkout.

No installer execution, actual emulator, game, update, or release publication.
A green result means only the automated checks ran successfully.
"""
import argparse
import hashlib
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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--commit", help="exact integrated commit")
    mode.add_argument("--snapshot-manifest", type=Path, help="separate-ref fixture assembly provenance; never integrated acceptance")
    parser.add_argument("--report", required=True, type=Path, help="new report file outside checkout")
    parser.add_argument("--installed", type=Path)
    parser.add_argument("--expected-manifest", type=Path)
    parser.add_argument("--version", default="8.1.0")
    parser.add_argument("--installer", type=Path)
    parser.add_argument("--installer-sha256")
    parser.add_argument("--signer-thumbprint")
    parser.add_argument("--frontend", action="store_true", help="run locked frontend build and offline browser suites; npm ci/install Chromium first")
    args = parser.parse_args()
    report = args.report.resolve()
    if report.is_relative_to(ROOT.resolve()) or report.exists() or not report.parent.is_dir():
        parser.error("report must be a new file in an existing directory outside checkout")
    provenance = None
    if args.snapshot_manifest:
        provenance = json.loads(args.snapshot_manifest.read_text(encoding="utf-8-sig"))
        if set(provenance.get("refs", {})) != {"core","ui","deployment","qa"} or any(
                not re.fullmatch(r"[a-f0-9]{40}", v) for v in provenance["refs"].values()):
            parser.error("Expected four immutable snapshot refs")
        if not provenance.get("files"):
            parser.error("Snapshot inventory missing")
        for rel, expected in provenance["files"].items():
            p = (ROOT / rel).resolve()
            if not p.is_relative_to(ROOT.resolve()) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
                parser.error("Snapshot inventory mismatch: " + rel)
        if args.installed or args.installer:
            parser.error("Installed/installer acceptance requires an integrated commit")
    else:
        if not re.fullmatch(r"[a-f0-9]{40}", args.commit) or git("rev-parse", "HEAD") != args.commit:
            parser.error("checkout does not match exact expected commit")
        if git("status", "--porcelain", "--untracked-files=normal"):
            parser.error("checkout must be clean (ignored dependency folders permitted)")
    if bool(args.installed) != bool(args.expected_manifest):
        parser.error("installed and expected-manifest must be provided together")
    if any((args.installer, args.installer_sha256, args.signer_thumbprint)) and not all((args.installer, args.installer_sha256, args.signer_thumbprint)):
        parser.error("installer, independently trusted SHA-256 and signer thumbprint are all required")
    rows = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

    def record(name, command=None, timeout=180, reason=None, cwd=ROOT, private=False):
        started = time.monotonic()
        if command is None:
            row = {"name": name, "status": "BLOCKED", "reason": reason}
        else:
            try:
                proc = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                                      text=True, errors="replace", timeout=timeout)
                row = {"name": name, "status": "PASS" if proc.returncode == 0 else "FAIL",
                       "exit_code": proc.returncode}
                # Independent suites use only synthetic data. Retain only bounded output,
                # with checkout path redacted. Do not feed real settings/logs to this runner.
                if not private:
                    row["output"] = (proc.stdout + proc.stderr).replace(str(ROOT), "<checkout>")[-24000:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                row = {"name": name, "status": "BLOCKED", "reason": type(exc).__name__}
        row["elapsed_seconds"] = round(time.monotonic() - started, 3)
        rows.append(row)
        print(row["status"], name, flush=True)
        if row.get("output"):
            print(row["output"], flush=True)

    for name in ("test_candidate_verifier.py", "test_baseline_regressions.py", "test_phase2_core.py", "test_signed_acceptance_edges.py", "test_phase3_faults.py"):
        record(name, [sys.executable, "-m", "unittest", "discover", "-s",
                      "source/tests/qa_independent", "-p", name, "-v"])
    node = shutil.which("node")
    for name, flags in (("bridge-regression.cjs", []),
                        ("deck-storage-regression.mjs", ["--experimental-strip-types", "--test"]),
                        ("job-polling-regression.mjs", ["--experimental-strip-types", "--test"]),
                        ("bridge-stress.mjs", ["--experimental-strip-types", "--test"])):
        record(name, [node, *flags, "source/scripts/qa/"+name] if node else None,
               reason="Node unavailable")
    env["PYTHONPATH"] = str(ROOT / "source/src")
    for name in ("test_update_transaction.py", "test_startup_status.py", "test_signed_setup_download.py", "test_release_trust.py", "test_update_supervisor.py"):
        path = ROOT / "source/tests" / name
        record("Core " + name, [sys.executable, "-m", "unittest", "discover", "-s", "source/tests", "-p", name, "-v"]
               if path.is_file() else None, reason="Core test not present")
    record("Core manifest tests", [sys.executable, "-m", "unittest", "-v", "test_build_source_candidate"],
           cwd=ROOT / "source/scripts")
    web = ROOT / "source/web"
    if args.frontend and node:
        npm = shutil.which("npm.cmd") if os.name == "nt" else shutil.which("npm")
        # Invoke npm's JS entrypoint directly on Windows, avoiding shell parsing.
        npm_cli = Path(node).parent / "node_modules/npm/bin/npm-cli.js"
        npm_cmd = [node, str(npm_cli)] if npm_cli.is_file() else ([npm] if npm and os.name != "nt" else None)
        tsc = web / "node_modules/typescript/bin/tsc"
        pw = web / "node_modules/@playwright/test/cli.js"
        record("UI TypeScript", [node,str(tsc),"-b"] if tsc.is_file() else None, cwd=web, reason="npm ci required")
        record("UI production build", [*npm_cmd,"run","build"] if npm_cmd else None, timeout=600,cwd=web,reason="npm unavailable")
        tests = sorted(str(p) for p in (web/"tests").glob("*.test.mjs"))
        record("UI unit regressions", [node,"--experimental-strip-types","--test",*tests] if tests else None,cwd=web,reason="UI test files missing")
        record("UI offline browser smoke", [node,"preview-smoke.mjs"], timeout=180,cwd=web)
        record("UI responsive / acceptance", [node,str(pw),"test","--config","playwright.ui-review.config.ts","e2e/ui-completion.spec.ts","e2e/ui-review.spec.ts"] if pw.is_file() else None,timeout=600,cwd=web,reason="Playwright unavailable")
    else:
        record("UI full build/browser",reason="Enable --frontend after locked npm and Chromium installation")
    record("UI visual approval",reason="Requires reviewed screenshot baseline and manual reference comparison; separate UI CI")
    ps = shutil.which("powershell.exe") or shutil.which("pwsh")
    deployment = ROOT / "source/scripts/deployment"
    record("deployment contracts",
           [ps, "-NoProfile", "-NonInteractive", "-File", str(ROOT/"source/scripts/qa/deployment-contract.ps1"),"-DeploymentRoot",str(deployment)]
           if os.name == "nt" and ps and deployment.is_dir() else None,
           reason="Requires Windows PowerShell and integrated deployment scripts")
    ps7 = shutil.which("pwsh")
    if os.name == "nt" and ps7 and ps7 != ps:
        record("deployment contracts PowerShell 7",[ps7,"-NoProfile","-NonInteractive","-File",str(ROOT/"source/scripts/qa/deployment-contract.ps1"),"-DeploymentRoot",str(deployment)])
    deployment_phase3 = deployment / "test-phase3.ps1"
    if deployment_phase3.is_file() and os.name == "nt":
        for shell in dict.fromkeys(filter(None, (ps, ps7))):
            record("Deployment Phase III fixtures " + Path(shell).stem,
                   [shell,"-NoProfile","-NonInteractive","-File",str(deployment_phase3)], timeout=180)
    else:
        record("Deployment Phase III fixtures", reason="Requires latest deployment suite on Windows")
    if args.installer and ps and os.name == "nt":
        record("installer Authenticode and trusted hash",[ps,"-NoProfile","-NonInteractive","-File",str(deployment/"verify-installer.ps1"),
               "-Installer",str(args.installer.resolve()),"-ExpectedSha256",args.installer_sha256,
               "-ExpectedSignerThumbprint",args.signer_thumbprint],private=True)
    else:
        record("installer Authenticode and trusted hash",reason="No signed candidate and independently trusted identity supplied on Windows")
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
    result = {"commit": args.commit, "snapshot_refs": provenance["refs"] if provenance else None,
              "scope": "separate snapshots; NOT integrated" if provenance else "integrated checkout",
              "platform": platform.system(), "checks": rows,
              "automated_checks": "PASS" if all(x["status"]=="PASS" for x in rows) else "BLOCKED_OR_FAIL",
              "release_readiness": "BLOCKED", "manual_gates_not_tested": manual}
    with report.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    return 0 if result["automated_checks"]=="PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
