"""Apply version-locked English UI translations without changing the engine."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "firstlight"
REVISION = "4c82496ad5af49a3c7ea2392f26ff7bac33d9707"
PATCHES = ("user_interface.en.json", "native_overlay.en.json")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(UPSTREAM), *args])


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def normalize(data: bytes) -> str:
    return data.decode("utf-8").replace("\r\n", "\n")


def translate(original: str, changes: list[dict]) -> str:
    lines = original.split("\n")
    seen = set()
    for change in changes:
        i = change["line"] - 1
        if not 0 <= i < len(lines) or i in seen:
            raise ValueError(f"Invalid or duplicate patch line: {i + 1}")
        seen.add(i)
        if lines[i] != change["before"]:
            raise ValueError(f"Source mismatch at line {i + 1}")
        lines[i] = change["after"]
    result = "\n".join(lines)
    compile(result, "<translated-source>", "exec")
    if any("\u3400" <= ch <= "\u9fff" for ch in result):
        raise ValueError("Untranslated CJK source characters remain")
    return result


def atomic_write(path: Path, data: bytes) -> None:
    fd, name = tempfile.mkstemp(prefix=".firstlight-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def apply(check_only: bool = False) -> None:
    if git("rev-parse", "HEAD").decode().strip() != REVISION:
        raise RuntimeError("Unexpected FirstLight revision; run prepare_source.ps1")
    pending = []
    for name in PATCHES:
        patch = json.loads((ROOT / "localization" / name).read_text(encoding="utf-8"))
        if patch["revision"] != REVISION:
            raise ValueError(f"Patch revision mismatch: {name}")
        relative = patch["path"]
        if relative not in {"native_runner/user_interface.py", "native_runner/native_overlay.py"}:
            raise ValueError(f"Unexpected patch target: {relative}")
        raw = git("show", f"HEAD:{relative}")
        if blob_sha(raw) != patch["blob"]:
            raise ValueError(f"Upstream blob mismatch: {relative}")
        baseline = normalize(raw)
        output = translate(baseline, patch["changes"])
        target = UPSTREAM / relative
        current = target.read_bytes()
        if normalize(current) not in (baseline, output):
            raise RuntimeError(f"Local modifications detected; not overwriting {relative}")
        if normalize(current) != output:
            newline = "\r\n" if b"\r\n" in current else "\n"
            pending.append((target, current, output.replace("\n", newline).encode("utf-8")))
        print(f"Verified {relative}: {len(patch['changes'])} translated lines")
    if check_only:
        print("Check complete; no files changed.")
        return
    written = []
    try:
        for path, old, new in pending:
            if path.read_bytes() != old:
                raise RuntimeError(f"Source changed during patching: {path}")
            atomic_write(path, new)
            written.append((path, old))
    except Exception:
        for path, old in reversed(written):
            atomic_write(path, old)
        raise
    print(f"English UI ready: {len(pending)} files updated.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate without modifying files")
    apply(parser.parse_args().check)
