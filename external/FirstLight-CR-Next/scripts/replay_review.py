"""Render an offline review video from existing FirstLight replay observations."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime
import cv2
import numpy as np


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def render(image, record):
    h, w = image.shape[:2]
    canvas = np.zeros((h, w + 420, 3), dtype=np.uint8)
    canvas[:, :w] = image
    canvas[:, w:] = (35, 29, 24)
    for det in record["arena_detections_unverified"]:
        x1, y1, x2, y2 = det["bbox"]
        if not all(math.isfinite(x) for x in (x1, y1, x2, y2)):
            continue
        x1, x2 = [max(0, min(w-1, round(x))) for x in (x1, x2)]
        y1, y2 = [max(0, min(h-1, round(y))) for y in (y1, y2)]
        if x2 <= x1 or y2 <= y1:
            continue
        color = (90, 200, 245)
        cv2.rectangle(canvas[:, :w], (x1, y1), (x2, y2), color, 2)
        cv2.putText(canvas[:, :w],
                    f'{det["class"]} {det["confidence"]:.2f}',
                    (x1, max(16, y1-4)), cv2.FONT_HERSHEY_SIMPLEX,
                    .43, color, 1, cv2.LINE_AA)

    def label(text, y, color=(225, 225, 225), scale=.62):
        cv2.putText(canvas, text, (w+18, y), cv2.FONT_HERSHEY_SIMPLEX,
                    scale, color, 1, cv2.LINE_AA)

    label("OFFLINE REPLAY REVIEW", 42, (255, 255, 255), .76)
    label("Unverified visual candidates", 72, (90, 200, 245))
    label(f'Frame {record["frame"]} | {record["time_seconds"]:.1f} s', 110)
    label("HAND", 160, (90, 200, 245))
    for i, card in enumerate(record["hand"]):
        name = "Unknown" if card is None else card["vision_name"]
        conf = "" if card is None else f' ({card["confidence"]:.0%})'
        label(f"{i+1}. {name}{conf}", 196+i*35)
    nxt = record["next_card"]
    label("NEXT: "+("Unknown" if nxt is None else nxt["vision_name"]), 365)
    elixir = record["elixir_candidate"]
    label("ELIXIR: "+("Unknown" if elixir is None else str(elixir["digit"])), 408)
    label("TOWER HP CANDIDATES", 465, (90, 200, 245))
    for i, (name, value) in enumerate(record["tower_hp_candidates"].items()):
        label(f'{name}: {"Unknown" if value is None else value}', 502+i*33, scale=.54)
    label("MANUAL REFERENCE", 750, (90, 200, 245))
    ref = record.get("manual_reference")
    if ref:
        label("Hand: "+str(sum(c is not None for c in ref["hand"]))+" labelled slots", 785)
        label(f'Elixir: {ref.get("elixir")}', 818)
        label(f'Enemy left HP: {ref.get("enemy_left_hp")}', 851)
    else:
        label("No independent label for this frame", 785, scale=.52)
    label("Sampled frames only (1 per second)", 960, scale=.52)
    label("No AI actions / no game connection", 995, scale=.52)
    label("Policy-ready: NO", 1030, (90, 200, 245))
    return canvas


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--adapter", type=Path)
    args = parser.parse_args()
    root = args.project.resolve()
    adapter = args.adapter or root / "reports" / "observation-adapter" / "adapter-report-v2.json"
    if not adapter.is_file():
        raise FileNotFoundError(adapter)
    data = read_json(adapter)
    if data["version"] != "Replay Observation Adapter V2":
        raise RuntimeError("Unsupported adapter report")
    source = Path(data["source"])
    if sha(source) != data["source_sha256"]:
        raise RuntimeError("Unified report hash mismatch")
    unified = read_json(source)
    video = Path(unified["video"])
    if sha(video) != unified["video_sha256"]:
        raise RuntimeError("Recording hash mismatch")

    records = sorted(data["frames"], key=lambda r: r["frame"])
    original = {r["frame"]: r for r in unified["frames"]}
    if not records or len(original) != len(records) or len({r["frame"] for r in records}) != len(records):
        raise RuntimeError("Frame coverage mismatch")
    for record in records:
        raw = original[record["frame"]]
        if (record["time_seconds"] != raw["time_seconds"]
                or record["arena_detections_unverified"] != raw["arena_detections"]):
            raise RuntimeError("Adapter/unified frame mismatch")

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("Cannot open recording")
    writer = None
    output = root / "reports" / "replay-review" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    output.mkdir(parents=True, exist_ok=False)
    temporary = output / "review-partial.mp4"
    completed = 0
    try:
        w, h = int(cap.get(3)), int(cap.get(4))
        fps = cap.get(cv2.CAP_PROP_FPS)
        if (w, h) != (624, 1400) or not math.isfinite(fps) or abs(fps-30) > .1:
            raise RuntimeError(f"Unexpected recording format: {w}x{h}, {fps} fps")
        if [r["frame"] for r in records] != list(range(0, 30*len(records), 30)):
            raise RuntimeError("Expected one sample per second")
        writer = cv2.VideoWriter(str(temporary), cv2.VideoWriter_fourcc(*"mp4v"),
                                 1.0, (w+420, h))
        if not writer.isOpened():
            raise RuntimeError("MP4 encoder unavailable")
        index = 0
        for record in records:
            while index < record["frame"]:
                if not cap.grab():
                    raise RuntimeError("Unexpected end of recording")
                index += 1
            ok, image = cap.read()
            if not ok:
                raise RuntimeError(f"Cannot read frame {index}")
            index += 1
            writer.write(render(image, record))
            completed += 1
            print(f"[REVIEW] {completed}/{len(records)}", flush=True)
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    check = cv2.VideoCapture(str(temporary))
    try:
        if not check.isOpened() or int(check.get(cv2.CAP_PROP_FRAME_COUNT)) != completed:
            raise RuntimeError("Output video verification failed")
    finally:
        check.release()
    result = output / "review.mp4"
    temporary.rename(result)
    report = {
        "version": "Offline Replay Review V1",
        "frames_rendered": completed,
        "sample_rate_fps": 1,
        "video": str(result),
        "recording_sha256_verified": True,
        "unified_report_sha256_verified": True,
        "arena_source_independently_verified": False,
        "policy_ready": False,
        "actions_executed": 0,
        "ui_modified": False,
        "live_game_connected": False,
    }
    (output / "review-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("=== REPLAY REVIEW COMPLETE ===")
    print(result)


if __name__ == "__main__":
    main()
