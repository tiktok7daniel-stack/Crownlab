import os
import sys
import json
import hashlib
import subprocess
import traceback
from pathlib import Path

root = Path(__file__).resolve().parents[1]
rf = root / "upstream" / "royalefish"
data_root = rf / "data_16635"

output = root / "reports" / "royalefish-runtime"
output.mkdir(parents=True, exist_ok=True)

inventory = json.loads(
    (root / "reports" / "royalefish-compatibility.json")
    .read_text(encoding="utf-8-sig")
)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

def verify_files():

    for entry in inventory["data_files"]:
        path = data_root / entry["path"]

        if digest(path) != entry["sha256"]:
            raise RuntimeError(
                f"Data hash mismatch: {path}"
            )

    for entry in inventory["models"]:
        path = rf / "models" / entry["model"]

        if digest(path) != entry["sha256"]:
            raise RuntimeError(
                f"Model hash mismatch: {path}"
            )

def worker(candidate, report_path):

    verify_files()

    os.environ["CR_WORKSPACE_ROOT"] = str(candidate)
    os.environ["CR_COMPETITIVE_DATA_ROOT"] = str(data_root)

    sys.path.insert(0, str(candidate))

    result = {
        "runtime": str(candidate),
        "data_profile": "16.635",
        "models": [],
        "live_game_connected": False,
        "actions_executed": 0
    }

    try:
        import torch

        from native_runner.training.v4.factory import (
            build_production_model_v4
        )

        from native_runner.training.v4.checkpoint import (
            checkpoint_contract
        )

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable")

        result["gpu"] = torch.cuda.get_device_name(0)

        model = build_production_model_v4(
            device="cpu"
        )

        runtime_contract = checkpoint_contract(model)

        for entry in inventory["models"]:

            name = entry["model"]

            print(
                "\nTesting:", name,
                flush=True
            )

            row = {
                "model": name,
                "contract_matches": False,
                "strict_load_passed": False,
                "gpu_load_passed": False
            }

            try:
                payload = torch.load(
                    rf / "models" / name,
                    map_location="cpu",
                    weights_only=True
                )

                expected_contract = payload["contract"]

                row["contract_matches"] = (
                    expected_contract == runtime_contract
                )

                if not row["contract_matches"]:

                    row["contract_differences"] = [
                        key
                        for key in sorted(
                            set(expected_contract)
                            | set(runtime_contract)
                        )
                        if expected_contract.get(key)
                        != runtime_contract.get(key)
                    ]

                    raise RuntimeError(
                        "Architecture/catalog mismatch"
                    )

                model.cpu()

                model.load_state_dict(
                    payload["model_state_dict"],
                    strict=True
                )

                row["strict_load_passed"] = True

                model.eval()
                model.to("cuda")

                torch.cuda.synchronize()

                if not all(
                    p.device.type == "cuda"
                    for p in model.parameters()
                ):
                    raise RuntimeError(
                        "Parameters not on GPU"
                    )

                if not all(
                    torch.isfinite(p).all().item()
                    for p in model.parameters()
                ):
                    raise RuntimeError(
                        "Invalid model parameters"
                    )

                row["gpu_load_passed"] = True

                row["parameters"] = sum(
                    p.numel()
                    for p in model.parameters()
                )

                print(
                    "[PASS] Strict GPU load",
                    flush=True
                )

            except Exception as exc:

                row["error"] = str(exc)

                print(
                    "[BLOCKED]", str(exc),
                    flush=True
                )

            result["models"].append(row)

    except Exception as exc:

        result["runtime_error"] = str(exc)
        traceback.print_exc()

    result["both_models_loaded"] = (
        len(result["models"]) == 2
        and all(
            m["gpu_load_passed"]
            for m in result["models"]
        )
    )

    result["inference_verified"] = False

    report_path.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8"
    )

if len(sys.argv) > 1 and sys.argv[1] == "--worker":

    worker(
        Path(sys.argv[2]),
        Path(sys.argv[3])
    )

    sys.exit(0)

print("=== ROYALEFISH RUNTIME RECOVERY ===")

verify_files()

candidates = [
    root / "upstream" / "firstlight",
    Path(r"C:\AI\ClashMaster-main"),
    Path(r"C:\AI\ClashMaster-main\.resource\RoyaleFish"),
    Path(r"C:\FirstLight_CR-main\FirstLight_CR-main")
]

results = []

for index, candidate in enumerate(candidates):

    factory = (
        candidate / "native_runner"
        / "training" / "v4" / "factory.py"
    )

    if not factory.is_file():

        print("[SKIPPED]", candidate)

        continue

    print(
        "\n=== RUNTIME CANDIDATE ===",
        flush=True
    )

    print(candidate, flush=True)

    report_path = output / f"candidate-{index}.json"

    report_path.unlink(missing_ok=True)

    process = subprocess.run(
        [
            sys.executable,
            "-I",
            "-u",
            str(Path(__file__).resolve()),
            "--worker",
            str(candidate),
            str(report_path)
        ],
        cwd=candidate
    )

    if report_path.is_file():

        result = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

    else:

        result = {
            "runtime": str(candidate),
            "both_models_loaded": False,
            "exit_code": process.returncode
        }

    results.append(result)

    if result["both_models_loaded"]:
        break

compatible = [
    r for r in results
    if r["both_models_loaded"]
]

report = {
    "version": "RoyaleFish Runtime Recovery V1",
    "candidates_tested": len(results),
    "compatible_runtime_found": bool(compatible),
    "compatible_runtimes": [
        r["runtime"] for r in compatible
    ],
    "results": results,
    "patch_applied": False,
    "ui_modified": False,
    "inference_verified": False,
    "live_game_connected": False
}

path = output / "runtime-recovery.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== RUNTIME RECOVERY COMPLETE ===")

print(
    "Compatible runtime:",
    bool(compatible)
)

print("Report:", path)
