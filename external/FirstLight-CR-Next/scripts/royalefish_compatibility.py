import sys
import json
import hashlib
import subprocess
from pathlib import Path

import torch

root = Path(__file__).resolve().parents[1]
rf = root / "upstream" / "royalefish"
fl = root / "upstream" / "firstlight"

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

print("=== ROYALEFISH COMPATIBILITY ===")
print("Torch:", torch.__version__)
print("CUDA:", torch.cuda.is_available())

revision = subprocess.check_output(
    ["git", "-C", str(rf), "rev-parse", "HEAD"],
    text=True
).strip()

if revision != "cc887c53fba4e440b15c4af4fa81583c5b226137":
    raise RuntimeError("Unexpected RoyaleFish revision")

expected = {
    "B-general-v275.pt":
        "fd756235ec2583f67672efd299091392713fbac4d506c6f3c8d5be6f55af781c",

    "A-hog26-v1881.pt":
        "3f1ddb5d1947a1d290f8cf418e0d6a38daa9bc1f8d669d529ed17f1d9eeb94bc"
}

results = []

for name, expected_hash in expected.items():

    path = rf / "models" / name

    print("\nInspecting:", name, flush=True)

    result = {
        "model": name,
        "exists": path.is_file(),
        "weights_inspected": False
    }

    try:
        if not path.is_file():
            raise FileNotFoundError(path)

        digest = sha256(path)

        result["sha256"] = digest
        result["matches_previous_inventory"] = (
            digest == expected_hash
        )

        if digest != expected_hash:
            raise RuntimeError("Checkpoint changed")

        checkpoint = torch.load(
            path,
            map_location="cpu",
            weights_only=True
        )

        if not isinstance(checkpoint, dict):
            raise RuntimeError("Unexpected checkpoint format")

        result["checkpoint_keys"] = [
            str(k) for k in checkpoint
        ]

        result["metadata"] = {
            str(k): v
            for k, v in checkpoint.items()
            if isinstance(v, (str, int, float, bool))
        }

        candidates = []

        for key, value in checkpoint.items():

            if not isinstance(value, dict):
                continue

            tensors = {
                str(k): list(v.shape)
                for k, v in value.items()
                if torch.is_tensor(v)
            }

            if not tensors:
                continue

            candidates.append({
                "key": str(key),
                "tensor_count": len(tensors),
                "tensor_shapes": tensors
            })

        result["tensor_groups"] = candidates
        result["weights_inspected"] = True

        del checkpoint

        print("[PASS] Safe checkpoint inspection")

    except Exception as exc:
        result["error"] = str(exc)
        print("[REVIEW]", str(exc))

    results.append(result)

patch = rf / "patches" / "native_runner_16635.diff"

if not patch.is_file():
    raise FileNotFoundError(patch)

print("\n=== FRAMEWORK PATCH CHECK ===")

check = subprocess.run(
    [
        "git", "-C", str(fl),
        "apply", "--check", "-p0", str(patch)
    ],
    capture_output=True,
    text=True,
    errors="replace"
)

data_root = rf / "data_16635"

data_files = [
    {
        "path": str(p.relative_to(data_root)),
        "size_bytes": p.stat().st_size,
        "sha256": sha256(p)
    }
    for p in sorted(data_root.rglob("*"))
    if p.is_file()
]

report = {
    "version": "RoyaleFish Compatibility V1",
    "revision": revision,
    "card_data_profile": "16.635",
    "torch": torch.__version__,
    "cuda_available": torch.cuda.is_available(),
    "models": results,
    "data_files": data_files,
    "patch_sha256": sha256(patch),
    "patch_check_passed": check.returncode == 0,
    "patch_check_stdout": check.stdout,
    "patch_check_stderr": check.stderr,
    "patch_applied": False,
    "model_runtime_verified": False,
    "live_game_connected": False,
    "ui_modified": False
}

output = (
    root / "reports" /
    "royalefish-compatibility.json"
)

output.write_text(
    json.dumps(report, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\n=== ROYALEFISH INSPECTION COMPLETE ===")

for r in results:
    print(
        r["model"],
        "| inspected:",
        r["weights_inspected"]
    )

print("Data files:", len(data_files))
print("Patch check:", check.returncode == 0)
print("Report:", output)
