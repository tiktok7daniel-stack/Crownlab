"""Fetch the reviewed pyminitouch 0.3.3 pure-Python wheel by exact digest."""
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

NAME = "pyminitouch-0.3.3-py3-none-any.whl"
URL = "https://archive1.piwheels.org/simple/pyminitouch/" + NAME
SHA256 = "41874aa080db6a12338ba17ab351990999308f79d8f59befcdc4d52708fbfcc6"


def fetch(folder):
    dest = Path(folder) / NAME
    if not dest.parent.is_dir() or dest.exists():
        raise ValueError("Require an existing wheelhouse without a previous copy")
    with urlopen(URL, timeout=30) as response:
        content = response.read(1024 * 1024 + 1)
    if len(content) > 1024 * 1024 or hashlib.sha256(content).hexdigest() != SHA256:
        raise ValueError("pyminitouch wheel digest mismatch")
    dest.write_bytes(content)
    print("Verified pyminitouch wheel SHA-256:", SHA256)


if __name__ == "__main__":
    fetch(sys.argv[1])
