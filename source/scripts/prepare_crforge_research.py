"""Provision the public CRForge research dependencies in a separate local folder.

This does not build Crownlab, publish a release, download game assets, or start a
game. Use --prepare explicitly, then --build with an authorized local data source.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

UPSTREAM = "https://github.com/voonhous/crforge.git"
REVISION = "983fe2225a092d24d41e5be51a4f12d998a67ea1"
DATA_VERSION = "17.456.261210"
MARKER = ".crownlab-research-bootstrap.json"


def run(argv, *, cwd=None, env=None, capture=False, timeout=1800):
    print("Running:", subprocess.list2cmdline([str(x) for x in argv]), flush=True)
    return subprocess.run([str(x) for x in argv], cwd=cwd, env=env, check=True,
                          text=True, capture_output=capture, timeout=timeout)


def required_tool(name, hint):
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"{name} not found. {hint}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CrownlabResearch"
    parser.add_argument("--root", type=Path, default=default)
    parser.add_argument("--prepare", action="store_true", help="Download public pinned source and locked Python dependencies.")
    parser.add_argument("--build", action="store_true", help="Build only the standalone local simulator, with approved local data.")
    parser.add_argument("--local-assets", type=Path, help="Local asset-source directory you are authorized to use.")
    parser.add_argument("--java-home", type=Path, help="Existing Java 21 JDK root.")
    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    checkout, env_dir, cache = root / "crforge", root / "python", root / "cache"
    python = env_dir / "Scripts/python.exe"
    if not (args.prepare or args.build):
        print(json.dumps({"mode": "plan_only", "source": UPSTREAM, "revision": REVISION,
                          "data_version": DATA_VERSION, "root": str(root),
                          "python": str(python), "cache": str(cache),
                          "runtime_verified": False}, indent=2))
        return
    if os.name != "nt":
        raise RuntimeError("Provisioning targets Windows. Plan mode works on any OS.")
    if args.build:
        if not args.local_assets or not args.local_assets.is_dir():
            raise RuntimeError("--build requires an existing authorized local asset-source folder.")
        assets = args.local_assets.resolve()
    git = required_tool("git", "Install Git for Windows from https://git-scm.com/download/win")
    uv = required_tool("uv", "Install from https://docs.astral.sh/uv/getting-started/installation/")
    marker = root / MARKER
    if root.exists():
        if not root.is_dir():
            raise RuntimeError("Research root is not a directory.")
        if not marker.is_file() and any(root.iterdir()):
            raise RuntimeError("Research root already contains files; choose a fresh folder. Existing data was not modified.")
        if marker.is_file() and json.loads(marker.read_text(encoding="utf-8")) != {"source": UPSTREAM, "revision": REVISION}:
            raise RuntimeError("Research root belongs to another revision. Choose a new folder.")
    else:
        root.mkdir(parents=True)
    if not marker.exists():
        marker.write_text(json.dumps({"source": UPSTREAM, "revision": REVISION}), encoding="utf-8")
    if not checkout.exists():
        run([git, "clone", "--no-checkout", UPSTREAM, checkout], timeout=600)
        run([git, "-C", checkout, "checkout", "--detach", REVISION], timeout=180)
    else:
        origin = run([git, "-C", checkout, "remote", "get-url", "origin"], capture=True).stdout.strip()
        current = run([git, "-C", checkout, "rev-parse", "HEAD"], capture=True).stdout.strip()
        dirty = run([git, "-C", checkout, "status", "--porcelain"], capture=True).stdout.strip()
        if origin != UPSTREAM or current != REVISION or dirty:
            raise RuntimeError("Checkout is not the expected clean pinned source. No reset or overwrite was performed.")
    current = run([git, "-C", checkout, "rev-parse", "HEAD"], capture=True).stdout.strip()
    if current != REVISION:
        raise RuntimeError("Unexpected source revision.")
    lock = (checkout / "crforge-data.lock").read_text(encoding="utf-8").splitlines()
    if f"version={DATA_VERSION}" not in lock:
        raise RuntimeError("Unexpected data lock version.")
    if not (checkout / "LICENSE").is_file() or not (checkout / "python/uv.lock").is_file():
        raise RuntimeError("Upstream license or Python lock is missing.")
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(name, None)
    env["UV_PROJECT_ENVIRONMENT"] = str(env_dir)
    env["CROWNLAB_RESEARCH_ROOT"] = str(root)
    if args.prepare:
        run([uv, "sync", "--locked", "--no-dev", "--python", "3.12"],
            cwd=checkout / "python", env=env)
        run([python, "-c", "import crforge_env; print('crforge_env import OK')"], env=env, timeout=120)
    if args.build:
        if not python.is_file():
            raise RuntimeError("Run --prepare first.")
        java_home = args.java_home or (Path(env["JAVA_HOME"]) if env.get("JAVA_HOME") else None)
        if not java_home:
            raise RuntimeError("Supply --java-home pointing to an installed Java 21 JDK: https://adoptium.net/")
        java_home = java_home.resolve()
        javac = java_home / "bin/javac.exe"
        java = java_home / "bin/java.exe"
        if not java.is_file() or not javac.is_file():
            raise RuntimeError("Java 21 JDK executables are missing.")
        version = run([javac, "-version"], capture=True, timeout=30)
        version_text = (version.stdout + version.stderr).strip()
        if not (version_text == "javac 21" or version_text.startswith("javac 21.")):
            raise RuntimeError(f"Expected JDK 21, got {version_text}")
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = str(java_home / "bin") + os.pathsep + env.get("PATH", "")
        # Only the owner's explicitly supplied local asset source is allowed.
        gradle = checkout / "gradlew.bat"
        run([gradle, "--no-daemon", ":env:installDist", ":desktop:installDist",
             ":tables:dataVersionTables", f"-Pcrforge.assetSource={assets.as_uri()}/",
             f"-Pcrforge.cache={cache}", f"-Pcrforge.dataVersion={DATA_VERSION}"],
            cwd=checkout, env=env, timeout=1800)
    print(json.dumps({"source_revision": current, "data_version": DATA_VERSION,
                      "research_root": str(root), "python": str(python),
                      "headless_distribution_present": any((checkout / "env/build/install/env/lib").glob("*.jar")),
                      "visualizer_distribution_present": any((checkout / "desktop/build/install/desktop/lib").glob("*.jar")),
                      "table_marker_present": (cache / "tables" / DATA_VERSION / "build.properties").is_file(),
                      "runtime_verified": False,
                      "next": "Run the local offline acceptance tests before enabling the simulator."}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        sys.exit(1)
