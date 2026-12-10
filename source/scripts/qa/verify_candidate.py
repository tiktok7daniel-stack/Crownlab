"""Independent, read-only acceptance of a fresh Crownlab installed tree.

The expected manifest must come from a separately trusted build channel.
Integrity is not authenticity. No application or installer is executed.
"""
import argparse
import hashlib
import json
import re
import stat
from pathlib import Path, PureWindowsPath

MANIFEST = "BUILD-MANIFEST.json"
REQUIRED = {"Crownlab.exe", "PACKAGE.json", "app/src/main.py",
            "app/src/configs.py", "app/web/dist/index.html",
            "runtime/python/python.exe", "runtime/python/pythonw.exe"}
RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])$", re.I)


def check_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Invalid manifest path")
    parts = value.split("/")
    for part in parts:
        if (not part or part in {".", ".."} or part.endswith((" ", "."))
                or any(c in '<>:"\\|?*' or ord(c) < 32 for c in part)
                or RESERVED.fullmatch(part.split(".")[0].rstrip(" "))):
            raise ValueError("Unsafe Windows-relative path")
    if PureWindowsPath(value).is_absolute():
        raise ValueError("Absolute path")
    return value


def regular(path):
    s = path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
        raise ValueError("Link or reparse point")
    if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
        raise ValueError("Non-regular filesystem entry")
    return s


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    if not stat.S_ISREG(regular(path).st_mode):
        raise ValueError("Metadata must be a regular file")
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("Duplicate JSON key")
            result[k] = v
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def verify(root, expected_path, commit, version):
    root, expected_path = Path(root), Path(expected_path)
    if not stat.S_ISDIR(regular(root).st_mode):
        raise ValueError("Invalid candidate root")
    if expected_path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Expected manifest must be outside candidate")
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Expected immutable commit and version required")
    expected = read_json(expected_path)
    if expected != read_json(root / MANIFEST):
        raise ValueError("Installed manifest differs from trusted copy")
    if expected.get("schema") != 1 or expected.get("commit") != commit or expected.get("version") != version:
        raise ValueError("Manifest identity mismatch")
    rows = expected["files"]
    wanted, prefixes = {}, {}
    for row in rows:
        rel = check_path(row["path"])
        if rel.casefold() == MANIFEST.casefold() or rel.casefold() in wanted:
            raise ValueError("Duplicate or self-referential manifest path")
        if type(row["size"]) is not int or row["size"] < 0 or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"]):
            raise ValueError("Invalid manifest file record")
        parts = rel.split("/")
        for i in range(1, len(parts)+1):
            prefix = "/".join(parts[:i])
            if prefixes.setdefault(prefix.casefold(), prefix) != prefix:
                raise ValueError("Case-insensitive directory/path collision")
        wanted[rel.casefold()] = row
    if not REQUIRED.issubset({row["path"] for row in wanted.values()}):
        raise ValueError("Missing required manifest payload")
    actual, pending = set(), [root]
    seen_entries = set()
    while pending:
        for path in pending.pop().iterdir():
            rel = check_path(path.relative_to(root).as_posix())
            key = rel.casefold()
            if key in seen_entries:
                raise ValueError("Case-insensitive installed path collision")
            seen_entries.add(key)
            s = regular(path)
            if stat.S_ISDIR(s.st_mode):
                pending.append(path)
                continue
            if rel == MANIFEST:
                continue
            row = wanted.get(key)
            if row is None or rel != row["path"]:
                raise ValueError("Unexpected installed file: " + rel)
            if s.st_size != row["size"] or digest(path) != row["sha256"]:
                raise ValueError("Installed content mismatch: " + rel)
            actual.add(key)
    if actual != set(wanted):
        raise ValueError("Missing installed files")
    package = read_json(root / "PACKAGE.json")
    if package.get("commit") != commit or package.get("version") != version:
        raise ValueError("PACKAGE identity mismatch")
    if package.get("distribution_build") != "fresh-source":
        raise ValueError("Not a fresh-source distribution")
    if package.get("auto_apply") is not False or package.get("production_approved") is not False:
        raise ValueError("Review candidate must not enable release or auto-apply")
    return {"status": "PASS", "scope": "manifest integrity only", "commit": commit,
            "version": version, "files": len(actual), "authenticity": "NOT TESTED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.root, args.expected, args.commit, args.version)))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
