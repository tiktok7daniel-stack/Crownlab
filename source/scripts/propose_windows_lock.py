"""Convert a pip resolution report into a review-only wheel hash lock."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import url2pathname
from build_review_adb_wheel import WHEEL_NAMES
from fetch_review_minitouch_wheel import NAME as MINITOUCH_WHEEL, SHA256 as MINITOUCH_SHA256

def propose(report, local_wheel_dir=None):
    rows={}
    for entry in report.get("install",[]):
        info=entry["download_info"]
        url=urlparse(info["url"])
        name=re.sub(r"[-_.]+","-",entry["metadata"]["name"]).lower()
        version=entry["metadata"]["version"]
        sha=info.get("archive_info",{}).get("hashes",{}).get("sha256","")
        if url.scheme=="file" and local_wheel_dir is not None:
            wheel=Path(url2pathname(url.path)).resolve()
            adb=(wheel.name in WHEEL_NAMES and name=="pure-python-adb" and version=="0.3.0.dev0")
            minitouch=(wheel.name==MINITOUCH_WHEEL and name=="pyminitouch" and version=="0.3.3")
            if (url.netloc or url.query or url.fragment or wheel.parent!=Path(local_wheel_dir).resolve()
                    or not (adb or minitouch) or not wheel.is_file()):
                raise ValueError("Unexpected locally built wheel")
            actual=hashlib.sha256(wheel.read_bytes()).hexdigest()
            if minitouch and actual!=MINITOUCH_SHA256:
                raise ValueError("pyminitouch wheel does not match reviewed digest")
            if sha and sha!=actual:
                raise ValueError("Local wheel hash differs from pip report")
            sha=actual
        elif url.scheme!="https" or url.hostname!="files.pythonhosted.org" or not url.path.lower().endswith(".whl") or url.username or url.password or url.query or url.fragment:
            raise ValueError("Expected official PyPI wheel URL")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*",name) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*",version) or not re.fullmatch(r"[a-f0-9]{64}",sha):
            raise ValueError("Invalid wheel metadata or missing SHA-256")
        if name in rows:
            raise ValueError("Duplicate dependency: "+name)
        rows[name]=f"{name}=={version} --hash=sha256:{sha}"
    if not {"pip","cryptography","pyside6","numpy","opencv-python"}.issubset(rows):
        raise ValueError("Missing required dependencies")
    return "# Proposed Windows x64 CPython 3.11.9 lock; review before committing.\n"+"\n".join(rows[k] for k in sorted(rows))+"\n"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("output")
    p.add_argument("--local-wheel-dir")
    a=p.parse_args()
    Path(a.output).write_text(propose(json.loads(Path(a.report).read_text(encoding="utf-8")), a.local_wheel_dir),encoding="utf-8")
