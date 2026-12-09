import gc
import json
import time
from pathlib import Path

import numpy as np
import cv2
import torch
import ultralytics
from ultralytics import YOLO

root = Path(__file__).resolve().parents[1]
models = root / "models" / "vision"

print("PyTorch:", torch.__version__, flush=True)
print("Ultralytics:", ultralytics.__version__, flush=True)
print("OpenCV:", cv2.__version__, flush=True)

if not torch.cuda.is_available():
    raise RuntimeError("CUDA unavailable in vision environment")

print("GPU:", torch.cuda.get_device_name(0), flush=True)

image = np.zeros((640, 640, 3), dtype=np.uint8)

names = [
    "yolov8n.pt",
    "detector1_v0.7.13.pt",
    "detector2_v0.7.13.pt"
]

results = []

for name in names:
    print("\nTesting:", name, flush=True)

    model = None
    try:
        path = models / name

        if not path.is_file():
            raise FileNotFoundError(path)

        model = YOLO(str(path))

        for _ in range(5):
            model.predict(image, device=0, verbose=False)

        torch.cuda.synchronize()

        timings = []

        for _ in range(30):
            start = time.perf_counter()

            model.predict(image, device=0, verbose=False)

            torch.cuda.synchronize()

            timings.append(
                (time.perf_counter() - start) * 1000
            )

        result = {
            "model": name,
            "status": "PASSED",
            "mean_ms": round(float(np.mean(timings)), 3),
            "median_ms": round(float(np.median(timings)), 3),
            "p95_ms": round(float(np.percentile(timings, 95)), 3)
        }

    except Exception as exc:
        result = {
            "model": name,
            "status": "FAILED",
            "error": str(exc)
        }

    finally:
        del model
        gc.collect()
        torch.cuda.empty_cache()

    results.append(result)
    print(json.dumps(result, indent=2), flush=True)

report = {
    "gpu": torch.cuda.get_device_name(0),
    "source": "synthetic_image",
    "models": results,
    "passed": sum(r["status"] == "PASSED" for r in results),
    "accuracy_verified": False,
    "live_game_connected": False
}

output = root / "reports" / "vision-gpu-test.json"
output.write_text(json.dumps(report, indent=2), encoding="utf-8")

print("\n=== VISION GPU TEST COMPLETE ===")
print("Models passed:", report["passed"], "/", len(names))
print("Report:", output)
