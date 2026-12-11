"""Review-only delta for the published appearance batch. No install or signing."""
import argparse
import json
from pathlib import Path
from incremental_ui import build, snapshot, canonical, digest

PREFIX = "app/web/dist/"

def validate_release(dist, manifest_path, commit, version):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8-sig"))
    if (manifest.get("schema"),manifest.get("mode"),manifest.get("commit"),manifest.get("version")) != (1,"signed-release",commit,version):
        raise ValueError("Release manifest identity mismatch")
    expected = {}
    for row in manifest["files"]:
        path = row["path"]
        if path.startswith(PREFIX):
            rel = path[len(PREFIX):]
            if rel in expected:
                raise ValueError("Duplicate release path")
            expected[rel] = {"size":row["size"],"sha256":row["sha256"]}
    actual = snapshot(dist)
    if actual != expected:
        differing = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise ValueError("Rebuilt UI does not match published inventory: " + ", ".join(differing[:12]))
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base","target","base_manifest","target_manifest","archive"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    old = validate_release(args.base,args.base_manifest,"89af2fdd4ee5260ce50ceeb1f9dc923ed10514bc","8.2.2.30")
    new = validate_release(args.target,args.target_manifest,"0ab71cd67b387efc3ebda69cc9b684f43915a1d1","8.2.2.31")
    if old["runtime_lock_sha256"] != new["runtime_lock_sha256"]:
        raise ValueError("Runtime lock changed; not a UI-only review")
    m = build(args.base,args.target,args.archive)
    report = {"scope":"UI only; unsigned review, not installable","base":"v8.2.2.30","target":"v8.2.2.31",
              "changed":len(m["changed"]),"removed":len(m["removed"]),"archive_bytes":args.archive.stat().st_size,
              "archive_sha256":digest(args.archive.read_bytes()),"base_sha256":m["base_sha256"],"target_sha256":m["target_sha256"]}
    args.archive.with_suffix(".report.json").write_bytes(canonical(report))
    print(json.dumps(report,indent=2))

if __name__ == "__main__":
    main()
