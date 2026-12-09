import sys
import json
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(root / "upstream" / "katacr"))
sys.path.insert(0, str(root / "runtime" / "katacr-deps"))

import cv2
import torch
import numpy as np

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

def iou(a, b):
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    inter = max(0, x2-x1)*max(0, y2-y1)

    area_a = (a[2]-a[0])*(a[3]-a[1])
    area_b = (b[2]-b[0])*(b[3]-b[1])

    return inter / max(area_a+area_b-inter, 1e-6)

def merge_detections(items):
    kept = []

    for d in sorted(
        items,
        key=lambda x: x["confidence"],
        reverse=True
    ):
        duplicate = any(
            d["class"] == k["class"]
            and d["side_raw"] == k["side_raw"]
            and iou(d["bbox"], k["bbox"]) >= 0.65
            for k in kept
        )

        if not duplicate:
            kept.append(d)

    return kept

assert torch.cuda.is_available()

baseline_path = (
    root / "reports" / "recorded-vision"
    / "1796208112682485700_gameplay"
    / "report.json"
)

baseline = json.loads(
    baseline_path.read_text(encoding="utf-8")
)

video = Path(baseline["video"])

if not video.is_file():
    raise FileNotFoundError(video)

selected = {
    f["frame"]: f
    for f in baseline["frames"]
    if f["time_seconds"] >= 5
}

output = (
    root / "reports" / "vision-v2"
    / str(time.time_ns())
)

output.mkdir(parents=True, exist_ok=True)

models = [
    YOLO_CR(str(root / "models" / "vision" / name))
    for name in [
        "detector1_v0.7.13.pt",
        "detector2_v0.7.13.pt"
    ]
]

cap = cv2.VideoCapture(str(video))

if not cap.isOpened():
    raise RuntimeError("Cannot open video")

records = []

try:
    for index in range(max(selected)+1):
        if index not in selected:
            if not cap.grab():
                break
            continue

        ok, frame = cap.read()

        if not ok:
            break

        h, w = frame.shape[:2]

        x1 = round(w * 0.02)
        x2 = round(w * 0.98)
        y1 = round(h * 0.07)
        y2 = round(h * 0.77)

        arena = frame[y1:y2, x1:x2].copy()
        preview = frame.copy()

        raw = []
        filtered = []

        torch.cuda.synchronize()
        started = time.perf_counter()

        for detector_id, model in enumerate(models, 1):
            result = model.predict(
                arena,
                device=0,
                conf=0.25,
                verbose=False
            )[0]

            boxes = result.boxes.data.detach().cpu().numpy()

            if boxes.ndim != 2 or boxes.shape[1] != 7:
                raise RuntimeError("Unexpected output")

            for box in boxes:
                a,b,c,d,conf,cls,side = box

                bbox = [
                    float(a+x1),
                    float(b+y1),
                    float(c+x1),
                    float(d+y1)
                ]

                item = {
                    "detector": detector_id,
                    "class": str(result.names[int(cls)]),
                    "confidence": float(conf),
                    "side_raw": int(side),
                    "bbox": bbox
                }

                raw.append(item)

                cx = (bbox[0]+bbox[2])/(2*w)
                cy = (bbox[1]+bbox[3])/(2*h)

                # Exclude timer area for this recording.
                if cx > 0.77 and cy < 0.12:
                    continue

                filtered.append(item)

        kept = merge_detections(filtered)

        torch.cuda.synchronize()
        elapsed = (time.perf_counter()-started)*1000

        cv2.rectangle(
            preview, (x1,y1), (x2,y2),
            (255,180,0), 2
        )

        for d in kept:
            a,b,c,e = map(int, d["bbox"])

            cv2.rectangle(
                preview, (a,b), (c,e),
                (0,255,0), 2
            )

            label = (
                f"{d['class']} "
                f"{d['confidence']:.2f}"
            )

            cv2.putText(
                preview, label,
                (a,max(15,b-5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (0,255,0), 1
            )

        records.append({
            "frame": index,
            "time_seconds": selected[index]["time_seconds"],
            "baseline_count": len(
                selected[index]["detections"]
            ),
            "cropped_raw_count": len(raw),
            "merged_count": len(kept),
            "processing_ms": elapsed,
            "raw_detections": raw,
            "detections": kept
        })

        if len(records) % 5 == 1:
            cv2.imwrite(
                str(output / f"frame_{index:06d}.jpg"),
                preview
            )

        print(
            f"Frame {index} | "
            f"Raw: {len(raw)} | "
            f"Merged: {len(kept)} | "
            f"{elapsed:.2f} ms",
            flush=True
        )

finally:
    cap.release()

if not records:
    raise RuntimeError("No frames processed")

timings = [f["processing_ms"] for f in records]

report = {
    "version": "Vision V2",
    "frames_processed": len(records),
    "baseline_count": sum(
        f["baseline_count"] for f in records
    ),
    "cropped_raw_count": sum(
        f["cropped_raw_count"] for f in records
    ),
    "merged_count": sum(
        f["merged_count"] for f in records
    ),
    "mean_ms": float(np.mean(timings)),
    "median_ms": float(np.median(timings)),
    "p95_ms": float(np.percentile(timings,95)),
    "accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "frames": records
}

(output / "report-v2.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== VISION V2 TEST COMPLETE ===")

print(json.dumps({
    k:v for k,v in report.items()
    if k != "frames"
}, indent=2))

print("Results:", output)
