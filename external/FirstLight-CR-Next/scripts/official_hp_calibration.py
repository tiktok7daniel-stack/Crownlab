import sys
import json
import time
from pathlib import Path
from dataclasses import asdict

root = Path(__file__).resolve().parents[1]

reports = sorted(
    (root / "reports" / "official-hud").glob("*/hud-report.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not reports:
    raise RuntimeError("Official HUD report not found")

previous = reports[0]
baseline = json.loads(previous.read_text(encoding="utf-8-sig"))

assert baseline["version"] == "Official Clash Royale HUD diagnostic"

runtime = root / "runtime" / "hud-v3" / previous.parent.name

if not (runtime / "cr_bot").is_dir():
    raise RuntimeError("Original HUD runtime not found")

sys.path.insert(0, str(runtime))

import cv2
import torch

if not torch.cuda.is_available():
    raise RuntimeError("CUDA unavailable")

from cr_bot.vision import model_loader

def safe_load(path, device):
    return torch.load(
        path,
        map_location=device,
        weights_only=True
    )

model_loader.load_torch_checkpoint = safe_load

from cr_bot.vision.tower_hp_ocr import TowerHPOCR

ocr = TowerHPOCR(
    root / "models" / "vision" / "tower_hp_crnn_best.pt",
    device="cuda"
)

video = Path(
    r"C:\Users\tikto\Videos\Screen Recordings\cr.mp4"
)

output = (
    root / "reports" / "official-hp-calibration"
    / str(time.time_ns())
)

output.mkdir(parents=True, exist_ok=True)

# Calibration coordinates derived from the supplied
# 624 x 1400 tutorial screenshots.

rois = {
    "enemy_support_left": (96, 214, 154, 244),
    "enemy_support_right": (466, 214, 525, 244),
    "own_support_left": (95, 824, 163, 855),
    "own_support_right": (465, 824, 535, 855),
    "enemy_king": (275, 65, 349, 97)
}

reference_keys = {
    "enemy_support_left": "enemy_left_hp",
    "own_support_left": "own_left_hp",
    "own_support_right": "own_right_hp",
    "enemy_king": "enemy_king_hp"
}

references = {
    f["frame"]: f
    for f in baseline["frames"]
}

cap = cv2.VideoCapture(str(video))

if not cap.isOpened():
    raise RuntimeError("Cannot open official recording")

width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)

if width <= 0 or height <= 0:
    raise RuntimeError("Invalid video dimensions")

if abs(height / width - 1400 / 624) > 0.02:
    raise RuntimeError("Unexpected video aspect ratio")

print("=== OFFICIAL HP CALIBRATION ===")
print("GPU:", torch.cuda.get_device_name(0))
print("Video:", width, "x", height)

results = []

try:
    for index in range(max(references) + 1):

        if index not in references:
            if not cap.grab():
                raise RuntimeError("Unexpected end of video")
            continue

        ok, frame = cap.read()

        if not ok:
            raise RuntimeError("Cannot decode reference frame")

        frame = cv2.resize(frame, (624, 1400))

        previous_frame = references[index]
        ref = previous_frame["reference"]

        crops = {}

        for name, key in reference_keys.items():

            if ref.get(key) is None:
                continue

            x1, y1, x2, y2 = rois[name]

            crops[name] = frame[y1:y2, x1:x2].copy()

            cv2.imwrite(
                str(output / f"{index}_{name}.png"),
                crops[name]
            )

        predictions = ocr.predict_batch(crops)

        for name, prediction in predictions.items():

            key = reference_keys[name]
            expected = ref[key]

            old = previous_frame["predictions"][
                "tower_hp"
            ][name]["value"]

            row = {
                "frame": index,
                "tower": name,
                "reference": expected,
                "old_value": old,
                "new_prediction": asdict(prediction),
                "correct": prediction.value == expected
            }

            results.append(row)

            print(
                f"Frame {index} | {name} | "
                f"Expected={expected} | "
                f"Old={old} | New={prediction.value} | "
                f"Raw={prediction.text} | "
                f"Correct={row['correct']}",
                flush=True
            )

finally:
    cap.release()

total = len(results)

old_correct = sum(
    r["old_value"] == r["reference"]
    for r in results
)

new_correct = sum(r["correct"] for r in results)

rejected = sum(
    r["new_prediction"]["value"] is None
    for r in results
)

report = {
    "version": "Official HP Calibration V1",
    "source": str(video),
    "reference_values": total,
    "old_correct": old_correct,
    "new_correct": new_correct,
    "new_rejected": rejected,
    "new_wrong": total - new_correct - rejected,
    "calibration_sample_only": True,
    "independent_accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "rois": rois,
    "results": results
}

path = output / "hp-calibration.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== HP CALIBRATION COMPLETE ===")

print(json.dumps({
    k: v for k, v in report.items()
    if k not in ("results", "rois")
}, indent=2))

print("Report:", path)
