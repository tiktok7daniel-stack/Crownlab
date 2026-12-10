"""Convert a pip resolution report into a review-only wheel hash lock."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlparse

def propose(report):
    rows={}
    for entry in report.get("install",[]):
        info=entry["download_info"]
        url=urlparse(info["url"])
        if url.scheme!="https" or url.hostname!="files.pythonhosted.org" or not url.path.lower().endswith(".whl") or url.username or url.password or url.query or url.fragment:
            raise ValueError("Expected official PyPI wheel URL")
        name=re.sub(r"[-_.]+","-",entry["metadata"]["name"]).lower()
        version=entry["metadata"]["version"]
        sha=info.get("archive_info",{}).get("hashes",{}).get("sha256","")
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
    a=p.parse_args()
    Path(a.output).write_text(propose(json.loads(Path(a.report).read_text(encoding="utf-8"))),encoding="utf-8")
