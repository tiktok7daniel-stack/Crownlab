import sys
import json
import time
import gc
from pathlib import Path
import torch

root = Path(__file__).resolve().parents[1]
upstream = root / "upstream" / "firstlight"

sys.path.insert(0, str(upstream))

from native_runner.training.v4.policy_session import load_policy_v4

assert torch.cuda.is_available(), "CUDA unavailable"

manifest = json.loads(
    (upstream / "checkpoints" / "manifest.json").read_text(
        encoding="utf-8"
    )
)

results = []

print("GPU:", torch.cuda.get_device_name(0), flush=True)

for entry in manifest["models"]:
    path = upstream / "checkpoints" / entry["path"]

    gc.collect()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    print("\nTesting:", entry["path"], flush=True)

    started = time.perf_counter()

    loaded = load_policy_v4(path, device="cuda")
    torch.cuda.synchronize()

    elapsed = (time.perf_counter() - started) * 1000

    assert loaded.checkpoint_sha256 == entry["sha256"]
    assert all(p.is_cuda for p in loaded.model.parameters())

    result = {
        "model": entry["path"],
        "status": "PASSED",
        "device": "cuda",
        "parameters": sum(
            p.numel() for p in loaded.model.parameters()
        ),
        "load_ms": round(elapsed, 2),
        "peak_vram_mb": round(
            torch.cuda.max_memory_allocated() / 1024**2, 2
        )
    }

    print(json.dumps(result, indent=2), flush=True)
    results.append(result)

    del loaded
    gc.collect()
    torch.cuda.empty_cache()

report = {
    "gpu": torch.cuda.get_device_name(0),
    "torch": torch.__version__,
    "models_passed": len(results),
    "models": results,
    "inference_tested": False,
    "live_game_connected": False
}

output = root / "reports" / "gpu-model-test.json"
output.write_text(json.dumps(report, indent=2), encoding="utf-8")

print("\n=== GPU MODEL TEST COMPLETE ===")
print("Models passed:", len(results))
print("Report:", output)
