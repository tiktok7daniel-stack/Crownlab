import sys
import gc
import json
import time
import traceback
from pathlib import Path

root = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(root / "upstream" / "katacr"))
sys.path.insert(0, str(root / "runtime" / "katacr-deps"))

import torch
import numpy as np
import ultralytics

print("Ultralytics:", ultralytics.__version__, flush=True)
assert ultralytics.__version__ == "8.1.24"
assert torch.cuda.is_available()

from ultralytics.engine.model import Model
from katacr.yolov8.custom_model import CRDetectionModel
from katacr.yolov8.custom_predict import CRDetectionPredictor

class YOLO_CR(Model):
    def __init__(self, model):
        super().__init__(model=model, task="detect")

    @property
    def task_map(self):
        return {
            "detect": {
                "model": CRDetectionModel,
                "predictor": CRDetectionPredictor
            }
        }

print("KataCR custom loader: OK", flush=True)
print("GPU:", torch.cuda.get_device_name(0), flush=True)

image = np.zeros((640, 640, 3), dtype=np.uint8)
results = []

for name in [
    "detector1_v0.7.13.pt",
    "detector2_v0.7.13.pt"
]:
    model = None

    print("\nTesting:", name, flush=True)

    try:
        model = YOLO_CR(str(root / "models" / "vision" / name))

        for _ in range(5):
            model.predict(image, device=0, verbose=False)

        timings = []

        for _ in range(30):
            torch.cuda.synchronize()
            start = time.perf_counter()

            model.predict(image, device=0, verbose=False)

            torch.cuda.synchronize()
            timings.append((time.perf_counter() - start) * 1000)

        result = {
            "model": name,
            "status": "PASSED",
            "mean_ms": round(float(np.mean(timings)), 3),
            "p95_ms": round(float(np.percentile(timings, 95)), 3)
        }

    except Exception as exc:
        traceback.print_exc()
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

passed = sum(r["status"] == "PASSED" for r in results)

report = {
    "loader": "YOLO_CR",
    "ultralytics": ultralytics.__version__,
    "passed": passed,
    "models": results,
    "source": "synthetic_image",
    "accuracy_verified": False,
    "live_game_connected": False
}

output = root / "reports" / "katacr-compatibility.json"
output.write_text(json.dumps(report, indent=2), encoding="utf-8")

print("\nModels passed:", passed, "/ 2")
print("Report:", output)

sys.exit(0 if passed == 2 else 1)

