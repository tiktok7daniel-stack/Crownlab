"""Offline inventory comparison. Never imports or executes the reference package.
Pass the extracted payload directory and Crownlab's corresponding directory.
This is evidence of file parity only, not a runtime or licensing assessment.
"""
import argparse
import hashlib
import json
from pathlib import Path


def inventory(root):
    root = Path(root)
    if not (root / "live_client").is_dir():
        raise ValueError("Expected a payload directory containing live_client")
    paths = list((root / "live_client").rglob("*.py"))
    paths += list((root / "runtime" / "helpers").rglob("*"))
    paths += [root / "runtime" / "frozen" / name
              for name in ("metadata.json", "approved.onnx")]
    result = {}
    for path in paths:
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if path.suffix == ".py":
            data = data.replace(b"\r\n", b"\n")
        result[path.relative_to(root).as_posix()] = hashlib.sha256(data).hexdigest()
    return result


def compare(reference, candidate):
    rows = []
    for name in sorted(reference.keys() | candidate.keys()):
        a, b = reference.get(name), candidate.get(name)
        state = ("extra" if a is None else "missing" if b is None
                 else "match" if a == b else "different")
        rows.append({"path": name, "status": state})
    return {"counts": {s: sum(r["status"] == s for r in rows)
                       for s in ("match", "missing", "different", "extra")},
            "weights_present": {"reference": "runtime/frozen/approved.onnx" in reference,
                                "candidate": "runtime/frozen/approved.onnx" in candidate},
            "files": rows, "runtime_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    report = compare(inventory(args.reference), inventory(args.candidate))
    print(json.dumps(report, indent=2))
    return int(any(report["counts"][key] for key in ("missing", "different")))


if __name__ == "__main__":
    raise SystemExit(main())
