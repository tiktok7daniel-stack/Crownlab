"""Fresh-source staging and manifest integrity verification. No old installer."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile

MANIFEST = "BUILD-MANIFEST.json"
REQUIRED = ("Crownlab.exe", "PACKAGE.json", "app/src/main.py", "app/src/configs.py",
            "app/web/dist/index.html", "runtime/python/python.exe", "runtime/python/pythonw.exe")
SKIP_TOP = {".claude", ".github", ".gitattributes", ".gitignore", ".gitmodules", ".lfsconfig",
            "AGENTS.md", "CLAUDE.md", "tests", "media", "web"}
SECRET = re.compile(r"(?:\.env(?:\..*)?|credentials.*\.json|passphrase\.dpapi|.*(?:private|signing).*\.pem|.*\.(?:key|p12|pfx))", re.I)

def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def safe_rel(name):
    p = PurePosixPath(name)
    if p.is_absolute() or not p.parts or "\\" in name:
        raise ValueError("Unsafe path: " + name)
    # Windows resolves device aliases even with an extension, and treats
    # trailing spaces/dots and certain characters as unsafe path components.
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    reserved.update(prefix + digit for prefix in ("COM", "LPT") for digit in "123456789¹²³")
    for part in p.parts:
        stem = part.split(".", 1)[0].rstrip(" ").upper()
        if (part in (".", "..") or part.endswith((" ", "."))
                or any(c in '<>:"|?*' or ord(c) < 32 for c in part)
                or stem in reserved):
            raise ValueError("Unsafe Windows path: " + name)
    return p

def reparse(path):
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)

def inventory(root):
    root = Path(root)
    if not root.is_dir() or reparse(root):
        raise ValueError("Invalid package root")
    records, seen = [], set()
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().casefold()):
        rel = path.relative_to(root).as_posix()
        safe_rel(rel)
        if reparse(path):
            raise ValueError("Link/reparse point: " + rel)
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Non-regular file: " + rel)
        if rel == MANIFEST:
            continue
        if rel.casefold() in seen:
            raise ValueError("Case-insensitive path collision: " + rel)
        seen.add(rel.casefold())
        if SECRET.fullmatch(path.name):
            raise ValueError("Potential secret in package: " + rel)
        records.append({"path": rel, "size": path.stat().st_size, "sha256": digest(path)})
    return records

def extract_tree(repo, tree, dest, application=False):
    with tempfile.TemporaryDirectory() as d:
        archive = Path(d) / "tree.tar"
        # Archives may run Git LFS filters again, after checkout credentials
        # have been removed. Keep pointers offline; the extraction policy
        # ignores excluded media and rejects any unresolved shipped pointer.
        env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1", GIT_TERMINAL_PROMPT="0")
        subprocess.run(["git", "-C", str(repo), "archive", "--format=tar",
                        "-o", str(archive), tree], check=True, env=env)
        dest.mkdir(parents=True, exist_ok=False)
        with tarfile.open(archive, "r") as t:
            for m in t:
                p = safe_rel(m.name)
                if application and (p.parts[0] in SKIP_TOP or "__pycache__" in p.parts or p.suffix == ".pyc"):
                    continue
                if m.isdir():
                    continue
                if not m.isfile():
                    raise ValueError("Non-regular source member: " + m.name)
                if SECRET.fullmatch(p.name) or (application and p.as_posix() == "src/configs.py"):
                    raise ValueError("Review private/config input: " + m.name)
                target = dest.joinpath(*p.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(m) as src, target.open("xb") as out:
                    head = src.read(128)
                    if head.startswith(b"version https://git-lfs.github.com/spec/v1"):
                        raise ValueError("Unresolved Git LFS pointer: " + m.name)
                    out.write(head)
                    shutil.copyfileobj(src, out)

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")

def source_stage(repo, commit, dist, stage, node_version, npm_version, build_number=None, auto_apply=False):
    repo, stage, dist = map(Path, (repo, stage, dist))
    if not re.fullmatch(r"[0-9a-f]{40}",commit) or git(repo, "rev-parse", "HEAD") != commit:
        raise ValueError("Expected exact checked-out commit")
    if git(repo, "status", "--porcelain", "--untracked-files=no", "--", "source", "LICENSES", ":(exclude)source/web/dist"):
        raise ValueError("Tracked source changed after checkout")
    if stage.exists() or not (dist / "index.html").is_file():
        raise ValueError("Require fresh stage and rebuilt web distribution")
    inventory(dist)
    stage.mkdir(parents=True, exist_ok=False)
    extract_tree(repo, commit + ":source", stage / "app", True)
    shutil.copytree(dist, stage / "app/web/dist")
    extract_tree(repo, commit + ":LICENSES", stage / "LICENSES")
    from package_config import write_distribution_config
    write_distribution_config(stage / "app")
    (stage / "app/ULTIMATE").write_text("Crownlab: start with the new interface\n", encoding="utf-8")
    version = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', (stage / "app/src/version.py").read_text(encoding="utf-8"))
    if not version or not re.fullmatch(r"\d+\.\d+\.\d+", version[1]):
        raise ValueError("Expected stable-format source version")
    package_version=version[1]
    if build_number is not None:
        if type(build_number) is not int or not 1<=build_number<=999999999:
            raise ValueError("Invalid monotonic build number")
        package_version=f"{package_version}.{build_number}"
        version_file=stage/"app/src/version.py"
        version_file.write_text(version_file.read_text(encoding="utf-8").replace(
            f'VERSION = "{version[1]}"',f'VERSION = "{package_version}"',1),encoding="utf-8")
    if auto_apply and build_number is None:
        raise ValueError("Automatic updates require a numbered release")
    gitlinks = [line.split("\t", 1)[1] for line in git(repo, "ls-tree", "-r", commit, "--", "source").splitlines() if line.startswith("160000 ")]
    meta = {"name":"Crownlab", "version":package_version, "release_tag":"v"+package_version,
            "commit":commit, "preview_ui_commit":commit, "distribution_build":"fresh-source",
            "source":None, "auto_apply":auto_apply, "launcher":"Crownlab.exe",
            "node_version":node_version, "npm_version":npm_version,
            "frontend_lock_sha256":digest(repo/"source/web/package-lock.json"),
            "unbundled_gitlinks":gitlinks, "external":{}, "production_approved":auto_apply}
    write_json(stage/"PACKAGE.json",meta)
    for rel in ("app/src/main.py","app/src/configs.py","app/web/dist/index.html"):
        if not (stage/rel).is_file():
            raise ValueError("Required staged source missing: "+rel)
    return meta

def parse_lock(path):
    result = {}
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line=raw.strip()
        if not line or line.startswith("#"):
            continue
        m=re.fullmatch(r"([a-z0-9][a-z0-9_.-]*)==([A-Za-z0-9][A-Za-z0-9.!+_-]*) --hash=sha256:([a-f0-9]{64})",line)
        if not m:
            raise ValueError("Invalid hash-pinned lock entry")
        name=re.sub(r"[-_.]+","-",m[1]).lower()
        if name in result:
            raise ValueError("Duplicate lock dependency: "+name)
        result[name]=m[2]
    if not result:
        raise ValueError("Empty runtime lock")
    return result

def require_locked_versions(expected, rows):
    actual={re.sub(r"[-_.]+","-",x["name"]).lower():x["version"] for x in rows}
    if actual != expected:
        differing=sorted(k for k in actual.keys()|expected.keys() if actual.get(k)!=expected.get(k))
        raise ValueError("Runtime differs from lock: "+", ".join(differing[:12]))

def seal(stage, runtime_lock, python_version, compiler_version, signed_release=False):
    stage, lock = Path(stage), Path(runtime_lock)
    for rel in REQUIRED:
        if not (stage/rel).is_file():
            raise ValueError("Missing required payload file: "+rel)
    if not lock.is_file() or lock.stat().st_size==0:
        raise ValueError("Reviewed runtime lock required")
    meta=json.loads((stage/"PACKAGE.json").read_text(encoding="utf-8"))
    if meta.get("distribution_build")!="fresh-source" or meta.get("auto_apply") is not signed_release or meta.get("production_approved") is not signed_release:
        raise ValueError("Release mode does not match package metadata")
    if signed_release and (not re.fullmatch(r"\d+\.\d+\.\d+\.[1-9]\d{0,8}",meta.get("version","")) or meta.get("release_tag")!="v"+meta["version"]):
        raise ValueError("Signed release requires a numbered version")
    rows, seen = [], set()
    site=stage/"runtime/python/Lib/site-packages"
    for d in importlib.metadata.distributions(path=[str(site)]):
        name=d.metadata.get("Name")
        if not name or not d.version:
            raise ValueError("Invalid dependency metadata")
        key=re.sub(r"[-_.]+","-",name).lower()
        if key in seen:
            raise ValueError("Duplicate dependency metadata: "+key)
        seen.add(key)
        rows.append({"name":name,"version":d.version})
    if not {"cryptography","pyside6","numpy","opencv-python"}.issubset(seen):
        raise ValueError("Required runtime dependencies missing")
    require_locked_versions(parse_lock(lock),rows)
    result={"schema":1,"commit":meta["commit"],"version":meta["version"],"mode":"signed-release" if signed_release else "unsigned-review",
            "python_version":python_version,"installer_compiler":compiler_version,
            "node_version":meta["node_version"],"npm_version":meta["npm_version"],
            "frontend_lock_sha256":meta["frontend_lock_sha256"],"runtime_lock_sha256":digest(lock),
            "dependencies":sorted(rows,key=lambda x:x["name"].lower()),
            "unbundled_gitlinks":meta["unbundled_gitlinks"],"files":inventory(stage)}
    write_json(stage/MANIFEST,result)
    return result

def verify(stage, expected):
    stage=Path(stage)
    p=stage/MANIFEST
    if not p.is_file() or reparse(p) or json.loads(p.read_text(encoding="utf-8"))!=expected:
        raise ValueError("Installed manifest differs from build manifest")
    actual=inventory(stage)
    if actual!=expected["files"]:
        a={x["path"]:x for x in actual}
        b={x["path"]:x for x in expected["files"]}
        changed=sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))
        raise ValueError("Installed payload differs: "+", ".join(changed[:12]))
    return len(actual)

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    s=sub.add_parser("stage")
    for arg in ("repo","commit","dist","stage","node-version","npm-version"):
        s.add_argument("--"+arg,required=True)
    s.add_argument("--build-number",type=int)
    s.add_argument("--auto-apply",action="store_true")
    s=sub.add_parser("seal")
    for arg in ("stage","runtime-lock","python-version","compiler-version"):
        s.add_argument("--"+arg,required=True)
    s.add_argument("--signed-release",action="store_true")
    s=sub.add_parser("verify")
    s.add_argument("--stage",required=True)
    s.add_argument("--expected",required=True)
    a=p.parse_args()
    if a.action=="stage":
        meta=source_stage(a.repo,a.commit,a.dist,a.stage,a.node_version,a.npm_version,a.build_number,a.auto_apply)
        files=inventory(a.stage)
        print(json.dumps({"commit":meta["commit"],"source_files":len(files),"unbundled_gitlinks":meta["unbundled_gitlinks"]}))
    elif a.action=="seal":
        result=seal(a.stage,a.runtime_lock,a.python_version,a.compiler_version,a.signed_release)
        print(json.dumps({"commit":result["commit"],"files":len(result["files"]),"dependencies":len(result["dependencies"])}))
    else:
        expected=json.loads(Path(a.expected).read_text(encoding="utf-8"))
        print("PASS: verified all",verify(a.stage,expected),"packaged files")
if __name__=="__main__":
    main()
