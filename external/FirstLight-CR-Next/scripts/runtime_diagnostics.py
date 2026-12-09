"""Read-only Python, dependency and CUDA diagnostics for FirstLight Next."""
from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream/firstlight"
PACKAGES = ("torch", "numpy", "orjson", "pillow", "pyarrow", "safetensors",
            "sc-compression", "zstandard", "wandb", "tzdata")


def package_versions():
    result = {}
    for package in PACKAGES:
        try:
            result[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            result[package] = None
    return result


def diagnostics():
    result = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "python_312": sys.version_info[:2] == (3, 12),
        "git_available": shutil.which("git") is not None,
        "nvidia_smi_available": shutil.which("nvidia-smi") is not None,
        "packages": package_versions(),
        "tkinter_importable": False,
        "torch_importable": False,
        "cuda_available": False,
        "cuda_build": None,
        "gpu_names": [],
        "original_launcher_present": (UPSTREAM / "launch_interface.cmd").is_file(),
        "local_env_present": (UPSTREAM / ".env").is_file(),
        "offline_engine_verified": False,
        "model_load_verified": False,
        "live_game_connected": False,
        "errors": [],
    }
    try:
        import tkinter
        result["tkinter_importable"] = True
    except Exception as error:
        result["errors"].append(f"Tkinter: {type(error).__name__}: {error}")
    try:
        import torch
        result["torch_importable"] = True
        result["cuda_build"] = torch.version.cuda
        result["cuda_available"] = torch.cuda.is_available()
        if result["cuda_available"]:
            result["gpu_names"] = [torch.cuda.get_device_name(i)
                                   for i in range(torch.cuda.device_count())]
    except Exception as error:
        result["errors"].append(f"PyTorch: {type(error).__name__}: {error}")
    result["desktop_dependencies_present"] = (
        result["python_312"] and result["tkinter_importable"] and result["torch_importable"]
        and all(version is not None for version in result["packages"].values())
    )
    return result


def main():
    report = diagnostics()
    print(json.dumps(report, indent=2))
    return 0 if report["desktop_dependencies_present"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
