"""Read-only checkpoint inventory and compatibility gate. Never loads weights."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "models.json"


def compatible(model: dict, runtime: str, card_data: str) -> bool:
    return model["runtime"] == runtime and model["card_data"] == card_data


def inspect(model: dict, root: Path = ROOT, hash_file: bool = False) -> dict:
    root = root.resolve()
    path = (root / model["path"]).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Checkpoint path escapes repository")
    result = {**model, "present": path.is_file(), "sha256": None}
    if not result["present"]:
        result["status"] = "missing"
        return result
    with path.open("rb") as stream:
        if stream.read(80).startswith(b"version https://git-lfs.github.com/spec/v1"):
            result["status"] = "lfs-pointer"
            return result
    result["status"] = "present-not-load-tested"
    result["bytes"] = path.stat().st_size
    if hash_file:
        with path.open("rb") as stream:
            result["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", choices=["firstlight-original", "royalefish-16635"])
    parser.add_argument("--card-data", choices=["15.535", "16.635"])
    parser.add_argument("--sha256", action="store_true")
    args = parser.parse_args()
    if bool(args.runtime) != bool(args.card_data):
        parser.error("--runtime and --card-data must be supplied together")
    rows = json.loads(CONFIG.read_text(encoding="utf-8"))["models"]
    output = []
    for model in rows:
        item = inspect(model, hash_file=args.sha256)
        if args.runtime:
            item["compatible_profile"] = compatible(model, args.runtime, args.card_data)
        output.append(item)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
