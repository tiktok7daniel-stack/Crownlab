"""Dense, recorded-file-only vision and tracking review (no game/device access)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def iou(a, b):
    x = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    y = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = x * y
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection
    return intersection / union if union > 0 else 0.0


def merge(rows):
    kept = []
    for row in sorted(rows, key=lambda r: r["confidence"], reverse=True):
        if not any(row["class"] == k["class"] and row["side_raw"] == k["side_raw"]
                   and iou(row["bbox"], k["bbox"]) >= 0.65 for k in kept):
            kept.append(row)
    return kept


def visual_position(box, crop):
    """Provisional visual axes, NOT verified arena/game coordinates."""
    x0, y0, x1, y1 = crop
    return (18 * ((box[0]+box[2])/2-x0)/(x1-x0),
            32 * (y1-box[3])/(y1-y0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--sample-fps", type=float, default=5.0)
    args = parser.parse_args()
    video = args.video.resolve(strict=True)
    if not video.is_file() or video.suffix.lower() not in {".mp4", ".mov", ".mkv", ".avi"}:
        raise ValueError("A local recorded video file is required")
    if not math.isfinite(args.sample_fps) or not 1 <= args.sample_fps <= 10:
        raise ValueError("Sample FPS must be between 1 and 10")

    kata = ROOT / "upstream" / "katacr"
    overlay = ROOT / "runtime" / "katacr-deps"
    revision = subprocess.check_output(["git", "-C", str(kata), "rev-parse", "HEAD"], text=True).strip()
    if revision != "36ceb9fcfbd117c2ce3d97eacee435c1898eb7b8":
        raise RuntimeError("Unexpected KataCR checkout")
    if not (overlay / "ultralytics").is_dir():
        raise FileNotFoundError("Previously tested KataCR compatibility overlay is missing")
    sys.path[:0] = [str(overlay), str(kata), str(ROOT)]

    import cv2
    import torch
    import ultralytics
    from ultralytics.engine.model import Model
    from katacr.yolov8.custom_model import CRDetectionModel
    from katacr.yolov8.custom_predict import CRDetectionPredictor
    from katacr.constants.label_list import ground_unit_list, flying_unit_list, spell_unit_list, object_unit_list
    from integration.replay_unit_tracker import Det, UnitTracker

    if ultralytics.__version__ != "8.1.24":
        raise RuntimeError("Expected KataCR compatibility version 8.1.24")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available in the vision environment")

    class YOLO_CR(Model):
        def __init__(self, model):
            super().__init__(str(model), task="detect")

        @property
        def task_map(self):
            return {"detect": {"model": CRDetectionModel, "predictor": CRDetectionPredictor}}

    weights = []
    for prefix in ("detector1", "detector2"):
        candidates = sorted((ROOT / "models" / "vision").glob(prefix + "*.pt"))
        if len(candidates) != 1:
            raise RuntimeError(f"Expected one checkpoint for {prefix}: {candidates}")
        weights.append(candidates[0])
    models = [YOLO_CR(w) for w in weights]
    track_classes = (set(ground_unit_list) | set(flying_unit_list)) - set(spell_unit_list) - set(object_unit_list)
    track_classes -= {"barbarian-barrel", "dirt", "bomb", "axe"}

    with video.open("rb") as stream:
        video_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("Cannot decode recording")
    writer = None
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not math.isfinite(fps) or fps < args.sample_fps or min(w, h) <= 0 or h <= w:
            raise ValueError("Expected portrait recording with sufficient source FPS")
        if w % 2 or h % 2:
            raise ValueError("Review video requires even image dimensions")
        # Previous V2 crop, normalized to the recording. It is not a calibrated arena transform.
        crop = (round(.02*w), round(.07*h), round(.98*w), round(.77*h))
        x0, y0, x1, y1 = crop
        out = ROOT / "reports" / "dense-replay" / str(time.time_ns())
        out.mkdir(parents=True, exist_ok=False)
        writer = cv2.VideoWriter(str(out / "tracking-review.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                 args.sample_fps, (w, h))
        if not writer.isOpened():
            raise RuntimeError("Cannot create review video")
        tracker = UnitTracker()
        records = []
        next_sample = 0.0
        index = 0
        start = time.perf_counter()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = index / fps
            current = index
            index += 1
            if t + .5/fps < next_sample:
                continue
            next_sample += 1 / args.sample_fps
            started = time.perf_counter()
            image = frame[y0:y1, x0:x1].copy()
            rows = []
            for n, model in enumerate(models, 1):
                result = model.predict(source=image, device=0, conf=.25, verbose=False)[0]
                data = result.boxes.data.detach().cpu().numpy()
                for row in data:
                    if len(row) != 7:
                        raise ValueError("Unexpected KataCR detection format")
                    bx = [float(row[0]+x0), float(row[1]+y0), float(row[2]+x0), float(row[3]+y0)]
                    conf, label, side = float(row[-3]), int(row[-2]), int(row[-1])
                    if not all(math.isfinite(v) for v in bx+[conf]) or bx[2]<=bx[0] or bx[3]<=bx[1]:
                        continue
                    rows.append({"detector": n, "class": str(result.names[label]),
                                 "confidence": conf, "side_raw": side, "bbox": bx})
            torch.cuda.synchronize()
            rows = merge(rows)
            dets, used = [], []
            for r in rows:
                if r["class"] not in track_classes:
                    continue
                x,y = visual_position(r["bbox"], crop)
                if not 0 <= x <= 18 or not 0 <= y <= 32:
                    continue
                # Do not interpret an unverified detector side code as ground truth.
                dets.append(Det(r["class"].replace("-", "_"), x, y, r["confidence"],
                                side=None, side_conf=0.0, box=tuple(r["bbox"])))
                used.append(r)
            matches = tracker.update(dets, t)
            for row, tr in zip(used, matches):
                row["track_id_candidate"] = None if tr is None else tr.id
            ms = (time.perf_counter()-started)*1000
            snapshot = tracker.snapshot(t)
            for tr in snapshot:
                tr["side_verified"] = False
                tr["position_verified"] = False
            preview = frame.copy()
            for row in rows:
                if row["class"] not in track_classes:
                    continue
                a,b,c,d = map(round,row["bbox"])
                ident = row.get("track_id_candidate")
                text = f'{row["class"]} {row["confidence"]:.2f} #{ident if ident is not None else "?"}'
                cv2.rectangle(preview,(a,b),(c,d),(0,220,255),2)
                cv2.putText(preview,text,(max(0,a),max(15,b-4)),cv2.FONT_HERSHEY_SIMPLEX,.45,(0,220,255),1)
            cv2.putText(preview,f"RECORDED REVIEW {t:.1f}s | {ms:.0f} ms",
                        (8,24),cv2.FONT_HERSHEY_SIMPLEX,.53,(255,255,255),2)
            writer.write(preview)
            records.append({"frame":current,"time_seconds":t,"processing_ms":ms,
                            "detections":rows,"tracks_unverified":snapshot})
            if len(records)%25==0:
                print(f"[REVIEW] {len(records)} frames | {t:.1f}s",flush=True)
        elapsed = time.perf_counter()-start
        if not records:
            raise RuntimeError("No recording frames processed")
        writer.release()
        writer = None
        times = [r["processing_ms"] for r in records[1:]]
        if not times:
            times = [records[0]["processing_ms"]]
        p95 = sorted(times)[max(0,math.ceil(.95*len(times))-1)]
        report = {"version":"Dense Recorded Vision Review V1","source":str(video),
                  "source_sha256":video_sha,"source_fps":fps,"sample_fps":args.sample_fps,
                  "decoded_frames":index,"frames_processed":len(records),
                  "resolution":[w,h],"crop_xyxy":crop,
                  "gpu":torch.cuda.get_device_name(0),"first_frame_ms":records[0]["processing_ms"],
                  "warm_mean_ms":statistics.mean(times),"warm_p95_ms":p95,
                  "compute_budget_ms":1000/args.sample_fps,
                  "warm_frames_within_budget":sum(t<=1000/args.sample_fps for t in times),
                  "elapsed_seconds":elapsed,"end_to_end_samples_per_second":len(records)/max(elapsed,1e-9),
                  "detections":sum(len(r["detections"]) for r in records),
                  "distinct_track_id_candidates":len({t["id"] for r in records for t in r["tracks_unverified"]}),
                  "track_accuracy_verified":False,"arena_coordinates_verified":False,
                  "side_verified":False,"hud_rerun":False,"policy_ready":False,
                  "live_game_connected":False,"actions_executed":0,"frames":records}
        (out/"dense-review.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        print("DENSE REPLAY REVIEW COMPLETE",flush=True)
        print(json.dumps({k:v for k,v in report.items() if k!="frames"},indent=2))
        print("Report:",out/"dense-review.json",flush=True)
    finally:
        cap.release()
        if writer is not None:
            writer.release()


if __name__ == "__main__":
    main()
