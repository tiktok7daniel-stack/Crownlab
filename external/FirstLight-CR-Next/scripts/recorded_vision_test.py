import sys
import json
import time
import shutil
from pathlib import Path
from tkinter import Tk, filedialog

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

assert torch.cuda.is_available()

window = Tk()
window.withdraw()

selected = filedialog.askopenfilename(
    title="Select a recorded Clash Royale battle",
    filetypes=[("Video files", "*.mp4 *.avi *.mkv *.mov")]
)

window.destroy()

if not selected:
    sys.exit("No video selected")

videos = root / "data" / "recordings"
videos.mkdir(parents=True, exist_ok=True)

source = Path(selected)
video = videos / (str(time.time_ns()) + "_" + source.name)
shutil.copy2(source, video)

output = root / "reports" / "recorded-vision" / video.stem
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

fps = cap.get(cv2.CAP_PROP_FPS)

if not np.isfinite(fps) or fps <= 0:
    cap.release()
    raise RuntimeError("Invalid video FPS")

stride = max(1, round(fps))
records = []
frame_index = -1

try:
    while len(records) < 60:
        ok, frame = cap.read()

        if not ok:
            break

        frame_index += 1

        if frame_index % stride:
            continue

        preview = frame.copy()
        detections = []

        torch.cuda.synchronize()
        started = time.perf_counter()

        for detector_id, model in enumerate(models, 1):
            result = model.predict(
                frame,
                device=0,
                conf=0.25,
                verbose=False
            )[0]

            boxes = result.boxes.data.detach().cpu().numpy()

            if boxes.ndim != 2 or boxes.shape[1] != 7:
                raise RuntimeError("Unexpected detector output")

            for box in boxes:
                x1, y1, x2, y2, conf, cls, side = box
                name = str(result.names[int(cls)])

                detections.append({
                    "detector": detector_id,
                    "class": name,
                    "confidence": float(conf),
                    "side_raw": int(side),
                    "bbox": box[:4].tolist()
                })

                p1 = (int(x1), int(y1))
                p2 = (int(x2), int(y2))

                cv2.rectangle(preview, p1, p2, (0,255,0), 2)

                cv2.putText(
                    preview,
                    f"{name} {conf:.2f}",
                    (p1[0], max(15, p1[1]-5)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (0,255,0),
                    1
                )

        torch.cuda.synchronize()
        elapsed = (time.perf_counter()-started)*1000

        records.append({
            "frame": frame_index,
            "time_seconds": frame_index / fps,
            "processing_ms": elapsed,
            "detections": detections
        })

        if len(records) % 5 == 1:
            cv2.imwrite(
                str(output / f"frame_{frame_index:06d}.jpg"),
                preview
            )

        print(
            f"Sample {len(records)}/60 | "
            f"Detections: {len(detections)} | "
            f"{elapsed:.2f} ms",
            flush=True
        )

finally:
    cap.release()

if not records:
    raise RuntimeError("No frames processed")

timings = [r["processing_ms"] for r in records]

report = {
    "video": str(video),
    "frames_processed": len(records),
    "mean_ms": float(np.mean(timings)),
    "p95_ms": float(np.percentile(timings, 95)),
    "detections_total": sum(len(r["detections"]) for r in records),
    "accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "frames": records
}

(output / "report.json").write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== RECORDED VISION TEST COMPLETE ===")
print("Frames:", len(records))
print("Average ms:", round(report["mean_ms"], 2))
print("P95 ms:", round(report["p95_ms"], 2))
print("Results:", output)
