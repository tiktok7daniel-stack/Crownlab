"""Copy explicitly scoped files from four verified detached refs into disposable test workspace.
Never merge, modify a product checkout, or represent this assembly as a release candidate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

SCOPES = {
 "core": ["source/src/royale","source/src/qt_ui/web/bridge.py","source/src/qt_ui/store.py",
          "source/src/settings.py","source/src/gui_server/gui_server.py","source/src/startup_status.py","source/src/updater.py","source/src/version.py",
          "source/scripts/build_source_candidate.py","source/scripts/test_build_source_candidate.py",
          "source/tests/test_update_transaction.py","source/tests/test_startup_status.py",
          "source/tests/test_signed_setup_download.py","source/tests/test_release_trust.py","source/tests/test_update_supervisor.py",
          "source/assets/royale/card_intel.json","source/assets/royale/card_forms.json","source/assets/royale/display/manifest.json"],
 "ui": ["source/web"],
 "deployment": ["source/scripts/deployment"],
 "qa": ["source/scripts/qa","source/tests/qa_independent"],
}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkouts",type=Path,required=True)
    p.add_argument("--destination",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    for name in SCOPES:p.add_argument("--"+name,required=True)
    a=p.parse_args()
    dest=a.destination.resolve()
    if dest.exists() or a.manifest.exists():p.error("Use a new scratch directory and report")
    dest.mkdir(parents=True)
    rows={};refs={}
    for owner,paths in SCOPES.items():
        src=(a.checkouts/owner).resolve()
        sha=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
        if sha!=getattr(a,owner):raise ValueError("Unexpected ref "+owner)
        if subprocess.check_output(["git","-C",str(src),"status","--porcelain"],text=True).strip():
            raise ValueError("Dirty source "+owner)
        refs[owner]=sha
        for rel in paths:
            path=src/rel
            if not path.exists():raise FileNotFoundError(rel)
            files=sorted(path.rglob("*")) if path.is_dir() else [path]
            for f in files:
                if f.is_symlink():raise ValueError("Link not permitted in fixture assembly")
                if not f.is_file():continue
                key=f.relative_to(src).as_posix()
                if key in rows:raise ValueError("Scope overlap: "+key)
                out=dest/key;out.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,out)
                rows[key]=hashlib.sha256(out.read_bytes()).hexdigest()
    a.manifest.write_text(json.dumps({"refs":refs,"files":rows},indent=2),encoding="utf-8")
    print("Separate snapshot files verified:",len(rows))
    print(json.dumps(refs))
if __name__=="__main__":main()
