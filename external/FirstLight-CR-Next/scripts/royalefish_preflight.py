"""Prepare and inspect the separate RoyaleFish offline research source profile."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://github.com/tiktok7daniel-stack/RoyaleFish.git"
REVISION = "cc887c53fba4e440b15c4af4fa81583c5b226137"
TARGET = ROOT / "upstream/royalefish"
REQUIRED = (
    "LICENSE",
    "NOTICE",
    "README.md",
    "royalefish/config.py",
    "patches/native_runner_16635.diff",
    "models/B-general-v275.pt",
    "models/A-hog26-v1881.pt",
)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def inspect_file(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path escapes checkout: {relative}")
    if not path.is_file():
        return {"path": relative, "status": "missing"}
    with path.open("rb") as stream:
        if stream.read(80).startswith(b"version https://git-lfs.github.com/spec/v1"):
            return {"path": relative, "status": "lfs-pointer"}
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": relative, "status": "present", "sha256": digest,
            "bytes": path.stat().st_size}


def inspect_checkout(root):
    root = Path(root)
    if not root.is_dir():
        raise ValueError("RoyaleFish checkout missing; use --checkout")
    revision = git(root, "rev-parse", "HEAD")
    if revision != REVISION:
        raise ValueError("Unexpected RoyaleFish revision; refusing to alter the checkout")
    origin = git(root, "remote", "get-url", "origin")
    if origin.rstrip("/").removesuffix(".git") != SOURCE.removesuffix(".git"):
        raise ValueError("Unexpected RoyaleFish source origin")
    dirty = git(root, "status", "--porcelain", "--untracked-files=no")
    if dirty:
        raise ValueError("Tracked source modifications detected")
    files = [inspect_file(root, relative) for relative in REQUIRED]
    data_present = (root / "data_16635").is_dir() and any(
        p.is_file() for p in (root / "data_16635").rglob("*"))
    return {
        "source": SOURCE, "revision": revision, "card_data_profile": "16.635",
        "scope": "offline-only", "files": files, "card_data_directory_nonempty": data_present,
        "source_inventory_complete": all(f["status"] == "present" for f in files) and data_present,
        "checkpoint_hashes_verified_against_publisher_manifest": False,
        "runtime_verified": False, "model_load_verified": False,
        "live_game_connected": False,
    }


def checkout(root):
    if root.exists():
        return
    root.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--no-checkout", SOURCE, str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "checkout", "--detach", REVISION], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", action="store_true", help="Clone the pinned source if absent")
    args = parser.parse_args()
    if args.checkout:
        checkout(TARGET)
    result = inspect_checkout(TARGET)
    print(json.dumps(result, indent=2))
    return 0 if result["source_inventory_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
