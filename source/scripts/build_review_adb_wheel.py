"""Build the one source-only runtime dependency from a fixed PyPI digest.

Review-only inputs; no third-party fork or unpinned build dependency. The
installer must reproduce the reviewed wheel hash or fail. No network use by
pip during wheel construction; the build job has no production credentials.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

SOURCE_URL = "https://files.pythonhosted.org/packages/0a/b7/1c4d6b2cbe499b4180177abcf3ae2bb2d8b36acf695ae7d8e9eb99ba00ea/pure-python-adb-0.3.0.dev0.tar.gz"
SOURCE_HASH = "0ecc89d780160cfe03260ba26df2c471a05263b2cad0318363573ee8043fb94d"
TOOLS = (
    "setuptools==80.9.0 --hash=sha256:f36b47402ecde768dbfafc46e8e4207b4360c654f1f3bb84475f0a28628fb19c\n"
    "wheel==0.45.1 --hash=sha256:708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248\n"
)
WHEEL_NAMES = {"pure_python_adb-0.3.0.dev0-py3-none-any.whl",
               "pure_python_adb-0.3.0.dev0-py2.py3-none-any.whl"}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        source = root / "pure-python-adb-0.3.0.dev0.tar.gz"
        with urlopen(SOURCE_URL, timeout=30) as response:
            payload = response.read(1024 * 1024 + 1)
        if len(payload) > 1024 * 1024 or hashlib.sha256(payload).hexdigest() != SOURCE_HASH:
            raise ValueError("Source archive SHA-256 mismatch")
        source.write_bytes(payload)
        tools = root / "build-tools.lock"
        tools.write_text(TOOLS, encoding="ascii")
        venv = root / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        pip = [str(python), "-m", "pip", "--isolated"]
        subprocess.run([*pip, "install", "--require-hashes", "--only-binary=:all:",
                        "--no-deps", "--index-url", "https://pypi.org/simple", "-r", str(tools)], check=True)
        env = dict(os.environ, SOURCE_DATE_EPOCH="1596585600", PYTHONHASHSEED="0", PIP_NO_INDEX="1")
        wheels = []
        for n in ("first", "second"):
            folder = root / n
            folder.mkdir()
            subprocess.run([*pip, "wheel", "--no-deps", "--no-build-isolation", "--no-index",
                            "--no-cache-dir", "--wheel-dir", str(folder), str(source)],
                           check=True, env=env)
            files = list(folder.iterdir())
            if len(files) != 1 or files[0].name not in WHEEL_NAMES:
                raise ValueError("Unexpected wheel identity")
            wheels.append(files[0])
        if wheels[0].name != wheels[1].name or digest(wheels[0]) != digest(wheels[1]):
            raise ValueError("Local wheel build is not reproducible")
        target = output / wheels[0].name
        target.write_bytes(wheels[0].read_bytes())
        print("Verified source SHA-256:", SOURCE_HASH)
        print("Reproduced wheel SHA-256:", digest(target), target.name)
        return target

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    build(parser.parse_args().output)
